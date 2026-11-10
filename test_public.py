# 외부 공개 페이지(/public)와 기존 webapp 허용 계정 게이트 테스트 (DATABASE_URL의 Postgres 필요)
import os
import re
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

BASE = "https://dho.test"
LINK_RE = re.compile(r'(?:href|action|data-[a-z-]*url)="(/[^"]*)"')


def q(sql, args=()):
    with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
        return conn.execute(sql, args).fetchall()


def make_user(sub, email):
    with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
        return conn.execute(
            "INSERT INTO users (google_sub, email, name) VALUES (%s, %s, %s) "
            "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id",
            (sub, email, sub),
        ).fetchone()[0]


class PublicPageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.viewer = make_user("test-sub-public-viewer", "public-viewer@example.com")
        cls.editor = make_user("test-sub-public-editor", "public-editor@example.com")
        dho_webapp.ALLOWED_EMAILS.add("public-editor@example.com")
        # 재료 트리에 다른 카테고리 재료가 있는 레시피
        cls.recipe = q(
            "SELECT item_id FROM items_core WHERE category = 'recipe' ORDER BY item_id LIMIT 1 OFFSET 50")[0][0]
        cls.ship = q("SELECT item_id FROM items_core WHERE category = 'ship' ORDER BY item_id LIMIT 1")[0][0]

    @classmethod
    def tearDownClass(cls):
        dho_webapp.ALLOWED_EMAILS.discard("public-editor@example.com")
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-public-%'")  # saved_results는 CASCADE

    def client(self, user_id=None):
        c = dho_webapp.app.test_client()
        if user_id:
            with c.session_transaction(base_url=BASE) as s:
                s["user_id"] = user_id
        return c

    def public_pages(self):
        r = self.recipe
        return ["/public/", "/public/compare", f"/public/compare?items=ship:{self.ship},recipe:{r}",
                "/public/produce", f"/public/produce?items={r}", "/public/recipe", f"/public/recipe/{r}",
                f"/public/recipe/{r}/produce"]

    def test_public_pages_open_and_links_stay_inside(self):
        for uid in (None, self.viewer):
            c = self.client(uid)
            for path in self.public_pages():
                r = c.get(path, base_url=BASE)
                self.assertEqual(r.status_code, 200, (uid, path))
                leaks = {h for h in LINK_RE.findall(r.get_data(as_text=True))
                         if not h.startswith(("/public", "/static", "/login", "/logout"))}
                self.assertEqual(leaks, set(), (uid, path))

    def test_non_recipe_items_are_plain_text(self):
        html = self.client().get(f"/public/compare?items=ship:{self.ship},recipe:{self.recipe}",
                                 base_url=BASE).get_data(as_text=True)
        self.assertNotIn(f"/ship/{self.ship}", html)
        self.assertIn(f'href="/public/recipe/{self.recipe}"', html)

    def test_public_hides_full_features(self):
        html = self.client(self.viewer).get(f"/public/recipe/{self.recipe}", base_url=BASE).get_data(as_text=True)
        for hidden in ['role="search"', "chat.ai", 'id="wiki-comments"', 'id="sidebar"', "전체 기능"]:
            self.assertNotIn(hidden, html)
        self.assertIn("전체 기능", self.client(self.editor).get("/public/", base_url=BASE).get_data(as_text=True))

    def test_other_categories_not_public(self):
        self.assertEqual(self.client().get(f"/public/ship/{self.ship}", base_url=BASE).status_code, 404)

    def test_full_site_gate(self):
        paths = ["/", "/search?q=a", "/settings", "/compare", "/recipe", f"/recipe/{self.recipe}", "/assistant", "/saved"]
        for uid in (None, self.viewer):
            c = self.client(uid)
            for path in paths:
                r = c.get(path, base_url=BASE)
                self.assertEqual((r.status_code, r.headers.get("Location")), (302, "/public/"), (uid, path))
            self.assertEqual(c.post("/settings/produce-stop-penalty", data={"value": "1"}, base_url=BASE).status_code, 403)
        editor = self.client(self.editor)
        for path in paths:
            self.assertEqual(editor.get(path, base_url=BASE).status_code, 200, path)

    def test_gate_exemptions(self):
        c = self.client()
        self.assertEqual(c.get("/auth/check", base_url=BASE).status_code, 401)  # chat이 묻는 경로
        self.assertNotEqual(c.options("/wiki/refine", base_url=BASE).status_code, 302)  # Wiki.js CORS 사전 요청
        r = c.post("/import", data={"url": "not-a-link"}, base_url=BASE,
                   headers={"Authorization": "Bearer test-admin-token"})
        self.assertEqual(r.status_code, 200)  # sync 서비스

    def test_viewer_saves_from_public_page(self):
        c = self.client(self.viewer)
        page = c.get(f"/public/produce?items={self.recipe}", base_url=BASE).get_data(as_text=True)
        self.assertIn("새로 저장", page)
        self.assertIn('action="/public/saved"', page)
        r = c.post("/public/saved", data={"path": "/public/produce", "query": f"items={self.recipe}"}, base_url=BASE)
        self.assertEqual(r.status_code, 302, r.get_data(as_text=True)[:300])
        self.assertTrue(r.headers["Location"].startswith("/public/saved/"))
        sid = int(r.headers["Location"].rsplit("/", 1)[1])
        self.assertEqual(q("SELECT kind FROM saved_results WHERE id = %s", (sid,)), [("produce_cart",)])
        view = c.get(f"/public/saved/{sid}", base_url=BASE)
        self.assertEqual(view.status_code, 200)
        leaks = {h for h in LINK_RE.findall(view.get_data(as_text=True))
                 if not h.startswith(("/public", "/static", "/login", "/logout"))}
        self.assertEqual(leaks, set())
        self.assertEqual(c.post(f"/public/saved/{sid}/recompute", data={"version_id": q(
            "SELECT id FROM saved_versions WHERE saved_id = %s", (sid,))[0][0]}, base_url=BASE).status_code, 302)
        self.assertEqual(len(q("SELECT id FROM saved_versions WHERE saved_id = %s", (sid,))), 2)
        self.assertIn(f"/public/saved/{sid}", c.get("/public/saved", base_url=BASE).get_data(as_text=True))

    def test_viewer_state_sync_on_public(self):
        c = self.client(self.viewer)
        r = c.put("/public/me/state/dho-compare", json={"value": ["ship:1"], "ts": 5}, base_url=BASE)
        self.assertEqual(r.status_code, 204)
        self.assertIn('data-url="/public/me/state/__KEY__"', c.get("/public/", base_url=BASE).get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
