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

    def test_overview_has_every_sea(self):
        with dho_webapp.app.app_context():
            o = dho_webapp.sea_survey_overview(dho_webapp.get_db())
        self.assertEqual(o["count"], 125)
        spares = sum(m["color"] == dho_webapp.SURVEY_SPARE_COLOR for m in o["map"]["marks"])
        self.assertEqual(len(o["map"]["marks"]), 125 + spares)  # 시작점 + 예비 점
        self.assertEqual(len(o["map"]["lines"]) + len(o["map"]["dashes"]), 419 - 125)  # 시작점 빼고 점마다 앞 점과 선 하나

    def test_draw_json_is_public_with_valid_parents(self):
        r = dho_webapp.app.test_client().get("/public/sea-survey/draw.json", base_url=BASE)  # 로그인 없이
        self.assertEqual(r.status_code, 200)
        d = r.get_json()
        self.assertEqual((d["map_w"], d["map_h"]), (4096, 2048))
        self.assertEqual(len(d["seas"]), 125)
        self.assertEqual(sum(len(pts) for pts in d["seas"]), 419)
        for pts in d["seas"]:
            self.assertEqual(pts[0][2], -1)  # 첫 점이 시작점
            self.assertTrue(all(0 <= p[2] < i for i, p in enumerate(pts) if i))  # 앞 점은 목록 안의 앞쪽 점
            self.assertTrue(all(p[3] in (0, 1) for p in pts))  # 예비 여부

    def page_html(self, path, login=True):
        c = dho_webapp.app.test_client()
        if login:
            with c.session_transaction(base_url=BASE) as sess:
                sess["user_id"] = self.uid
        r = c.get(path, base_url=BASE)
        self.assertEqual(r.status_code, 200)
        return r.get_data(as_text=True)

    def test_sea_list_has_overview_and_draw_buttons(self):
        html = self.page_html("/sea")
        self.assertIn("해역조사 전체 지도", html)
        self.assertIn('data-bs-target="#sea-survey-draw-modal">내 지도에 그리기', html)
        self.assertEqual(html.count('id="sea-survey-draw-modal"'), 1)  # 전역 팝업 하나만
        self.assertEqual(html.count("<polyline"), 419 - 125)

    def test_any_page_has_sidebar_draw_popup(self):
        html = self.page_html("/city")
        self.assertNotIn("해역조사 전체 지도", html)
        self.assertIn("내 지도에 해역조사 그리기</button>", html)
        self.assertLess(html.index("내 지도에 해역조사 그리기"), html.index("교역품 매각 단가"))  # 매각 단가 위
        self.assertEqual(html.count('id="sea-survey-draw-modal"'), 1)
        self.assertIn("/public/sea-survey/draw.json", html)

    def test_public_index_card_and_draw_page(self):
        index = self.page_html("/public/", login=False)
        self.assertIn("해역조사 지도 그리기", index)
        self.assertIn('href="/public/sea-survey/draw"', index)
        page = self.page_html("/public/sea-survey/draw", login=False)
        self.assertIn('id="ssd-save"', page)
        self.assertIn("sea_survey_draw.js", page)
        self.assertNotIn('id="sea-survey-draw-modal"', page)  # 공개는 팝업이 아니라 페이지

    def test_loader_keeps_existing_table(self):
        before = self.survey(BALTIC)["points"]
        build_sea_survey.main()  # --reset 없으면 사이트에서 고친 DB를 덮어쓰지 않는다(예전 종류 '경유'만 '경유지'로)
        self.assertEqual([{**p, "종류": p["종류"].replace("경유지", "경유")} for p in self.survey(BALTIC)["points"]],
                         [{**p, "종류": p["종류"].replace("경유지", "경유")} for p in before])
        with dho_webapp.app.app_context():
            kinds = {r["종류"] for r in dho_webapp.get_db().execute('SELECT DISTINCT "종류" FROM refined.sea_survey')}
        self.assertLessEqual(kinds, set(dho_webapp.SURVEY_KINDS))

    def put(self, points, login=True, sea=BALTIC):
        c = dho_webapp.app.test_client()
        if login:
            with c.session_transaction(base_url=BASE) as sess:
                sess["user_id"] = self.uid
        return c.put(f"/sea/{sea}/survey", json={"points": points}, base_url=BASE)

    def test_save_replaces_points_and_renumbers(self):
        orig = [{"x": p["X"], "y": p["Y"], "kind": p["종류"].replace("경유지", "경유").replace("경유", "경유지")}
                for p in self.survey(BALTIC)["points"]]  # 예전 이름 '경유'가 남아 있어도 되돌릴 수 있게
        link = lambda: dho_webapp.get_db().execute(  # noqa: E731
            'SELECT DISTINCT "링크 번호" FROM refined.sea_survey WHERE "해역" = %s', (BALTIC,)).fetchall()
        with dho_webapp.app.app_context():
            link_before = link()
        try:
            # 끝에서 둘째 점을 시작으로(원래 시작은 경유지), 끝에 예비 점 추가
            moved = [{**orig[1], "kind": "시작"}, {**orig[0], "kind": "경유지"}] + orig[2:] + [{"x": 16000, "y": 1000, "kind": "예비"}]
            self.assertEqual(self.put(moved).status_code, 200)
            pts = self.survey(BALTIC)["points"]
            self.assertEqual([p["순서"] for p in pts], list(range(len(orig) + 1)))
            self.assertEqual([p["앞 순서"] for p in pts], [None] + list(range(len(orig))))  # 한 줄 경로
            self.assertEqual([p["종류"] for p in pts], ["시작", "경유지"] + ["경유지"] * (len(orig) - 2) + ["예비"])
            self.assertEqual((pts[0]["X"], pts[-1]["X"]), (orig[1]["x"], 16000))
            m = self.survey(BALTIC)["map"]
            self.assertEqual([k["spare"] for k in m["marks"]][-1], True)
            self.assertEqual((len(m["lines"]), len(m["dashes"])), (len(orig) - 1, 1))  # 예비로 가는 선만 점선
            o = dho_webapp.app.test_client().get("/public/sea-survey/draw.json", base_url=BASE).get_json()
            self.assertTrue(any(p[3] for pts in o["seas"] for p in pts))  # 그리기 데이터에도 예비 표시

            with dho_webapp.app.app_context():
                self.assertEqual(link(), link_before)  # 링크 번호 유지
        finally:
            self.assertEqual(self.put(orig).status_code, 200)
        self.assertEqual(len(self.survey(BALTIC)["points"]), len(orig))

    def test_save_rejects_bad_points_without_change(self):
        before = self.survey(BALTIC)["points"]
        bad = [
            [{"x": 1, "y": 1, "kind": "시작"}, {"x": 2, "y": 2, "kind": "시작"}],  # 시작이 둘
            [{"x": 1, "y": 1, "kind": "경유지"}],  # 0번이 시작이 아님
            [{"x": 1, "y": 1, "kind": "시작"}, {"x": 2, "y": 2, "kind": "경유"}],  # 없는 종류
            [{"x": 16384, "y": 1, "kind": "시작"}],  # 지도 밖
            [{"x": 1.5, "y": 1, "kind": "시작"}],  # 정수 아님
        ]
        for pts in bad:
            r = self.put(pts)
            self.assertEqual(r.status_code, 400, pts)
            self.assertIn("error", r.get_json())
        self.assertEqual(self.survey(BALTIC)["points"], before)

    def test_save_needs_allowed_user(self):
        self.assertEqual(self.put([], login=False).status_code, 403)

    def test_edit_page_and_detail_links(self):
        page = self.page_html(f"/sea/{BALTIC}/survey/edit")
        self.assertIn('id="sse-data"', page)
        self.assertIn("sea_survey_edit.js", page)
        self.assertIn(f"/sea/{BALTIC}/survey/edit", self.page_html(f"/sea/{BALTIC}"))  # 경로 수정 링크
        with dho_webapp.app.app_context():
            empty = dho_webapp.get_db().execute(
                'SELECT item_id FROM refined.sea WHERE item_id NOT IN (SELECT "해역" FROM refined.sea_survey) LIMIT 1'
            ).fetchone()["item_id"]
            data = dho_webapp.sea_survey_editor_data(dho_webapp.get_db(), empty, {"동": 1280, "서": 768, "남": 2560, "북": 1536})
        self.assertEqual(data["points"], [])
        self.assertEqual(data["bound"], [192.0, 384.0, 128.0, 256.0])
        self.assertIn("경로 추가", self.page_html(f"/sea/{empty}"))

    def test_other_category_has_no_survey(self):
        with dho_webapp.app.test_request_context(base_url=BASE):  # 도시 판매 표가 url_for로 링크를 만든다
            db = dho_webapp.get_db()
            city = db.execute("SELECT item_id FROM refined.city LIMIT 1").fetchone()["item_id"]
            self.assertIsNone(dho_webapp.refined_detail(db, "city", city, [])["sea_survey"])

    def test_glyph_samples_save_and_validate(self):
        c = dho_webapp.app.test_client()
        url = "/sea/survey/glyphs"
        self.assertNotEqual(c.get(url, base_url=BASE).status_code, 200)  # 비로그인 거부
        with c.session_transaction(base_url=BASE) as sess:
            sess["user_id"] = self.uid
        shape = "3x2:fc"  # 3×2 = 6비트 → hex 2자리
        try:
            self.assertEqual(c.post(url, json={"samples": [{"shape": shape, "ch": "7"}]}, base_url=BASE).get_json(), {"saved": 1})
            self.assertEqual(c.post(url, json={"samples": [{"shape": shape, "ch": "("}]}, base_url=BASE).status_code, 200)  # 덮어쓰기
            self.assertIn([shape, "("], c.get(url, base_url=BASE).get_json()["samples"])
            for bad in ([], [{"shape": shape, "ch": "a"}], [{"shape": "3x2:f", "ch": "1"}], [{"shape": "65x1:" + "f" * 17, "ch": "1"}],
                        [{"shape": "0x2:f", "ch": "1"}], ["x"]):
                self.assertEqual(c.post(url, json={"samples": bad}, base_url=BASE).status_code, 400, bad)
        finally:
            with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
                conn.execute("DELETE FROM sea_survey_glyphs WHERE shape = %s", (shape,))

    def test_edit_page_has_capture_popup(self):
        page = self.page_html(f"/sea/{BALTIC}/survey/edit")
        self.assertIn('id="ssc-modal"', page)
        self.assertIn('data-glyphs-url="/sea/survey/glyphs"', page)
        self.assertIn("sea_survey_capture.js", page)


if __name__ == "__main__":
    unittest.main()
