# 오늘의 할일(날짜별 한 줄 추가·체크·삭제, 퀘스트·생산 붙이기) 테스트 (DATABASE_URL의 Postgres 필요)
import json
import os
import re
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp
from test_plan import BASE, make_user


class TodayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.b = (make_user(f"test-sub-today-{x}") for x in "ab")
        cls.emails = {f"test-sub-today-{x}@example.com" for x in "ab"}
        dho_webapp.ALLOWED_EMAILS.update(cls.emails)

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-today-%'")
        dho_webapp.ALLOWED_EMAILS.difference_update(cls.emails)

    def client(self, user_id):
        c = dho_webapp.app.test_client()
        with c.session_transaction(base_url=BASE) as s:
            s["user_id"] = user_id
        return c

    def html(self, c, path):
        r = c.get(path, base_url=BASE)
        self.assertEqual(r.status_code, 200)
        return r.get_data(as_text=True)

    def items(self, c, day, prefix=""):
        html = self.html(c, f"{prefix}/today?date={day}")
        return json.loads(re.search(r'id="today-config">(.*?)</script>', html, re.S).group(1))["items"]

    def add(self, c, title, day="2026-03-01", prefix=""):
        r = c.post(f"{prefix}/today/items", base_url=BASE, json={"date": day, "title": title})
        self.assertEqual(r.status_code, 200)
        return r.get_json()["id"]

    def patch(self, c, todo_id, **body):
        return c.patch(f"/today/items/{todo_id}", base_url=BASE, json=body)

    def item_key(self, category):
        with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
            row = conn.execute("SELECT item_id, COALESCE(name, title) FROM items_core WHERE category = %s ORDER BY item_id LIMIT 1",
                               (category,)).fetchone()
        if row is None:
            self.skipTest(f"{category} 항목이 없음")
        return row

    def test_add_shows_only_on_its_date_and_owner(self):
        c = self.client(self.a)
        self.add(c, "식량 채우기")
        self.assertEqual([i["title"] for i in self.items(c, "2026-03-01")], ["식량 채우기"])
        self.assertEqual(self.items(c, "2026-03-02"), [])
        self.assertEqual(self.items(self.client(self.b), "2026-03-01"), [])

    def test_check_and_delete(self):
        c = self.client(self.a)
        todo_id = self.add(c, "체크", "2026-03-03")
        self.assertTrue(self.patch(c, todo_id, done=True).get_json()["done"])
        self.assertTrue(self.items(c, "2026-03-03")[0]["done"])
        self.assertEqual(c.delete(f"/today/items/{todo_id}", base_url=BASE).status_code, 200)
        self.assertEqual(self.items(c, "2026-03-03"), [])

    def test_attach_quest_and_recipe(self):
        c = self.client(self.a)
        (quest, quest_name), (recipe, _) = self.item_key("quest"), self.item_key("recipe")
        todo_id = self.add(c, "붙이기", "2026-03-04")
        links = self.patch(c, todo_id, links=[f"quest:{quest}", f"recipe:{recipe}", f"quest:{quest}"]).get_json()["links"]
        self.assertEqual([x["url"] for x in links], [f"/quest/{quest}/route", f"/recipe/{recipe}/produce"])
        self.assertEqual((links[0]["label"], links[0]["name"], links[1]["label"]), ("퀘스트", quest_name, "생산"))
        self.patch(c, todo_id, done=True)  # 체크만 바꿔도 붙인 것은 남는다
        self.assertEqual(len(self.items(c, "2026-03-04")[0]["links"]), 2)
        self.assertTrue(all(x["url"].startswith("/public/") for x in self.items(c, "2026-03-04", "/public")[0]["links"]))
        self.assertEqual(self.patch(c, todo_id, links=[]).get_json()["links"], [])

    def test_search_finds_quests_and_production_only(self):
        c = self.client(self.a)
        _, name = self.item_key("quest")
        results = c.get("/today/search", base_url=BASE, query_string={"q": name}).get_json()["results"]
        self.assertEqual(results[0]["name"], name)
        self.assertLessEqual({r["key"].split(":")[0] for r in results}, {"quest", "recipe", "transmutation"})
        self.assertEqual(c.get("/today/search?q=", base_url=BASE).get_json()["results"], [])

    def test_other_user_cannot_change(self):
        todo_id, b = self.add(self.client(self.a), "내것", "2026-03-05"), self.client(self.b)
        self.assertEqual(self.patch(b, todo_id, done=True).status_code, 404)
        self.assertEqual(b.delete(f"/today/items/{todo_id}", base_url=BASE).status_code, 404)

    def test_anonymous(self):
        anon = dho_webapp.app.test_client()
        self.assertNotIn("today-config", self.html(anon, "/public/today"))
        self.assertEqual(anon.post("/public/today/items", base_url=BASE, json={"date": "2026-03-01", "title": "x"}).status_code, 401)

    def test_bad_input(self):
        c = self.client(self.a)
        self.assertIn("오늘의 할일", self.html(c, "/today?date=abc"))
        for body in ({"date": "abc", "title": "x"}, {"date": "2026-03-01", "title": " "}):
            self.assertEqual(c.post("/today/items", base_url=BASE, json=body).status_code, 400)
        todo_id = self.add(c, "잘못", "2026-03-06")
        for body in ({"links": ["city:1"]}, {"links": "quest:1"}, {"done": "yes"}):
            self.assertEqual(self.patch(c, todo_id, **body).status_code, 400)


if __name__ == "__main__":
    unittest.main()
