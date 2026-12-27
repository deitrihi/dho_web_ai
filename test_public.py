# 외부 공개 페이지(/public)와 기존 webapp 허용 계정 게이트 테스트 (DATABASE_URL의 Postgres 필요)
import os
import re
import unittest
from markupsafe import escape
from urllib.parse import quote, urlencode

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

    def test_public_uses_refined(self):
        if not q("SELECT 1 FROM information_schema.tables WHERE table_schema = 'refined' AND table_name = 'recipe'"):
            self.skipTest("정제 레시피 없음")
        rid = q("SELECT item_id FROM refined.recipe ORDER BY item_id LIMIT 1 OFFSET 50")[0][0]
        c = self.client()
        detail = c.get(f"/public/recipe/{rid}", base_url=BASE).get_data(as_text=True)
        self.assertIn('id="refined-heading"', detail)
        self.assertNotIn('id="raw-data"', detail)  # 정제 값이 보이면 원본 섹션은 공개에서 뺀다
        listing = c.get("/public/recipe", base_url=BASE).get_data(as_text=True)
        self.assertNotIn("원본으로 보기", listing)
        # 공개 비교·생산도 정제 데이터로
        with dho_webapp.app.test_request_context("/public/compare", base_url=BASE):
            self.assertTrue(dho_webapp.public_mode())
            db = dho_webapp.get_db()
            self.assertIsNotNone(dho_webapp.refined_compare_parts(db, "recipe", rid))
            self.assertTrue(dho_webapp._refined_on(db, "recipe"))

    def test_public_quest_combo(self):
        if not q("SELECT 1 FROM information_schema.tables WHERE table_schema = 'refined' AND table_name = 'quest_route'"):
            self.skipTest("정제 퀘스트 공략 없음")
        quests = [r[0] for r in q("SELECT item_id FROM refined.quest_route ORDER BY item_id LIMIT 2")]
        c = self.client()
        for path in ["/public/quest/route", f"/public/quest/route?items={quests[0]}",
                     f"/public/quest/route?items={','.join(map(str, quests))}"]:
            r = c.get(path, base_url=BASE)
            self.assertEqual(r.status_code, 200, path)
            html = r.get_data(as_text=True)
            leaks = {h for h in LINK_RE.findall(html) if not h.startswith(("/public", "/static", "/login", "/logout"))}
            self.assertEqual(leaks, set(), path)
        self.assertIn(f'data-entries=\'["{quests[0]}"]\'', c.get(f"/public/quest/route?items={quests[0]}", base_url=BASE).get_data(as_text=True))
        self.assertIn('href="/public/quest/route"', c.get("/public/", base_url=BASE).get_data(as_text=True))
        name = q("SELECT name FROM refined.quest WHERE item_id = %s", (quests[0],))[0][0]
        found = c.get("/public/compare/search?" + urlencode({"category": "quest", "q": name}), base_url=BASE).json["results"]
        self.assertIn(f"quest:{quests[0]}", [x["key"] for x in found])

    def test_public_goal_guide(self):
        if not q("SELECT 1 FROM information_schema.tables WHERE table_schema = 'refined' AND table_name = 'job'") \
                or not q("SELECT 1 FROM refined.job WHERE item_id = 2505"):
            self.skipTest("정제 직업 없음")
        c = self.client()
        for path in ["/public/goal", "/public/goal?" + urlencode({"q": "파티쉐"}),
                     "/public/job/2505/guide", "/public/job/2505/guide/route"]:
            r = c.get(path, base_url=BASE)
            self.assertEqual(r.status_code, 200, path)
            html = r.get_data(as_text=True)
            leaks = {h for h in LINK_RE.findall(html) if not h.startswith(("/public", "/static", "/login", "/logout"))}
            self.assertEqual(leaks, set(), path)
        found = c.get("/public/goal?" + urlencode({"q": "파티쉐"}), base_url=BASE).get_data(as_text=True)
        self.assertIn('href="/public/job/2505/guide"', found)
        guide = c.get("/public/job/2505/guide", base_url=BASE).get_data(as_text=True)
        self.assertIn('href="/public/job/2505/guide/route"', guide)
        self.assertIn("/public/quest/route?items=", guide)  # 퀘스트 단계 '공략'은 공개 퀘스트 공략으로
        self.assertIn('href="/public/goal"', c.get("/public/", base_url=BASE).get_data(as_text=True))

    def test_other_categories_not_public(self):
        self.assertEqual(self.client().get(f"/public/ship/{self.ship}", base_url=BASE).status_code, 404)

    def test_full_site_gate(self):
        paths = ["/", "/search?q=a", "/settings/account", "/settings/users", "/settings/produce", "/settings/search", "/compare", "/recipe", f"/recipe/{self.recipe}", "/assistant", "/saved"]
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
        r = c.post("/ship/new?raw=1", data={}, base_url=BASE,
                   headers={"Authorization": "Bearer test-admin-token"})
        self.assertEqual(r.status_code, 400)  # ADMIN_TOKEN 요청은 통과 → 이름이 비어 거절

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

    def test_ga4_only_on_public_pages(self):
        old = dho_webapp.GA_MEASUREMENT_ID
        dho_webapp.GA_MEASUREMENT_ID = "G-TEST123"
        try:
            for path in ["/public/", f"/public/recipe/{self.recipe}"]:
                html = self.client().get(path, base_url=BASE).get_data(as_text=True)
                self.assertIn("googletagmanager.com/gtag/js?id=G-TEST123", html, path)
                self.assertIn('gtag(\'config\', "G-TEST123")', html, path)
            # GA4 담기 이벤트(compare.js·produce_cart.js)가 쓰는 이름 data 속성(plan-ga4-events.md)
            name = q("SELECT COALESCE(name, title) FROM items_core WHERE category = 'recipe' AND item_id = %s",
                     (self.recipe,))[0][0]
            html = self.client().get(f"/public/recipe/{self.recipe}", base_url=BASE).get_data(as_text=True)
            self.assertIn(f'data-produce-toggle="{self.recipe}" data-name="{escape(name)}"', html)
            self.assertIn(f'data-name="{escape(name)}" data-category-label=', html)
            html = self.client(self.editor).get("/", base_url=BASE).get_data(as_text=True)
            self.assertNotIn("googletagmanager", html)
            dho_webapp.GA_MEASUREMENT_ID = None
            self.assertNotIn("googletagmanager", self.client().get("/public/", base_url=BASE).get_data(as_text=True))
        finally:
            dho_webapp.GA_MEASUREMENT_ID = old

    def test_recipe_list_search(self):
        name = q("SELECT COALESCE(name, title) FROM items_core WHERE category = 'recipe' AND item_id = %s",
                 (self.recipe,))[0][0]
        word = name.split()[0]
        expected = q("SELECT COUNT(*) FROM items_core WHERE category = 'recipe' AND COALESCE(name, title) ILIKE %s",
                     (f"%{word}%",))[0][0]
        c = self.client()
        html = c.get("/public/recipe?" + urlencode({"q": word}), base_url=BASE).get_data(as_text=True)
        self.assertIn(f"{expected}건", html)
        self.assertIn(f'href="/public/recipe/{self.recipe}"', html) if expected <= dho_webapp.PER_PAGE else None
        self.assertIn("&amp;q=" + quote(word), html)  # 정렬·페이지 링크에 검색어 유지(HTML에서 & → &amp;)
        html = c.get("/public/recipe?" + urlencode({"q": "없는레시피zz%_"}), base_url=BASE).get_data(as_text=True)
        self.assertIn("검색 결과가 없습니다", html)
        self.assertIn("0건", html)
        self.assertIn('role="search"', c.get("/public/recipe", base_url=BASE).get_data(as_text=True))

    def test_viewer_state_sync_on_public(self):
        c = self.client(self.viewer)
        r = c.put("/public/me/state/dho-compare", json={"value": ["ship:1"], "ts": 5}, base_url=BASE)
        self.assertEqual(r.status_code, 204)
        self.assertIn('data-url="/public/me/state/__KEY__"', c.get("/public/", base_url=BASE).get_data(as_text=True))


class PublicCompareMaterialTest(unittest.TestCase):
    """공개 비교는 상세 링크를 글자로만 보이지만, 선박 재질 변경은 기존 화면과 똑같이 된다."""

    def test_public_compare_material(self):
        ship, original = q('SELECT item_id, "기본 재질" FROM refined.ship WHERE "기본 재질" IS NOT NULL ORDER BY item_id LIMIT 1')[0]
        other = q('SELECT item_id FROM refined."shipBaseMaterial" WHERE item_id <> %s ORDER BY item_id LIMIT 1', (original,))[0][0]
        query = f"items=ship:{ship}&materials={ship}:{other}"
        with dho_webapp.app.test_request_context(f"/compare?{query}", base_url=BASE):
            full = dho_webapp.compare_data()
        with dho_webapp.app.test_request_context(f"/public/compare?{query}", base_url=BASE):
            public = dho_webapp.compare_data()
            self.assertTrue(dho_webapp.public_mode())  # 비교 값을 읽은 뒤에는 다시 공개 화면
        self.assertEqual(public["items"][0]["material"], {"original": original, "selected": other})
        self.assertEqual(public["items"], full["items"])
        html = dho_webapp.app.test_client().get(f"/public/compare?{query}", base_url=BASE).get_data(as_text=True)
        self.assertIn(f'data-compare-material="{ship}"', html)
        leaks = {h for h in LINK_RE.findall(html) if not h.startswith(("/public", "/static", "/login", "/logout"))}
        self.assertEqual(leaks, set())


class ShareTest(unittest.TestCase):
    """결과 공유 링크(plan-share-link.md)"""

    @classmethod
    def setUpClass(cls):
        cls.recipe = q(
            "SELECT item_id FROM items_core WHERE category = 'recipe' ORDER BY item_id LIMIT 1 OFFSET 50")[0][0]
        cls.ships = [r[0] for r in q("SELECT item_id FROM items_core WHERE category = 'ship' ORDER BY item_id LIMIT 3")]
        cls.tokens = []

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM shared_results WHERE token = ANY(%s)", (cls.tokens,))

    def share(self, path, query, client=None):
        r = (client or dho_webapp.app.test_client()).post(
            "/public/share", json={"path": path, "query": query}, base_url=BASE)
        if r.status_code == 200:
            self.tokens.append(r.json["url"].rsplit("/", 1)[1])
        return r

    def test_share_compare_and_view_read_only(self):
        query = f"items=ship:{self.ships[0]},ship:{self.ships[1]}"
        r = self.share("/public/compare", query)
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
        url = r.json["url"]
        self.assertTrue(url.startswith(f"{BASE}/public/s/"), url)
        view = dho_webapp.app.test_client().get(url.removeprefix(BASE), base_url=BASE)
        self.assertEqual(view.status_code, 200)
        html = view.get_data(as_text=True)
        self.assertIn("data-share-snapshot", html)
        self.assertIn("share_view.js", html)
        self.assertIn(f'href="/public/compare?{query}"', html.replace("&amp;", "&").replace("%3A", ":").replace("%2C", ","))
        self.assertNotIn("data-share-button", html)  # 공유 페이지 자체에는 공유 막대가 없다
        leaks = {h for h in LINK_RE.findall(html) if not h.startswith(("/public", "/static", "/login", "/logout"))}
        self.assertEqual(leaks, set())

    def test_same_result_reuses_token(self):
        query = f"items=ship:{self.ships[1]},ship:{self.ships[2]}"
        first = self.share("/public/compare", query).json["url"]
        self.assertEqual(self.share("/public/compare", query).json["url"], first)
        # 기존 webapp 경로로 공유해도 공개 화면 기준으로 그려 같은 결과가 된다
        self.assertEqual(self.share("/compare", query).json["url"], first)

    def test_share_produce_pages(self):
        for path, query in [("/public/produce", f"items={self.recipe}"),
                            (f"/recipe/{self.recipe}/produce", "count=2")]:
            r = self.share(path, query)
            self.assertEqual(r.status_code, 200, path)
            row = q("SELECT kind, path FROM shared_results WHERE token = %s", (self.tokens[-1],))[0]
            self.assertTrue(row[1].startswith("/public/"), row)
            html = dho_webapp.app.test_client().get(r.json["url"].removeprefix(BASE), base_url=BASE).get_data(as_text=True)
            self.assertIn("data-route", html)

    def test_share_quest_combo(self):
        """퀘스트 통합 공략 공유 — 공개 경로로 저장, 보고 옵션 유지, 공개 화면에 저장 막대(공유 버튼)."""
        page = dho_webapp.app.test_client().get("/public/quest/route?items=1806296,1824010", base_url=BASE)
        html = page.get_data(as_text=True)
        if "상급 모험가과정" not in html:
            self.skipTest("두 퀘스트가 없음")
        self.assertIn("data-share-button", html)
        r = self.share("/quest/route", "items=1806296,1824010&return=1")
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True)[:300])
        row = q("SELECT kind, path, query, title FROM shared_results WHERE token = %s", (self.tokens[-1],))[0]
        self.assertEqual(row[:3], ("quest_combo", "/public/quest/route", "items=1806296%2C1824010&return=1"))
        self.assertTrue(row[3].startswith("퀘스트 통합 공략: 상급 모험가과정"), row[3])
        view = dho_webapp.app.test_client().get(r.json["url"].removeprefix(BASE), base_url=BASE).get_data(as_text=True)
        self.assertIn("퀘스트 보고", view)
        self.assertNotIn("data-share-button", view)
        leaks = {h for h in LINK_RE.findall(view) if not h.startswith(("/public", "/static", "/login", "/logout"))}
        self.assertEqual(leaks, set())

    def test_bad_requests(self):
        for path in ["/settings", "//evil.com/compare", "/public/recipe", "https://evil.com"]:
            self.assertIn(self.share(path, "").status_code, (400, 404), path)
        self.assertEqual(dho_webapp.app.test_client().post("/public/share", data="x", base_url=BASE).status_code, 400)
        self.assertEqual(dho_webapp.app.test_client().get("/public/s/nope-token", base_url=BASE).status_code, 404)

    def test_rate_limit(self):
        old = dho_webapp.SHARE_LIMIT_PER_HOUR
        dho_webapp.SHARE_LIMIT_PER_HOUR = 0
        try:
            r = self.share("/public/compare", f"items=ship:{self.ships[0]},ship:{self.ships[2]}")
            self.assertEqual(r.status_code, 429)
        finally:
            dho_webapp.SHARE_LIMIT_PER_HOUR = old

    def test_share_saved_version(self):
        viewer = make_user("test-sub-public-share-a", "share-a@example.com")
        other = make_user("test-sub-public-share-b", "share-b@example.com")
        editor = make_user("test-sub-public-share-e", "share-e@example.com")
        dho_webapp.ALLOWED_EMAILS.add("share-e@example.com")
        try:
            def client(uid):
                c = dho_webapp.app.test_client()
                with c.session_transaction(base_url=BASE) as s:
                    s["user_id"] = uid
                return c

            c = client(viewer)
            r = c.post("/public/saved", data={"path": "/public/produce", "query": f"items={self.recipe}",
                                              "title": "내 생산 계획"}, base_url=BASE)
            sid = int(r.headers["Location"].rsplit("/", 1)[1])
            (vid, computed_at, saved_html), = q(
                "SELECT id, computed_at, snapshot_html FROM saved_versions WHERE saved_id = %s", (sid,))
            page = c.get(f"/public/saved/{sid}", base_url=BASE).get_data(as_text=True)
            self.assertIn(f'data-saved-version="{vid}"', page)
            self.assertIn("share.js", page)

            share = lambda cl: cl.post("/public/share", json={"saved_version_id": vid}, base_url=BASE)
            self.assertEqual(share(dho_webapp.app.test_client()).status_code, 401)
            self.assertEqual(share(client(other)).status_code, 404)  # 남의 저장 항목
            r = share(c)
            self.assertEqual(r.status_code, 200)
            self.tokens.append(r.json["url"].rsplit("/", 1)[1])
            (title, html, shared_at), = q("SELECT title, snapshot_html, computed_at FROM shared_results WHERE token = %s",
                                          (self.tokens[-1],))
            self.assertEqual((title, html, shared_at), ("내 생산 계획", saved_html, computed_at))  # 저장 결과 그대로
            view = dho_webapp.app.test_client().get(r.json["url"].removeprefix(BASE), base_url=BASE).get_data(as_text=True)
            self.assertIn("내 생산 계획", view)
            self.assertIn(dho_webapp.format_kst(computed_at), view)

            # 기존 webapp 화면에서 저장한 버전은 공개 화면 기준으로 다시 그려 링크가 /public 안에 머문다
            e = client(editor)
            r = e.post("/saved", data={"path": "/compare", "query": f"items=ship:{self.ships[0]}"}, base_url=BASE)
            esid = int(r.headers["Location"].rsplit("/", 1)[1])
            (evid,), = q("SELECT id FROM saved_versions WHERE saved_id = %s", (esid,))
            r = e.post("/public/share", json={"saved_version_id": evid}, base_url=BASE)
            self.assertEqual(r.status_code, 200)
            self.tokens.append(r.json["url"].rsplit("/", 1)[1])
            (path, html), = q("SELECT path, snapshot_html FROM shared_results WHERE token = %s", (self.tokens[-1],))
            self.assertEqual(path, "/public/compare")
            self.assertNotIn(f'href="/ship/{self.ships[0]}"', html)
            self.assertEqual(e.post("/public/share", json={"saved_version_id": "x"}, base_url=BASE).status_code, 400)
        finally:
            dho_webapp.ALLOWED_EMAILS.discard("share-e@example.com")
            with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
                conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-public-share-%'")

    def test_share_button_on_result_pages(self):
        c = dho_webapp.app.test_client()
        for path in ["/public/compare", f"/public/produce?items={self.recipe}", f"/public/recipe/{self.recipe}/produce"]:
            html = c.get(path, base_url=BASE).get_data(as_text=True)
            self.assertIn('data-share-url="/public/share"', html, path)


if __name__ == "__main__":
    unittest.main()
