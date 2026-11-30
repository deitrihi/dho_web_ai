# 목표 공략 한눈에 보기(/<category>/<id>/guide/route) 페이지 테스트 (DATABASE_URL의 Postgres·정제 데이터 필요)
import os
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

BASE = "https://dho.test"
PATISSIER = 2505  # 파티쉐 — 추천장(일급 과자장인 면허장) ← 퀘스트(프프란 100) ← 프프란 레시피 ← 명파티쉐의 요리책


class GoalRouteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            cls.uid = conn.execute(
                "INSERT INTO users (google_sub, email, name) VALUES ('test-sub-goal-route', 'goal-route@example.com', 'x') "
                "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id").fetchone()[0]
            cls.has_job = conn.execute("SELECT 1 FROM refined.job WHERE item_id = %s", (PATISSIER,)).fetchone() is not None
        dho_webapp.ALLOWED_EMAILS.add("goal-route@example.com")

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub = 'test-sub-goal-route'")

    def get(self, path):
        c = dho_webapp.app.test_client()
        with c.session_transaction(base_url=BASE) as s:
            s["user_id"] = self.uid
        return c.get(path, base_url=BASE)

    def test_patissier_route_buys_first_then_steps_in_order(self):
        if not self.has_job:
            self.skipTest("파티쉐 정제 데이터 없음")
        r = self.get(f"/job/{PATISSIER}/guide/route")
        self.assertEqual(r.status_code, 200)
        html = r.get_data(as_text=True)
        self.assertIn("필요 재료 — 처음에 한 번에 구입", html)
        self.assertIn("/produce?", html)  # 생산 담기에서 자세히
        buy, bake, goal = html.find("구입 — "), html.find("제작 — 프프란 레시피"), html.find("직업 파티쉐 — 목표")
        self.assertTrue(0 <= buy < bake < goal, (buy, bake, goal))
        # 목표 공략 페이지에서 한눈에 보기로
        guide = self.get(f"/job/{PATISSIER}/guide").get_data(as_text=True)
        self.assertIn(f"/job/{PATISSIER}/guide/route", guide)

    def test_unknown_item_404(self):
        self.assertEqual(self.get("/job/999999999/guide/route").status_code, 404)


if __name__ == "__main__":
    unittest.main()
