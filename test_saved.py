# 저장 목록(계산 결과 저장·버전·항로 체크) 테스트 (DATABASE_URL의 Postgres 필요)
import os
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlencode

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

BASE = "https://dho.test"


def make_user(sub):
    with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
        return conn.execute(
            "INSERT INTO users (google_sub, email, name) VALUES (%s, %s, %s) "
            "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id",
            (sub, f"{sub}@example.com", sub),
        ).fetchone()[0]


def q(sql, args=()):
    with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
        return conn.execute(sql, args).fetchall()


class SavedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = make_user("test-sub-saved-a")
        cls.b = make_user("test-sub-saved-b")
        cls.recipes = [r[0] for r in q(
            "SELECT item_id FROM items_core WHERE category = 'recipe' ORDER BY item_id LIMIT 2")]
        cls.compare_key = "cannon:%d" % q("SELECT item_id FROM items_core WHERE category = 'cannon' ORDER BY item_id LIMIT 1")[0][0]
        with dho_webapp.app.test_request_context(base_url=BASE):
            cities = dho_webapp.get_place_coords(dho_webapp.get_db())
        cls.cities = sorted(n for n, c in cities.items() if c["category"] == "city" and c["xy"] and not c["via"])[:2]
        # 기존 webapp(/public 밖)은 허용 계정 전용(plan-public-page.md)
        cls.emails = {"test-sub-saved-a@example.com", "test-sub-saved-b@example.com"}
        dho_webapp.ALLOWED_EMAILS.update(cls.emails)

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-saved-%'")
        dho_webapp.ALLOWED_EMAILS.difference_update(cls.emails)

    def client(self, user_id=None):
        c = dho_webapp.app.test_client()
        if user_id:
            with c.session_transaction(base_url=BASE) as s:
                s["user_id"] = user_id
        return c

    def create(self, c, path, query, title=""):
        r = c.post("/saved", data={"path": path, "query": query, "title": title}, base_url=BASE)
        self.assertEqual(r.status_code, 302, r.get_data(as_text=True)[:300])
        return int(r.headers["Location"].rstrip("/").split("/")[-1])

    def versions(self, saved_id):
        return q("SELECT id, path, query FROM saved_versions WHERE saved_id = %s ORDER BY id", (saved_id,))

    def test_anonymous_redirected_to_login(self):
        # 기존 webapp은 허용 계정 전용이라 비로그인은 공개 페이지에서 저장 목록을 쓴다
        c = self.client()
        self.assertEqual(c.get("/saved", base_url=BASE).headers["Location"], "/public/")
        self.assertIn("/login", c.get("/public/saved", base_url=BASE).headers["Location"])
        r = c.post("/public/saved", data={"path": "/public/produce", "query": ""}, base_url=BASE)
        self.assertIn("/login", r.headers["Location"])
        html = c.get(f"/public/produce?items={self.recipes[0]}", base_url=BASE).get_data(as_text=True)
        self.assertIn("로그인</a>하면 이 계산 결과를 저장", html)

    def test_produce_cart_save_view_without_recompute(self):
        c = self.client(self.a)
        ids = ",".join(map(str, self.recipes))
        page = c.get(f"/produce?items={ids}", base_url=BASE).get_data(as_text=True)
        self.assertIn("새로 저장", page)
        sid = self.create(c, "/produce", f"items={ids}&saved=999")
        [(vid, path, query)] = self.versions(sid)
        args = parse_qs(query, keep_blank_values=True)
        self.assertEqual(path, "/produce")
        self.assertNotIn("saved", args)
        self.assertIn("start", args)  # 출발/도착지는 항상 명시
        self.assertIn("end", args)
        title = q("SELECT title FROM saved_results WHERE id = %s", (sid,))[0][0]
        self.assertTrue(title.startswith("생산 담기: "), title)
        # 목록에서 열 때는 계산하지 않는다 — 계산 함수가 실패해도 열려야 한다
        with mock.patch.object(dho_webapp, "plan_route", side_effect=AssertionError("계산하면 안 됨")):
            r = c.get(f"/saved/{sid}", base_url=BASE)
        self.assertEqual(r.status_code, 200)
        html = r.get_data(as_text=True)
        self.assertIn("data-saved-snapshot", html)
        self.assertIn("produce-cart-page", html)
        self.assertNotIn("data-save-bar", html)  # 스냅샷 안에 저장 막대가 같이 떠지지 않음
        self.assertIn(f"saved={sid}", html)  # "입력 바꿔서 계산" 링크
        list_html = c.get("/saved", base_url=BASE).get_data(as_text=True)
        self.assertIn(title, list_html)

    def test_recompute_and_new_version_and_select(self):
        c = self.client(self.a)
        rid = self.recipes[0]
        sid = self.create(c, f"/recipe/{rid}/produce", "count=2", title="내 레시피")
        first = self.versions(sid)[0][0]
        c.post(f"/saved/{sid}/recompute", data={"version_id": first}, base_url=BASE)
        self.assertEqual(len(self.versions(sid)), 2)
        self.assertEqual(self.versions(sid)[1][2], self.versions(sid)[0][2])  # 같은 입력
        # 원래 페이지에서 입력을 바꿔 새 버전으로
        r = c.post(f"/saved/{sid}/versions", data={"path": f"/recipe/{rid}/produce", "query": "count=5"}, base_url=BASE)
        self.assertEqual(r.status_code, 302)
        vs = self.versions(sid)
        self.assertEqual(len(vs), 3)
        self.assertEqual(parse_qs(vs[2][2])["count"], ["5"])
        # 종류가 다른 페이지는 새 버전으로 못 넣는다
        r = c.post(f"/saved/{sid}/versions", data={"path": "/compare", "query": f"items={self.compare_key}"}, base_url=BASE)
        self.assertEqual(r.status_code, 400)
        # 이전 버전 선택해서 보기
        html = c.get(f"/saved/{sid}?v={first}", base_url=BASE).get_data(as_text=True)
        self.assertIn(f'value="{first}" selected', html)
        # 수정 중 막대
        page = c.get(f"/recipe/{rid}/produce?count=5&saved={sid}", base_url=BASE).get_data(as_text=True)
        self.assertIn("이 항목에 새 버전으로 저장", page)

    def test_snapshot_does_not_change_user_produce_ends(self):
        c = self.client(self.b)
        start, other = self.cities
        c.get(f"/produce?items={self.recipes[0]}&start={start}", base_url=BASE)  # 계정에 출발지 저장
        self.create(c, "/produce", urlencode({"items": self.recipes[0], "start": other}))
        self.assertEqual(
            q("SELECT value FROM user_settings WHERE user_id = %s AND key = 'produce_start'", (self.b,))[0][0], start)

    def test_compare_save_and_ownership(self):
        sid = self.create(self.client(self.a), "/compare", f"items={self.compare_key}")
        self.assertTrue(q("SELECT title FROM saved_results WHERE id = %s", (sid,))[0][0].startswith("비교: "))
        other = self.client(self.b)
        self.assertEqual(other.get(f"/saved/{sid}", base_url=BASE).status_code, 404)
        self.assertEqual(other.post(f"/saved/{sid}/delete", base_url=BASE).status_code, 404)
        self.assertEqual(other.put(f"/saved/{sid}/route-done", json=[], base_url=BASE).status_code, 404)
        self.assertNotIn(f"/saved/{sid}", other.get("/saved", base_url=BASE).get_data(as_text=True))

    def test_quest_combo_save(self):
        """퀘스트 통합 공략 저장 — 기본 이름은 퀘스트 이름, 저장 화면 스냅샷에 보고 단계, 보고 옵션 폼은 원래 페이지로."""
        c = self.client(self.a)
        if "상급 모험가과정" not in c.get("/quest/route?items=1806296,1824010", base_url=BASE).get_data(as_text=True):
            self.skipTest("두 퀘스트가 없음")
        sid = self.create(c, "/quest/route", "items=1806296,1824010&return=1")
        kind, title = q("SELECT kind, title FROM saved_results WHERE id = %s", (sid,))[0]
        self.assertEqual(kind, "quest_combo")
        self.assertTrue(title.startswith("퀘스트 통합 공략: 상급 모험가과정"), title)
        html = c.get(f"/saved/{sid}", base_url=BASE).get_data(as_text=True)
        self.assertIn("data-saved-snapshot", html)
        self.assertIn("퀘스트 보고", html)
        self.assertIn("data-quest-report-form", html)
        self.assertIn('data-live-path="/quest/route"', html)

    def test_goal_guide_save(self):
        """목표 공략 저장 — 목표 공략 탭에 보이고, 한눈에 보기는 저장하지 않는다(사용자 결정 2026-12-15)."""
        c = self.client(self.a)
        patissier = 2505
        guide = c.get(f"/public/job/{patissier}/guide", base_url=BASE)
        if guide.status_code != 200:
            self.skipTest("파티쉐 정제 데이터 없음")
        self.assertIn("새로 저장", guide.get_data(as_text=True))
        self.assertNotIn("data-save-bar", c.get(f"/public/job/{patissier}/guide/route", base_url=BASE).get_data(as_text=True))
        gid = self.create(c, f"/public/job/{patissier}/guide", "")
        self.assertEqual(q("SELECT kind FROM saved_results WHERE id = %s", (gid,))[0][0], "goal_guide_page")
        self.assertIn("goal-steps", c.get(f"/public/saved/{gid}", base_url=BASE).get_data(as_text=True))
        self.assertIn(f"/public/saved/{gid}", c.get("/public/saved?kind=goal_guide_page", base_url=BASE).get_data(as_text=True))
        self.assertNotIn(f"/public/saved/{gid}", c.get("/public/saved?kind=compare_page", base_url=BASE).get_data(as_text=True))
        r = c.post("/public/saved", data={"path": f"/public/job/{patissier}/guide/route", "query": ""}, base_url=BASE)
        self.assertEqual(r.status_code, 400)

    def test_ship_builds_in_saved_list(self):
        """저장 목록에 내 선박 빌드 — 전체·선박 빌드 탭에 보이고 빌드 화면으로 간다. 남의 빌드는 안 보인다."""
        ship = q("SELECT item_id FROM items_core WHERE category = 'ship' ORDER BY item_id LIMIT 1")[0][0]
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            mine = conn.execute("INSERT INTO ship_builds (user_id, name, ship_id, data) VALUES (%s, '내 테스트 빌드', %s, '{}') "
                                "RETURNING id", (self.a, ship)).fetchone()[0]
            other = conn.execute("INSERT INTO ship_builds (user_id, name, ship_id, data, is_public) "
                                 "VALUES (%s, '남의 테스트 빌드', %s, '{}', true) RETURNING id", (self.b, ship)).fetchone()[0]
        c = self.client(self.a)
        sid = self.create(c, "/compare", f"items={self.compare_key}")
        for url in ("/public/saved", "/public/saved?kind=ship_build"):
            html = c.get(url, base_url=BASE).get_data(as_text=True)
            self.assertIn(f"/public/ship-build/{mine}", html)
            self.assertIn("내 테스트 빌드", html)
            self.assertNotIn(f"/public/ship-build/{other}", html)
        self.assertIn(f"/public/saved/{sid}", c.get("/public/saved", base_url=BASE).get_data(as_text=True))
        self.assertNotIn(f"/public/saved/{sid}", c.get("/public/saved?kind=ship_build", base_url=BASE).get_data(as_text=True))
        self.assertNotIn(f"/public/ship-build/{mine}", c.get("/public/saved?kind=compare_page", base_url=BASE).get_data(as_text=True))

    def test_rename_delete_route_done(self):
        c = self.client(self.a)
        sid = self.create(c, "/compare", f"items={self.compare_key}")
        c.post(f"/saved/{sid}/rename", data={"title": "새 이름"}, base_url=BASE)
        self.assertEqual(q("SELECT title FROM saved_results WHERE id = %s", (sid,))[0][0], "새 이름")
        done = [{"route": "1|리스본||", "done": ["1|리스본||"]}]
        self.assertEqual(c.put(f"/saved/{sid}/route-done", json=done, base_url=BASE).status_code, 204)
        self.assertEqual(q("SELECT route_done FROM saved_results WHERE id = %s", (sid,))[0][0], done)
        self.assertEqual(c.put(f"/saved/{sid}/route-done", json={"x": 1}, base_url=BASE).status_code, 400)
        self.assertIn("data-route-done=", c.get(f"/saved/{sid}", base_url=BASE).get_data(as_text=True))
        c.post(f"/saved/{sid}/delete", base_url=BASE)
        self.assertEqual(q("SELECT count(*) FROM saved_versions WHERE saved_id = %s", (sid,))[0][0], 0)

    def test_bad_path_rejected(self):
        c = self.client(self.a)
        for path in ["/settings", "//evil.com/produce", "https://evil.com/produce", "/nope/1/produce"]:
            r = c.post("/saved", data={"path": path, "query": ""}, base_url=BASE)
            self.assertIn(r.status_code, (400, 404), path)


if __name__ == "__main__":
    unittest.main()
