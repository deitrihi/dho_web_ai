# 오늘의 할일(날짜별 타이틀 추가·날짜 옮기기·할 일 계획 목록과 구분) 테스트 (DATABASE_URL의 Postgres 필요)
import os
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

    def add(self, c, title, day="2026-03-01", prefix=""):
        r = c.post(f"{prefix}/today/add", base_url=BASE, data={"date": day, "title": title})
        self.assertEqual(r.status_code, 302)
        self.assertIn(f"{prefix}/plan/", r.location)
        return int(r.location.rsplit("/", 1)[1])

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

    def test_outline_counts_and_order(self):
        c = self.client(self.a)
        plan_id = self.add(c, "요약", "2026-03-05")
        self.save(c, plan_id, data={"targets": [], "manual": [{"id": "x", "text": "끝낸일"}, {"id": "y", "text": "남은일"}],
                                    "order": ["m:x", "m:y"], "done": ["m:x"]})
        html = self.html(c, "/today?date=2026-03-05")
        self.assertIn("완료 1 / 2", html)
        self.assertLess(html.index("남은일"), html.index("끝낸일"))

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
        self.assertIn(f'href="/public/plan/{plan_id}"', self.html(c, "/public/today?date=2026-03-25"))
        anon = dho_webapp.app.test_client()
        self.assertNotIn("타이틀 추가", self.html(anon, "/public/today"))
        self.assertEqual(anon.post("/public/today/add", base_url=BASE, data={"date": "2026-03-01", "title": "x"}).status_code, 403)

    def test_bad_input(self):
        c = self.client(self.a)
        self.assertIn("오늘의 할일", self.html(c, "/today?date=abc"))
        for data in ({"date": "abc", "title": "x"}, {"date": "2026-03-01", "title": " "}):
            self.assertEqual(c.post("/today/add", base_url=BASE, data=data).status_code, 400)


if __name__ == "__main__":
    unittest.main()
