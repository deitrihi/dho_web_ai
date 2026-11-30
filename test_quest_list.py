# 퀘스트 목록 열(보상 칸 제외, 필요 스킬·선행 발견/퀘스트 표시) 테스트 (DATABASE_URL의 Postgres 필요)
import os
import re
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

BASE = "https://dho.test"


class QuestListTest(unittest.TestCase):
    def test_prereq_refs_keeps_discovery_quest_once(self):
        city = {"name": "런던", "item_id": 1, "category": "city"}
        disc = {"name": "스톤헨지", "item_id": 2, "category": "discovery"}
        quest = {"name": "스톤헨지 조사", "item_id": 3, "category": "quest"}
        conds = [{"종류": "선행 발견/퀘스트", "내용": "", "대상": [disc, quest, city, quest, city]},
                 {"종류": "직업", "내용": "", "대상": [{"name": "수습모험가", "item_id": 4, "category": "job"}]}]
        self.assertEqual(dho_webapp.prereq_refs(conds), [disc, quest])
        self.assertEqual(dho_webapp.prereq_refs(None), [])

    def test_quest_list_columns(self):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            uid = conn.execute(
                "INSERT INTO users (google_sub, email, name) VALUES ('test-sub-quest-list', 'quest-list@example.com', 'x') "
                "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id").fetchone()[0]
        dho_webapp.ALLOWED_EMAILS.add("quest-list@example.com")
        try:
            c = dho_webapp.app.test_client()
            with c.session_transaction(base_url=BASE) as s:
                s["user_id"] = uid
            html = c.get("/quest", base_url=BASE).get_data(as_text=True)
            head = " ".join(re.findall(r"<th[^>]*>(.*?)</th>", html, re.S))
            for gone in ("보상금", "선금", "보고 경험치", "보고 명성"):
                self.assertNotIn(gone, head)
            for shown in ("필요 스킬", "선행 발견/퀘스트"):
                self.assertIn(shown, head)
        finally:
            with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
                conn.execute("DELETE FROM users WHERE google_sub = 'test-sub-quest-list'")


if __name__ == "__main__":
    unittest.main()
