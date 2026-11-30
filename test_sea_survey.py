# 해역조사 데이터 적재(build_sea_survey)와 해역 상세 조사 경로 지도 테스트 (DATABASE_URL의 Postgres·정제 데이터 필요)
import os
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import build_sea_survey
import dho_webapp

BASE = "https://dho.test"
BALTIC = 3131  # 발트해 — 점 3개
SEAM = 61555  # 노르웨이 해저분지 — 조사 경로가 지도 좌우 이음매를 넘는다
SINGLE = 3152  # 남대서양 — 시작점 하나뿐(README '확인이 필요한 곳')


class ToRowsTest(unittest.TestCase):
    def test_csv_names_all_known_and_space_insensitive(self):
        points = build_sea_survey.load_points()
        self.assertEqual(len(points), 419)
        names = {p["region_name"].replace(" ", "") for p in points}
        rows = build_sea_survey.to_rows(points, {n: i for i, n in enumerate(sorted(names))})
        self.assertEqual(len({r[0] for r in rows}), 125)
        self.assertTrue(all(isinstance(r[4], int) and isinstance(r[5], int) for r in rows))

    def test_unknown_sea_name_fails(self):
        with self.assertRaises(SystemExit):
            build_sea_survey.to_rows(build_sea_survey.load_points(), {})


class SeaSurveyPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            cls.uid = conn.execute(
                "INSERT INTO users (google_sub, email, name) VALUES ('test-sub-sea-survey', 'sea-survey@example.com', 'x') "
                "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id").fetchone()[0]
            cls.loaded = conn.execute("SELECT to_regclass('refined.sea_survey') IS NOT NULL").fetchone()[0]
        dho_webapp.ALLOWED_EMAILS.add("sea-survey@example.com")

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub = 'test-sub-sea-survey'")

    def setUp(self):
        if not self.loaded:
            self.skipTest("refined.sea_survey 없음 — build_sea_survey.py 먼저 실행")

    def survey(self, sea_id):
        with dho_webapp.app.app_context():
            return dho_webapp.sea_survey(dho_webapp.get_db(), sea_id)

    def test_seam_crossing_route_stays_continuous(self):
        s = self.survey(SEAM)
        xs = [k["x"] for k in s["map"]["marks"]]
        self.assertLess(max(xs) - min(xs), dho_webapp.MAP_W / 2)  # 이음매를 넘어도 지도 반대편으로 튀지 않는다
        self.assertEqual(len(s["map"]["lines"]), len(s["points"]) - 1)

    def test_single_point_route_has_no_lines(self):
        s = self.survey(SINGLE)
        self.assertEqual(len(s["points"]), 1)
        self.assertEqual(s["map"]["lines"], [])

    def test_sea_detail_shows_survey_map(self):
        c = dho_webapp.app.test_client()
        with c.session_transaction(base_url=BASE) as sess:
            sess["user_id"] = self.uid
        html = c.get(f"/sea/{BALTIC}", base_url=BASE).get_data(as_text=True)
        self.assertIn("해역조사 경로", html)
        self.assertIn("worldmap_route.png", html)
        self.assertEqual(html.count("<polyline"), 2)  # 점 3개 → 선 2개

    def test_overview_has_every_sea_and_valid_parents(self):
        with dho_webapp.app.app_context():
            o = dho_webapp.sea_survey_overview(dho_webapp.get_db())
        self.assertEqual(o["count"], 125)
        self.assertEqual(len(o["map"]["marks"]), 125)
        self.assertEqual(len(o["map"]["lines"]), 419 - 125)  # 시작점 빼고 점마다 앞 점과 선 하나
        for pts in o["draw"]:
            self.assertEqual(pts[0][2], -1)  # 첫 점이 시작점
            self.assertTrue(all(0 <= p[2] < i for i, p in enumerate(pts) if i))  # 앞 점은 목록 안의 앞쪽 점

    def list_html(self, category):
        c = dho_webapp.app.test_client()
        with c.session_transaction(base_url=BASE) as sess:
            sess["user_id"] = self.uid
        return c.get(f"/{category}", base_url=BASE).get_data(as_text=True)

    def test_sea_list_has_overview_and_draw_buttons(self):
        html = self.list_html("sea")
        self.assertIn("해역조사 전체 지도", html)
        self.assertIn('id="sea-survey-draw-modal"', html)
        self.assertIn("sea_survey_draw.js", html)
        self.assertEqual(html.count("<polyline"), 419 - 125)

    def test_other_list_has_no_survey_buttons(self):
        html = self.list_html("city")
        self.assertNotIn("해역조사 전체 지도", html)
        self.assertNotIn("sea_survey_draw.js", html)

    def test_other_category_has_no_survey(self):
        with dho_webapp.app.test_request_context(base_url=BASE):  # 도시 판매 표가 url_for로 링크를 만든다
            db = dho_webapp.get_db()
            city = db.execute("SELECT item_id FROM refined.city LIMIT 1").fetchone()["item_id"]
            self.assertIsNone(dho_webapp.refined_detail(db, "city", city, [])["sea_survey"])


if __name__ == "__main__":
    unittest.main()
