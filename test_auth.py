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

    def test_anonymous_sent_to_public_page(self):
        r = self.client().get("/", base_url=BASE)
        self.assertEqual((r.status_code, r.headers["Location"]), (302, "/public/"))
        html = self.client().get("/public/", base_url=BASE).get_data(as_text=True)
        self.assertIn("로그인", html)
        self.assertNotIn("링크로 등록", html)

    def test_anonymous_get_edit_redirects_to_public(self):
        r = self.client().get("/import", base_url=BASE)
        self.assertEqual((r.status_code, r.headers["Location"]), (302, "/public/"))

    def test_anonymous_post_edit_forbidden(self):
        r = self.client().post("/import", data={"url": ""}, base_url=BASE)
        self.assertEqual(r.status_code, 403)

    def test_viewer_forbidden(self):
        c = self.client(self.viewer_id)
        self.assertEqual(c.get("/import", base_url=BASE).headers["Location"], "/public/")
        self.assertEqual(c.post("/import", data={"url": ""}, base_url=BASE).status_code, 403)
        html = c.get("/public/", base_url=BASE).get_data(as_text=True)
        self.assertIn("로그아웃", html)
        self.assertNotIn("전체 기능", html)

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

    def test_auth_check_chat_key(self):
        # 음성 비서: scope chat 키 → 발급자, 그 밖의 키·폐기 키는 거절
        def issue(name, scope, owner):
            key = dho_webapp.API_KEY_PREFIX + name
            with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
                conn.execute("INSERT INTO api_keys (name, key_hash, key_prefix, created_by, scope) VALUES (%s, %s, %s, %s, %s)",
                             (name, dho_webapp.hash_api_key(key), key[:10], owner, scope))
            return key

        def check(key):
            return self.client().get("/auth/check", base_url=BASE, headers={"Authorization": f"Bearer {key}"})

        try:
            r = check(issue("test-auth-chat-editor", "chat", self.editor_id))
            self.assertEqual((r.status_code, r.json["email"]), (200, "editor@example.com"))
            self.assertEqual(check(issue("test-auth-chat-viewer", "chat", self.viewer_id)).status_code, 403)
            self.assertEqual(check(issue("test-auth-api-editor", "api", self.editor_id)).status_code, 403)
            self.assertEqual(check("dho_no-such-key").status_code, 401)
            with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
                conn.execute("UPDATE api_keys SET revoked_at = now() WHERE name = 'test-auth-chat-editor'")
            self.assertEqual(check(dho_webapp.API_KEY_PREFIX + "test-auth-chat-editor").status_code, 401)
        finally:
            with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
                conn.execute("DELETE FROM api_keys WHERE name LIKE 'test-auth-%'")

    def test_safe_next(self):
        with dho_webapp.app.test_request_context():
            self.assertEqual(dho_webapp._safe_next("/produce?a=1"), "/produce?a=1")
            for bad in ["https://evil.com", "//evil.com", "/\\evil.com", None, ""]:
                self.assertEqual(dho_webapp._safe_next(bad), "/")


if __name__ == "__main__":
    unittest.main()
