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

    def _layout(self, text):
        choose, entries = dho_webapp.prereq_layout(text)
        return choose, [([text[s:e] for s, e in en["head"]], [text[s:e] for s, e in en["chain"]]) for en in entries]

    def test_prereq_layout_splits_glued_first_chain(self):
        # quest/17677 — 첫 연계 퀘스트가 '>' 뒤에 붙어 있다
        text = ("[ 해양생물 ] 2 마카로니펭귄 < 모험 | 세바르드 섬 주변의 생물 ( 4 생태 조사 3) - 리우데자네이루 > "
                "모험 | 지도에 없는 섬 ( 9 인식 8) - 튀니스\n모험 | 세바르드 섬 주변의 생물 ( 4 생태 조사 3) - 리우데자네이루")
        self.assertEqual(self._layout(text), (False, [(
            ["[ 해양생물 ] 2 마카로니펭귄 < 모험 | 세바르드 섬 주변의 생물 ( 4 생태 조사 3) - 리우데자네이루 >"],
            ["모험 | 지도에 없는 섬 ( 9 인식 8) - 튀니스", "모험 | 세바르드 섬 주변의 생물 ( 4 생태 조사 3) - 리우데자네이루"])]))

    def test_prereq_layout_choose_quest_heads_and_more_heads(self):
        text = ("택일, [퀘스트] 공통 | 교역품에 대해서 ( 1 ) - 런던 , ?…\n"
                "[퀘스트] 해양 | 초급군인전공수료시험 ( 1 ) - 런던 , ?… 해양 | 보이는 적 ( 1 ) - 런던 , ?…\n"
                "해양 | 초급군인전공수료시험 ( 1 ) - 런던 , ?…\n"
                "[ 대형생물 ] 5 퓨마 <[퀘스트] 모험 | 미지의 위험 ( 6 ) - 런던 >\n<[퀘스트] 모험 | 금색의 포식자 ( 8 ) - 포르토벨로 >\n"
                "[ 항구-마을 ] 1 피렌체 <입항 : 피렌체 ( 피사 피렌체 ) >")
        choose, entries = self._layout(text)
        self.assertTrue(choose)
        self.assertEqual(entries, [
            (["[퀘스트] 공통 | 교역품에 대해서 ( 1 ) - 런던 , ?…"], []),
            (["[퀘스트] 해양 | 초급군인전공수료시험 ( 1 ) - 런던 , ?…"],
             ["해양 | 보이는 적 ( 1 ) - 런던 , ?…", "해양 | 초급군인전공수료시험 ( 1 ) - 런던 , ?…"]),
            (["[ 대형생물 ] 5 퓨마 <[퀘스트] 모험 | 미지의 위험 ( 6 ) - 런던 >",
              "<[퀘스트] 모험 | 금색의 포식자 ( 8 ) - 포르토벨로 >"], []),
            (["[ 항구-마을 ] 1 피렌체 <입항 : 피렌체 ( 피사 피렌체 ) >"], []),
        ])

    def test_prereq_html_links_and_stars(self):
        text = "[ 해양생물 ] 2 마카로니펭귄 < 모험 | 세바르드 ( 4 생태 조사 3) - 리우 > 모험 | 세바르드 ( 4 ) - 리우"
        targets = [{"name": "마카로니펭귄", "item_id": 1, "category": "discovery"},
                   {"name": "세바르드", "item_id": 2, "category": "quest"},
                   {"name": "리우", "item_id": 3, "category": "city"},
                   {"name": "세바르드", "item_id": 2, "category": "quest"},
                   {"name": "리우", "item_id": 3, "category": "city"}]
        with dho_webapp.app.test_request_context(base_url=BASE):
            html = str(dho_webapp.prereq_html(text, targets))
        self.assertEqual(html.count("<a "), 6)  # 대상 5 + 스킬 '생태 조사'
        self.assertIn('/skill/', html)
        self.assertIn("[해양생물] ★2 ", html)
        self.assertIn('(★4 <a href="/skill/2283">생태 조사</a> 3)', html)
        self.assertIn("<ol", html)
        self.assertEqual(html.count("<li>"), 1)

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
