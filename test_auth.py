# Google 로그인 세션과 허용 이메일 편집 권한 테스트 (DATABASE_URL의 Postgres 필요)
import os
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ["ALLOWED_EMAILS"] = "Editor@Example.com"
os.environ["ADMIN_TOKEN"] = "test-admin-token"

import psycopg

import dho_webapp

BASE = "https://dho.test"


def make_user(sub, email):
    with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
        return conn.execute(
            "INSERT INTO users (google_sub, email, name) VALUES (%s, %s, %s) "
            "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id",
            (sub, email, sub),
        ).fetchone()[0]


class AuthTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.editor_id = make_user("test-sub-editor", "editor@example.com")
        cls.viewer_id = make_user("test-sub-viewer", "viewer@example.com")

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-%'")

    def client(self, user_id=None):
        c = dho_webapp.app.test_client()
        if user_id:
            with c.session_transaction(base_url=BASE) as s:
                s["user_id"] = user_id
        return c

    def test_anonymous_sees_site_without_edit_links(self):
        r = self.client().get("/", base_url=BASE)
        self.assertEqual(r.status_code, 200)
        html = r.get_data(as_text=True)
        self.assertIn("로그인", html)
        self.assertNotIn("링크로 등록", html)

    def test_anonymous_get_edit_redirects_to_login(self):
        r = self.client().get("/import", base_url=BASE)
        self.assertEqual(r.status_code, 302)
        self.assertIn("/login?next=/import", r.headers["Location"])

    def test_anonymous_post_edit_forbidden(self):
        r = self.client().post("/import", data={"url": ""}, base_url=BASE)
        self.assertEqual(r.status_code, 403)

    def test_viewer_forbidden(self):
        c = self.client(self.viewer_id)
        self.assertEqual(c.get("/import", base_url=BASE).status_code, 403)
        html = c.get("/", base_url=BASE).get_data(as_text=True)
        self.assertIn("로그아웃", html)
        self.assertNotIn("링크로 등록", html)

    def test_editor_allowed_case_insensitive(self):
        c = self.client(self.editor_id)
        self.assertEqual(c.get("/import", base_url=BASE).status_code, 200)
        self.assertIn("링크로 등록", c.get("/", base_url=BASE).get_data(as_text=True))

    def test_admin_token_passes(self):
        r = self.client().post(
            "/import", data={"url": "not-a-link"}, base_url=BASE,
            headers={"Authorization": "Bearer test-admin-token"},
        )
        self.assertEqual(r.status_code, 200)  # 데코레이터 통과 → 잘못된 링크 안내 화면

    def test_login_redirects_to_google_with_https_callback(self):
        # nginx가 붙이는 X-Forwarded-Proto/Host를 ProxyFix가 반영하는지
        r = self.client().get(
            "/login?next=/settings", base_url="http://webapp:5050",
            headers={"X-Forwarded-Proto": "https", "X-Forwarded-Host": "dho.deitrihi.dev"},
        )
        self.assertEqual(r.status_code, 302)
        loc = r.headers["Location"]
        self.assertTrue(loc.startswith("https://accounts.google.com/"))
        self.assertIn("redirect_uri=https%3A%2F%2Fdho.deitrihi.dev%2Fauth%2Fcallback", loc)

    def test_logout_clears_session(self):
        c = self.client(self.editor_id)
        c.post("/logout", base_url=BASE)
        self.assertEqual(c.get("/import", base_url=BASE).status_code, 302)

    def test_auth_check_for_chat(self):
        self.assertEqual(self.client().get("/auth/check", base_url=BASE).status_code, 401)
        r = self.client(self.viewer_id).get("/auth/check", base_url=BASE)
        self.assertEqual((r.status_code, r.json["email"]), (403, "viewer@example.com"))
        self.assertEqual(self.client(self.editor_id).get("/auth/check", base_url=BASE).status_code, 200)

    # 외부 공개 범위 게이트(plan-public-gate.md)
    PUBLIC_PATHS = ["/", "/compare", "/produce", "/recipe", "/compare/search?q=a"]
    BLOCKED_PATHS = ["/search?q=a", "/settings", "/assistant"]

    def test_public_paths_open_to_anonymous_and_viewer(self):
        for uid in (None, self.viewer_id):
            c = self.client(uid)
            for path in self.PUBLIC_PATHS:
                self.assertEqual(c.get(path, base_url=BASE).status_code, 200, (uid, path))

    def test_blocked_paths_anonymous_redirects_to_login(self):
        for path in self.BLOCKED_PATHS:
            r = self.client().get(path, base_url=BASE)
            self.assertEqual(r.status_code, 302, path)
            self.assertIn("/login?next=", r.headers["Location"])

    def test_blocked_paths_viewer_forbidden(self):
        c = self.client(self.viewer_id)
        for path in self.BLOCKED_PATHS:
            self.assertEqual(c.get(path, base_url=BASE).status_code, 403, path)
        self.assertEqual(c.post("/settings/produce-stop-penalty", data={"value": "1"}, base_url=BASE).status_code, 403)
        self.assertEqual(c.post("/recipe/1/comments", data={"content": "hi"}, base_url=BASE).status_code, 403)

    def test_blocked_paths_open_to_editor(self):
        c = self.client(self.editor_id)
        for path in self.BLOCKED_PATHS:
            self.assertEqual(c.get(path, base_url=BASE).status_code, 200, path)

    def test_viewer_menu_hides_full_features(self):
        html = self.client(self.viewer_id).get("/", base_url=BASE).get_data(as_text=True)
        for hidden in ['role="search"', "chat.ai", 'aria-label="설정"']:
            self.assertNotIn(hidden, html)
        self.assertIn("비교", html)
        editor_html = self.client(self.editor_id).get("/", base_url=BASE).get_data(as_text=True)
        for shown in ['role="search"', "chat.ai", 'aria-label="설정"']:
            self.assertIn(shown, editor_html)

    def test_unknown_path_still_404(self):
        self.assertEqual(self.client().get("/no/such/path/x", base_url=BASE).status_code, 404)

    def test_safe_next(self):
        with dho_webapp.app.test_request_context():
            self.assertEqual(dho_webapp._safe_next("/produce?a=1"), "/produce?a=1")
            for bad in ["https://evil.com", "//evil.com", "/\\evil.com", None, ""]:
                self.assertEqual(dho_webapp._safe_next(bad), "/")


if __name__ == "__main__":
    unittest.main()
