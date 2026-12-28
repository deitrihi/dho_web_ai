# 오늘의 할일(날짜별 타이틀, 그 아래 텍스트·퀘스트·생산 할일의 추가·체크·순서·미루기·가져오기·삭제) 테스트 (DATABASE_URL의 Postgres 필요)
import json
import os
import re
import unittest
from datetime import datetime, timedelta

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

    def test_text_quest_and_recipe_tasks(self):
        c = self.client(self.a)
        (quest, quest_name), (recipe, _) = self.item_key("quest"), self.item_key("recipe")
        todo_id = self.add(c, "가호 수정 받기", "2026-03-04")
        tasks = self.patch(c, todo_id, tasks=[{"text": " 신전 들어가기 "}, {"key": f"quest:{quest}"}, {"key": f"recipe:{recipe}"}]).get_json()["tasks"]
        self.assertEqual(tasks[0], {"text": "신전 들어가기", "done": False})
        self.assertEqual([x["url"] for x in tasks[1:]], [f"/quest/{quest}/route", f"/recipe/{recipe}/produce"])
        self.assertEqual((tasks[1]["label"], tasks[1]["name"], tasks[2]["label"]), ("퀘스트", quest_name, "생산"))
        self.assertEqual(self.items(c, "2026-03-04")[0]["tasks"], tasks)
        self.assertTrue(all(x["url"].startswith("/public/") for x in self.items(c, "2026-03-04", "/public")[0]["tasks"][1:]))
        self.assertEqual(self.patch(c, todo_id, tasks=[]).get_json()["tasks"], [])

    def test_title_follows_tasks(self):
        c = self.client(self.a)
        todo_id = self.add(c, "연동", "2026-03-07")
        one, two = {"text": "하나", "done": True}, {"text": "둘", "done": False}
        self.assertFalse(self.patch(c, todo_id, tasks=[one, two]).get_json()["done"])
        self.assertTrue(self.patch(c, todo_id, tasks=[one, {**two, "done": True}]).get_json()["done"])
        self.assertFalse(self.patch(c, todo_id, tasks=[one, two]).get_json()["done"])
        self.assertEqual([t["done"] for t in self.patch(c, todo_id, done=True).get_json()["tasks"]], [True, True])
        self.assertEqual([t["done"] for t in self.patch(c, todo_id, done=False).get_json()["tasks"]], [False, False])

    def test_reorder_titles(self):
        c = self.client(self.a)
        one, two, three = (self.add(c, t, "2026-03-09") for t in ("하나", "둘", "셋"))
        order = lambda who, ids: who.post("/today/order", base_url=BASE, json={"date": "2026-03-09", "ids": ids}).status_code
        self.assertEqual(order(c, [three, one, two]), 200)
        self.assertEqual([i["title"] for i in self.items(c, "2026-03-09")], ["셋", "하나", "둘"])
        self.add(c, "넷", "2026-03-09")
        self.assertEqual([i["title"] for i in self.items(c, "2026-03-09")], ["셋", "하나", "둘", "넷"])
        order(self.client(self.b), [two, one, three])
        self.assertEqual([i["title"] for i in self.items(c, "2026-03-09")], ["셋", "하나", "둘", "넷"])
        for ids in (None, ["1"], [True], [2**40]):
            self.assertEqual(order(c, ids), 400)

    def postpone(self, c, todo_id, **body):
        return c.post(f"/today/items/{todo_id}/postpone", base_url=BASE, json=body)

    def test_postpone_tasks_group_under_same_title(self):
        c = self.client(self.a)
        one, two, three = ({"text": t, "done": False} for t in ("하나", "둘", "셋"))
        todo_id = self.add(c, "미루기", "2090-03-01")
        self.patch(c, todo_id, tasks=[one, two, three])
        out = self.postpone(c, todo_id, task=two).get_json()
        self.assertEqual((out["day"], out["item"]["tasks"]), ("2090-03-02", [one, three]))
        self.postpone(c, todo_id, task=one)
        (moved,) = self.items(c, "2090-03-02")
        self.assertEqual((moved["title"], moved["tasks"]), ("미루기", [two, one]))
        self.assertEqual(self.postpone(c, todo_id, task=one).status_code, 400)
        self.assertEqual(self.postpone(self.client(self.b), todo_id, task=three).status_code, 404)
        self.assertEqual(self.postpone(c, todo_id, task={}).status_code, 400)
        self.assertIsNone(self.postpone(c, todo_id, task=three).get_json()["item"])
        self.assertEqual(self.items(c, "2090-03-01"), [])
        self.assertEqual(self.items(c, "2090-03-02")[0]["tasks"], [two, one, three])

    def test_postpone_title_moves_all_tasks(self):
        c = self.client(self.a)
        tasks = [{"text": "하나", "done": True}, {"text": "둘", "done": False}]
        todo_id = self.add(c, "통째로", "2090-04-01")
        self.patch(c, todo_id, tasks=tasks)
        self.assertIsNone(self.postpone(c, todo_id).get_json()["item"])
        self.assertEqual(self.items(c, "2090-04-01"), [])
        self.assertEqual([(i["title"], i["done"], i["tasks"]) for i in self.items(c, "2090-04-02")], [("통째로", False, tasks)])

    def test_postpone_past_day_goes_to_tomorrow(self):
        c = self.client(self.a)
        tomorrow = datetime.now(dho_webapp._KST).date() + timedelta(days=1)
        self.assertEqual(self.postpone(c, self.add(c, "지난 일", "2026-03-10")).get_json()["day"], str(tomorrow))

    def test_bring_back_from_later_day(self):
        c = self.client(self.a)
        one, two = {"text": "하나", "done": False}, {"text": "둘", "done": False}
        first = self.add(c, "되돌리기", "2090-05-01")
        self.patch(c, first, tasks=[one, two])
        self.postpone(c, first, task=two)
        (later,) = self.items(c, "2090-05-02")
        self.assertEqual(self.postpone(c, later["id"], task=two, back=True).get_json(), {"day": "2090-05-01", "item": None})
        self.assertEqual([i["tasks"] for i in self.items(c, "2090-05-01")], [[one, two]])
        self.assertEqual(self.items(c, "2090-05-02"), [])
        today = str(datetime.now(dho_webapp._KST).date())
        self.assertEqual(self.postpone(c, self.add(c, "오늘 것", today), back=True).status_code, 400)

    def test_reads_first_release_links(self):
        c = self.client(self.a)
        quest, name = self.item_key("quest")
        todo_id = self.add(c, "처음자료", "2026-03-08")
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("UPDATE today_todos SET links = %s, done = true WHERE id = %s", (json.dumps([f"quest:{quest}"]), todo_id))
        task = self.items(c, "2026-03-08")[0]["tasks"][0]
        self.assertEqual((task["name"], task["done"]), (name, True))
        self.assertFalse(self.patch(c, todo_id, done=False).get_json()["tasks"][0]["done"])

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
        for body in ({"tasks": [{"key": "city:1"}]}, {"tasks": "quest:1"}, {"tasks": [{"text": " "}]}, {"tasks": [{}]},
                     {"tasks": [{"text": "x", "done": 1}]}, {"tasks": None}, {"done": "yes"}):
            self.assertEqual(self.patch(c, todo_id, **body).status_code, 400)


if __name__ == "__main__":
    unittest.main()
