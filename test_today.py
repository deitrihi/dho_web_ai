# 오늘의 할일(날짜별 타이틀 추가·날짜 옮기기·할 일 계획 목록과 구분) 테스트 (DATABASE_URL의 Postgres 필요)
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

    def config(self, html):
        return json.loads(re.search(r'id="plan-config">(.*?)</script>', html, re.S).group(1))

    def add(self, c, title, day="2026-03-01", prefix=""):
        r = c.post(f"{prefix}/plan/save", base_url=BASE, json={"id": None, "title": title, "plan_date": day, "data": {"targets": []}})
        self.assertEqual(r.status_code, 200)
        return r.get_json()["id"]

    def save(self, c, plan_id, **body):
        r = c.post("/plan/save", base_url=BASE, json={"id": plan_id, "title": "저장", "data": {"targets": []}, **body})
        self.assertEqual(r.status_code, 200)

    def test_title_shows_only_on_its_date(self):
        c = self.client(self.a)
        self.add(c, "날짜타이틀")
        self.assertIn("날짜타이틀", self.html(c, "/today?date=2026-03-01"))
        self.assertNotIn("날짜타이틀", self.html(c, "/today?date=2026-03-02"))
        self.assertNotIn("날짜타이틀", self.html(self.client(self.b), "/today?date=2026-03-01"))

    def test_not_in_plan_or_saved_list(self):
        c = self.client(self.a)
        self.add(c, "목록에없음")
        self.assertNotIn("목록에없음", self.html(c, "/plan?tab=mine"))
        self.assertNotIn("목록에없음", self.html(c, "/saved"))

    def test_titles_and_editor_on_one_page(self):
        c = self.client(self.a)
        first, second = self.add(c, "첫타이틀", "2026-03-05"), self.add(c, "둘째타이틀", "2026-03-05")
        self.save(c, first, title="첫타이틀", data={"targets": [], "manual": [{"id": "x", "text": "끝낸일"}, {"id": "y", "text": "남은일"}],
                                               "order": ["m:x", "m:y"], "done": ["m:x"]})
        html = self.html(c, "/today?date=2026-03-05")
        self.assertIn("1/2", html)
        self.assertIn("둘째타이틀", html)
        self.assertEqual(self.config(html)["id"], first)
        self.assertIn('id="plan-manual"', html)
        self.assertEqual(self.config(self.html(c, f"/today?date=2026-03-05&id={second}"))["id"], second)
        self.assertIsNone(self.config(self.html(c, "/today?date=2026-03-05&new=1"))["id"])

    def test_empty_day_has_title_and_todo_inputs(self):
        html = self.html(self.client(self.a), "/today?date=2026-04-01")
        self.assertIn('id="plan-title"', html)
        self.assertIn('id="plan-manual"', html)
        self.assertEqual(self.config(html)["day"], "2026-04-01")

    def test_other_users_title_is_not_opened(self):
        plan_id = self.add(self.client(self.a), "남의것", "2026-04-02")
        self.assertIsNone(self.config(self.html(self.client(self.b), f"/today?date=2026-04-02&id={plan_id}"))["id"])

    def test_plan_url_opens_day_page(self):
        c = self.client(self.a)
        plan_id = self.add(c, "주소", "2026-04-03")
        r = c.get(f"/plan/{plan_id}", base_url=BASE)
        self.assertIn(f"/today?date=2026-04-03&id={plan_id}", r.location)

    def test_move_date(self):
        c = self.client(self.a)
        plan_id = self.add(c, "옮기기", "2026-03-10")
        self.save(c, plan_id, title="옮긴것", plan_date="2026-03-11")
        self.assertNotIn("옮긴것", self.html(c, "/today?date=2026-03-10"))
        self.assertIn("옮긴것", self.html(c, "/today?date=2026-03-11"))
        self.save(c, plan_id, title="옮긴것")  # 날짜를 보내지 않는 저장(한눈에 보기)은 날짜를 지우지 않는다
        self.assertIn("옮긴것", self.html(c, "/today?date=2026-03-11"))

    def test_copy_and_delete(self):
        c = self.client(self.a)
        plan_id = self.add(c, "복사원본", "2026-03-20")
        c.post(f"/plan/{plan_id}/copy", base_url=BASE)
        self.assertIn("복사원본 (복사)", self.html(c, "/today?date=2026-03-20"))
        self.save(c, plan_id, title="공개원본", is_public=True)
        b = self.client(self.b)
        b.post(f"/plan/{plan_id}/copy", base_url=BASE)
        self.assertIn("공개원본 (복사)", self.html(b, "/plan?tab=mine"))
        r = c.post(f"/plan/{plan_id}/delete", base_url=BASE)
        self.assertIn("/today?date=2026-03-20", r.location)

    def test_public_site(self):
        c = self.client(self.a)
        plan_id = self.add(c, "공개사이트", "2026-03-25", prefix="/public")
        self.assertIn(f"/public/today?date=2026-03-25&amp;id={plan_id}", self.html(c, "/public/today?date=2026-03-25"))
        self.assertNotIn('id="plan-title"', self.html(dho_webapp.app.test_client(), "/public/today"))

    def test_bad_input(self):
        c = self.client(self.a)
        self.assertIn("오늘의 할일", self.html(c, "/today?date=abc&id=x"))
        plan_id = self.add(c, " ", "2026-04-04")
        self.assertIn('value="할일"', self.html(c, f"/today?date=2026-04-04&id={plan_id}"))


if __name__ == "__main__":
    unittest.main()
