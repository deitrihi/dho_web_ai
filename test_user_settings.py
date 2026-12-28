# 로그인 사용자별 설정(검색 정렬, 정박 페널티, 생산 출발/도착지) 저장 테스트 (DATABASE_URL의 Postgres 필요)
import os
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg
from flask import session

import dho_webapp

BASE = "https://dho.test"


def make_user(sub):
    with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
        return conn.execute(
            "INSERT INTO users (google_sub, email, name) VALUES (%s, %s, %s) "
            "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id",
            (sub, f"{sub}@example.com", sub),
        ).fetchone()[0]


def q_count():
    with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
        return conn.execute("SELECT COUNT(*) FROM shared_results").fetchone()[0]


def global_state():
    with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
        return (
            conn.execute("SELECT group_title, sort_order FROM search_group_order ORDER BY 1").fetchall(),
            conn.execute("SELECT category, sort_order FROM search_category_order ORDER BY 1").fetchall(),
            conn.execute("SELECT key, value FROM app_settings ORDER BY 1").fetchall(),
        )


class UserSettingsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = make_user("test-sub-settings-a")
        cls.b = make_user("test-sub-settings-b")
        cls.global_before = global_state()
        # 기존 webapp(/public 밖)은 허용 계정 전용(plan-public-page.md)
        cls.emails = {"test-sub-settings-a@example.com", "test-sub-settings-b@example.com"}
        dho_webapp.ALLOWED_EMAILS.update(cls.emails)

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-settings-%'")  # user_settings는 CASCADE
        dho_webapp.ALLOWED_EMAILS.difference_update(cls.emails)

    def client(self, user_id=None):
        c = dho_webapp.app.test_client()
        if user_id:
            with c.session_transaction(base_url=BASE) as s:
                s["user_id"] = user_id
        return c

    def group_order(self, user_id=None):
        with dho_webapp.app.test_request_context(base_url=BASE):
            if user_id:
                session["user_id"] = user_id
            return dho_webapp.get_search_group_order(dho_webapp.get_db())

    def test_group_order_is_per_user_and_global_untouched(self):
        default = self.group_order()
        first = default[0]
        self.client(self.a).post("/settings/move-group", data={"group_title": first, "direction": "down"}, base_url=BASE)
        a_order = self.group_order(self.a)
        self.assertEqual(a_order[1], first)
        self.assertEqual(self.group_order(self.b), default)
        self.assertEqual(self.group_order(), default)
        self.assertEqual(global_state(), self.global_before)

    def test_display_defaults_to_light_and_pretendard(self):
        html = self.client(self.b).get("/settings/display", base_url=BASE).get_data(as_text=True)
        self.assertIn('data-bs-theme="light"', html)
        self.assertIn('--site-font: "Pretendard Variable"', html)

    def test_display_choice_is_per_user(self):
        c = self.client(self.a)
        r = c.post("/settings/display", data={"theme": "night", "font": "plex"}, base_url=BASE)
        self.assertEqual(r.status_code, 302)
        html = c.get("/settings/account", base_url=BASE).get_data(as_text=True)
        self.assertIn('data-bs-theme="dark"', html)
        self.assertIn('--site-font: "IBM Plex Sans KR"', html)
        self.assertNotIn("public-site", html)  # 공개 화면 전용 규칙은 붙지 않는다
        other = self.client(self.b).get("/settings/account", base_url=BASE).get_data(as_text=True)
        self.assertIn('data-bs-theme="light"', other)

    def test_display_rejects_unknown_values_and_anonymous(self):
        c = self.client(self.b)
        self.assertEqual(c.post("/settings/display", data={"theme": "x", "font": "noto"}, base_url=BASE).status_code, 400)
        self.assertEqual(c.post("/settings/display", data={"theme": "light", "font": "x"}, base_url=BASE).status_code, 400)
        self.assertEqual(self.client().post("/settings/display", data={"theme": "night", "font": "noto"}, base_url=BASE).status_code, 403)

    def test_category_order_is_per_user(self):
        with dho_webapp.app.test_request_context(base_url=BASE):
            db = dho_webapp.get_db()
            group = dho_webapp.get_search_group_order(db)[0]
            cats = dho_webapp.get_effective_category_order(db, group)
        self.client(self.a).post("/settings/move-category", data={"category": cats[0], "direction": "down"}, base_url=BASE)
        with dho_webapp.app.test_request_context(base_url=BASE):
            session["user_id"] = self.a
            db = dho_webapp.get_db()
            self.assertEqual(dho_webapp.get_effective_category_order(db, group)[1], cats[0])
            self.assertIn(group, dho_webapp.get_customized_search_groups(db))
        with dho_webapp.app.test_request_context(base_url=BASE):
            session["user_id"] = self.b
            self.assertEqual(dho_webapp.get_effective_category_order(dho_webapp.get_db(), group), cats)
        self.assertEqual(global_state(), self.global_before)

    def test_stop_penalty_is_per_user(self):
        with dho_webapp.app.test_request_context(base_url=BASE):
            default = dho_webapp.get_produce_stop_penalty(dho_webapp.get_db())
        self.client(self.b).post("/settings/produce-stop-penalty", data={"value": "1234"}, base_url=BASE)
        with dho_webapp.app.test_request_context(base_url=BASE):
            session["user_id"] = self.b
            self.assertEqual(dho_webapp.get_produce_stop_penalty(dho_webapp.get_db()), 1234)
        with dho_webapp.app.test_request_context(base_url=BASE):
            self.assertEqual(dho_webapp.get_produce_stop_penalty(dho_webapp.get_db()), default)

    def test_settings_split_into_section_pages(self):
        c = self.client(self.a)
        self.assertEqual(c.get("/settings", base_url=BASE).headers["Location"], "/settings/account")
        self.assertEqual(c.get("/settings/account", base_url=BASE).status_code, 200)
        users = c.get("/settings/users", base_url=BASE).get_data(as_text=True)
        self.assertIn("test-sub-settings-a@example.com", users)
        self.assertIn("test-sub-settings-b@example.com", users)
        self.assertNotIn('id="stop-penalty"', users)
        produce = c.get("/settings/produce", base_url=BASE).get_data(as_text=True)
        search = c.get("/settings/search", base_url=BASE).get_data(as_text=True)
        self.assertIn('id="stop-penalty"', produce)
        self.assertNotIn('id="settings-accordion"', produce)
        self.assertIn('id="settings-accordion"', search)
        self.assertNotIn('id="stop-penalty"', search)
        # 저장 후에는 해당 메뉴 페이지로 돌아온다
        r = c.post("/settings/produce-stop-penalty", data={"value": "500"}, base_url=BASE)
        self.assertEqual(r.headers["Location"], "/settings/produce")
        with dho_webapp.app.test_request_context(base_url=BASE):
            group = dho_webapp.get_search_group_order(dho_webapp.get_db())[0]
        r = c.post("/settings/move-group", data={"group_title": group, "direction": "up"}, base_url=BASE)
        self.assertEqual(r.headers["Location"], "/settings/search")

    def test_settings_shares_lists_share_pages(self):
        # 사이트 관리 > 공유 링크: 공유 페이지 건수·목록(plan-share-stats.md)
        tokens = ["test-share-stats-a", "test-share-stats-b"]
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            for t, user in zip(tokens, [self.a, None]):
                conn.execute(
                    "INSERT INTO shared_results (token, kind, path, query, title, snapshot_html, html_hash, created_by) "
                    "VALUES (%s, 'compare_page', '/public/compare', '', %s, '', %s, %s)", (t, t + "-title", t, user))
        try:
            total = q_count()
            html = self.client(self.a).get("/settings/shares", base_url=BASE).get_data(as_text=True)
            self.assertIn(f"전체 {total}", html)
            self.assertIn("test-share-stats-a-title", html)
            self.assertIn("/public/s/test-share-stats-b", html)
            self.assertIn("test-sub-settings-a@example.com", html)
            self.assertIn("비로그인", html)
            self.assertIn('href="/settings/shares"', html)
            self.assertEqual(self.client().get("/settings/shares", base_url=BASE).status_code, 302)
        finally:
            with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
                conn.execute("DELETE FROM shared_results WHERE token = ANY(%s)", (tokens,))

    def test_anonymous_cannot_save_settings(self):
        # 설정 화면은 허용 계정 전용 — 비로그인 POST는 403, GET은 공개 페이지로
        r = self.client().post("/settings/produce-stop-penalty", data={"value": "1"}, base_url=BASE)
        self.assertEqual(r.status_code, 403)
        self.assertEqual(global_state(), self.global_before)
        self.assertEqual(self.client().get("/settings", base_url=BASE).headers["Location"], "/public/")

    def test_produce_ends_logged_in_saved_to_account(self):
        app = dho_webapp.app
        # 로그인 전 쿠키에 남은 값은 계정에 값이 없을 때 이어서 쓴다
        with app.test_request_context("/produce", base_url=BASE, headers={"Cookie": "produce_start=Lisboa"}):
            session["user_id"] = self.a
            self.assertEqual(dho_webapp.produce_ends()["start"], "Lisboa")
        # 계정에 저장하고 쿠키는 건드리지 않는다
        with app.test_request_context("/produce?start=Sevilla", base_url=BASE):
            session["user_id"] = self.a
            resp = app.make_response("")
            dho_webapp.save_produce_ends(resp, dho_webapp.produce_ends())
            self.assertNotIn("Set-Cookie", resp.headers)
        with app.test_request_context("/produce", base_url=BASE, headers={"Cookie": "produce_start=Lisboa"}):
            session["user_id"] = self.a
            self.assertEqual(dho_webapp.produce_ends()["start"], "Sevilla")
        # 자동(빈 값)으로 바꾸면 예전 쿠키 값으로 되살아나지 않는다
        with app.test_request_context("/produce?start=", base_url=BASE):
            session["user_id"] = self.a
            dho_webapp.save_produce_ends(app.make_response(""), dho_webapp.produce_ends())
        with app.test_request_context("/produce", base_url=BASE, headers={"Cookie": "produce_start=Lisboa"}):
            session["user_id"] = self.a
            self.assertIsNone(dho_webapp.produce_ends()["start"])
        # 다른 사용자는 영향 없음
        with app.test_request_context("/produce", base_url=BASE):
            session["user_id"] = self.b
            self.assertIsNone(dho_webapp.produce_ends()["start"])

    def test_produce_ends_anonymous_uses_cookie(self):
        app = dho_webapp.app
        with app.test_request_context("/produce?end=Sevilla", base_url=BASE):
            resp = app.make_response("")
            dho_webapp.save_produce_ends(resp, dho_webapp.produce_ends())
            self.assertIn("produce_end=Sevilla", resp.headers.get("Set-Cookie", ""))


class ClientStateTest(unittest.TestCase):
    """작업 중 목록(생산 담기·비교) 계정 동기화 API"""

    @classmethod
    def setUpClass(cls):
        cls.a = make_user("test-sub-settings-state-a")
        # 기존 webapp(/public 밖)은 허용 계정 전용(plan-public-page.md)
        cls.emails = {"test-sub-settings-state-a@example.com"}
        dho_webapp.ALLOWED_EMAILS.update(cls.emails)

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-settings-state-%'")
        dho_webapp.ALLOWED_EMAILS.difference_update(cls.emails)

    def put(self, c, key, body):
        return c.put(f"/me/state/{key}", json=body, base_url=BASE)

    def client(self, user_id=None):
        c = dho_webapp.app.test_client()
        if user_id:
            with c.session_transaction(base_url=BASE) as s:
                s["user_id"] = user_id
        return c

    def state(self):
        with dho_webapp.app.test_request_context(base_url=BASE):
            return dho_webapp.get_client_state({"id": self.a})

    def test_anonymous_rejected(self):
        self.assertEqual(self.put(self.client(), "dho-compare", {"value": [], "ts": 1}).status_code, 403)  # 게이트
        r = self.client().put("/public/me/state/dho-compare", json={"value": [], "ts": 1}, base_url=BASE)
        self.assertEqual(r.status_code, 401)

    def test_validation(self):
        c = self.client(self.a)
        self.assertEqual(self.put(c, "other-key", {"value": [], "ts": 1}).status_code, 404)
        self.assertEqual(self.put(c, "dho-compare", {"value": "x", "ts": 1}).status_code, 400)
        self.assertEqual(self.put(c, "dho-compare", {"value": [1], "ts": 1}).status_code, 400)
        self.assertEqual(self.put(c, "dho-compare", {"value": [], "ts": "1"}).status_code, 400)

    def test_newer_wins_and_embedded_in_page(self):
        c = self.client(self.a)
        self.assertEqual(self.put(c, "dho-produce", {"value": ["10:2"], "ts": 200}).status_code, 204)
        self.put(c, "dho-produce", {"value": ["old"], "ts": 100})  # 늦게 도착한 예전 요청은 무시
        self.assertEqual(self.state()["dho-produce"], {"value": ["10:2"], "ts": 200})
        self.put(c, "dho-produce", {"value": ["10:2", "11:1"], "ts": 300})
        self.assertEqual(self.state()["dho-produce"]["value"], ["10:2", "11:1"])
        html = c.get("/", base_url=BASE).get_data(as_text=True)
        self.assertIn('id="dho-user-state"', html)
        self.assertIn('"11:1"', html)
        self.assertNotIn('id="dho-user-state"', self.client().get("/", base_url=BASE).get_data(as_text=True))



class RateCalcBasesTest(unittest.TestCase):
    """기준 시세 계산기 — 게임 서버별 기준값은 계정에(비로그인은 쿠키에) 저장된다."""
    URL = "/rate-calc/bases"

    @classmethod
    def setUpClass(cls):
        cls.a = make_user("test-sub-rate-a")
        cls.b = make_user("test-sub-rate-b")
        cls.emails = {"test-sub-rate-a@example.com", "test-sub-rate-b@example.com"}
        dho_webapp.ALLOWED_EMAILS.update(cls.emails)

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-rate-%'")
        dho_webapp.ALLOWED_EMAILS.difference_update(cls.emails)

    def client(self, user_id):
        c = dho_webapp.app.test_client()
        with c.session_transaction(base_url=BASE) as s:
            s["user_id"] = user_id
        return c

    def test_per_server_and_per_user(self):
        c = self.client(self.a)
        self.assertEqual(c.get(self.URL, base_url=BASE).get_json(),
                         {"servers": dho_webapp.GAME_SERVERS, "bases": {}})
        r = c.post(self.URL, json={"server": "헬레네", "r1": "1,000", "r2": "3"}, base_url=BASE)
        self.assertEqual(r.get_json()["bases"], {"헬레네": {"r1": "1,000", "r2": "3"}})
        c.post(self.URL, json={"server": "폴라리스", "r1": "120", "r2": "1.5"}, base_url=BASE)
        c.post(self.URL, json={"server": "헬레네", "r1": "900", "r2": "3"}, base_url=BASE)
        self.assertEqual(c.get(self.URL, base_url=BASE).get_json()["bases"],
                         {"헬레네": {"r1": "900", "r2": "3"}, "폴라리스": {"r1": "120", "r2": "1.5"}})
        self.assertEqual(self.client(self.b).get(self.URL, base_url=BASE).get_json()["bases"], {})

    def test_rejects_bad_values(self):
        c = self.client(self.b)
        for body in ({"server": "없는서버", "r1": "1", "r2": "1"}, {"server": "헬레네", "r1": "0", "r2": "1"},
                     {"server": "헬레네", "r1": "abc", "r2": "1"}, {"server": "헬레네", "r1": 100, "r2": "1"},
                     {"server": "헬레네", "r1": "1" * 31, "r2": "1"}):
            self.assertEqual(c.post(self.URL, json=body, base_url=BASE).status_code, 400, body)
        self.assertEqual(c.get(self.URL, base_url=BASE).get_json()["bases"], {})

    def test_admin_token_without_login_uses_cookie(self):
        c, h = dho_webapp.app.test_client(), {"Authorization": "Bearer test-admin-token"}
        r = c.post(self.URL, json={"server": "에이레네", "r1": "50", "r2": "2"}, headers=h, base_url=BASE)
        self.assertIn("rate_calc_bases=", r.headers["Set-Cookie"])
        self.assertEqual(c.get(self.URL, headers=h, base_url=BASE).get_json()["bases"], {"에이레네": {"r1": "50", "r2": "2"}})

    def test_menu_button_and_popup_on_full_and_public_site(self):
        html = self.client(self.a).get("/", base_url=BASE).get_data(as_text=True)
        self.assertIn("data-rate-calc-open", html)
        self.assertIn('id="rate-calc"', html)
        html = dho_webapp.app.test_client().get("/public/", base_url=BASE).get_data(as_text=True)
        self.assertIn("data-rate-calc-open", html)
        self.assertIn('data-url="/public/rate-calc/bases"', html)

    def test_public_visitor_saves_in_cookie(self):
        c = dho_webapp.app.test_client()
        r = c.post("/public" + self.URL, json={"server": "폴라리스", "r1": "10,000,000,000", "r2": "11,500"}, base_url=BASE)
        self.assertEqual(r.status_code, 200)
        self.assertIn("rate_calc_bases=", r.headers["Set-Cookie"])
        self.assertEqual(c.get("/public" + self.URL, base_url=BASE).get_json()["bases"],
                         {"폴라리스": {"r1": "10,000,000,000", "r2": "11,500"}})


if __name__ == "__main__":
    unittest.main()
