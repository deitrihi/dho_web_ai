# 새 항목 등록 화면 테스트 — 카테고리별 정제 칸 입력, 게임 ID 지정·중복 확인, 저장 결과 (DATABASE_URL의 Postgres 필요)
import os
import unittest
from unittest import mock

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

AUTH = {"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"}
NAME = "등록 테스트 퀘스트"
GAME_ID = 899_999_999
CREATED = "category = 'quest' AND item_id IN (SELECT item_id FROM items_core WHERE category = 'quest' AND name = %s)"


@unittest.skipUnless(os.environ.get("DATABASE_URL"), "DATABASE_URL 필요")
class ItemNew(unittest.TestCase):
    def setUp(self):
        self.db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        if not self.db.execute("SELECT to_regclass('refined.quest')").fetchone()[0]:
            self.skipTest("refined.quest 없음")
        self.city = self.db.execute("SELECT name, item_id FROM items_core WHERE category = 'city' "
                                    "AND name IN (SELECT name FROM items_core WHERE category = 'city' GROUP BY 1 HAVING count(*) = 1) "
                                    "ORDER BY item_id LIMIT 1").fetchone()
        self.keys = {name: f"f{n}" for n, (name,) in enumerate(self.db.execute(
            "SELECT name FROM refined.fields WHERE category = 'quest' ORDER BY position"))}
        self.client = dho_webapp.app.test_client()
        # 저장 뒤 백그라운드 재적재는 이 테스트의 관심이 아니고 다른 테스트의 데이터를 바꿀 수 있어 부르지 않는다
        patcher = mock.patch.object(dho_webapp, "run_pipeline_async")
        self.pipeline = patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        for table in ("refined.overrides", "refined.search", "raw_attrs", "raw_tables"):
            self.db.execute(f"DELETE FROM {table} WHERE {CREATED}", (NAME,))
        self.db.execute("DELETE FROM refined.backlinks WHERE source_category = 'quest' AND source_item_id IN "
                        "(SELECT item_id FROM items_core WHERE category = 'quest' AND name = %s)", (NAME,))
        self.db.execute("DELETE FROM refined.quest WHERE name = %s", (NAME,))
        self.db.execute("DELETE FROM items_core WHERE category = 'quest' AND name = %s", (NAME,))
        self.db.close()

    def post(self, item_id="", name=NAME, **fields):
        data = {self.keys[k]: v for k, v in fields.items()}
        return self.client.post("/quest/new", headers=AUTH, data={"item_id": item_id, "name": name, **data})

    def count(self):
        return self.db.execute("SELECT count(*) FROM items_core WHERE category = 'quest' AND name = %s", (NAME,)).fetchone()[0]

    def test_form_shows_category_fields(self):
        html = self.client.get("/quest/new", headers=AUTH).get_data(as_text=True)
        for label in ("게임 ID", "계열", "의뢰 장소", "보상금", "공략"):
            self.assertIn(label, html)
        self.assertNotIn("속성 추가", html)
        self.assertEqual(self.client.get("/quest/new?raw=1", headers=AUTH).status_code, 200)

    def test_save_with_game_id(self):
        r = self.post(str(GAME_ID), **{"계열": "모험", "의뢰 장소": self.city[0], "보상금": "56,000", "보고 명성": "0",
                                       "공략": "1. 첫 줄\r\n2. 둘째 줄", "연속 퀘스트": NAME})
        self.assertEqual(r.status_code, 302, r.get_data(as_text=True)[:500])
        self.assertTrue(r.location.endswith(f"/quest/{GAME_ID}"))
        self.pipeline.assert_called_once_with("quest")
        row = self.db.execute('SELECT "계열", "의뢰 장소", "보상금", "보고 명성", "공략", "연속 퀘스트" FROM refined.quest '
                              "WHERE item_id = %s", (GAME_ID,)).fetchone()
        self.assertEqual((row[0], row[1][0]["item_id"], row[2], row[3], row[4]),
                         ("모험", self.city[1], 56000, 0, "1. 첫 줄\n2. 둘째 줄"))
        self.assertEqual(row[5][0]["item_id"], GAME_ID)  # 등록 중인 자기 이름도 쓸 수 있다
        fields = {f for (f,) in self.db.execute(
            "SELECT field FROM refined.overrides WHERE category = 'quest' AND item_id = %s", (GAME_ID,))}
        self.assertEqual(fields, {"계열", "의뢰 장소", "보상금", "보고 명성", "공략", "연속 퀘스트"})  # 채운 칸만
        page = self.client.get(f"/quest/{GAME_ID}", headers=AUTH).get_data(as_text=True)
        self.assertIn("56,000 두캇", page)
        self.assertNotIn("이후에 수정됐습니다", page)
        r = self.client.get(f"/quest/{GAME_ID}/edit", headers=AUTH)
        self.assertEqual(r.status_code, 200)
        for html in (page, r.get_data(as_text=True)):  # 되돌릴 원본이 없다
            self.assertNotIn("수정됨", html)
            self.assertNotIn("원본 값으로 되돌리기", html)

    def test_blank_id_gets_auto_number(self):
        self.assertEqual(self.post().status_code, 302)
        item_id = self.db.execute("SELECT item_id FROM items_core WHERE category = 'quest' AND name = %s", (NAME,)).fetchone()[0]
        self.assertGreaterEqual(item_id, dho_webapp.NEW_ITEM_ID_BASE)

    def test_used_or_bad_id_is_rejected(self):
        used, before = self.db.execute("SELECT item_id, name FROM items_core WHERE category = 'quest' ORDER BY item_id LIMIT 1").fetchone()
        for item_id, message in ((str(used), "이미 등록된 ID"), ("0", "숫자로 입력"), ("abc", "숫자로 입력"),
                                 (str(dho_webapp.NEW_ITEM_ID_BASE), "숫자로 입력")):
            r = self.post(item_id)
            self.assertEqual(r.status_code, 200)
            self.assertIn(message, r.get_data(as_text=True))
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.db.execute("SELECT name FROM items_core WHERE category = 'quest' AND item_id = %s",
                                         (used,)).fetchone()[0], before)

    def test_bad_field_keeps_input_and_saves_nothing(self):
        r = self.post(**{"의뢰 장소": "없는도시xyz", "보상금": "12345"})
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("찾을 수 없음", html)
        self.assertIn("12345", html)
        self.assertEqual(self.count(), 0)


if __name__ == "__main__":
    unittest.main()
