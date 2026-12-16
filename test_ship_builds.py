# 선박 빌드 저장·수정·공개·복사·삭제 테스트 (DATABASE_URL의 Postgres 필요)
import json
import os
import re
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg
import psycopg.rows

import dho_webapp

BASE = "https://dho.test"
LINK_RE = re.compile(r'(?:href|action|data-[a-z-]*url)="(/[^"]*)"')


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


class ShipBuildTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = make_user("test-sub-shipbuild-a")  # 허용 계정
        cls.b = make_user("test-sub-shipbuild-b")  # 공개 사이트만 쓰는 로그인 사용자
        dho_webapp.ALLOWED_EMAILS.add("test-sub-shipbuild-a@example.com")
        cls.ship, cls.ship_name = q("SELECT s.item_id, ic.name FROM refined.ship s JOIN items_core ic "
                                    "ON ic.category = 'ship' AND ic.item_id = s.item_id ORDER BY s.item_id LIMIT 1")[0]

    @classmethod
    def tearDownClass(cls):
        dho_webapp.ALLOWED_EMAILS.discard("test-sub-shipbuild-a@example.com")
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-shipbuild-%'")  # ship_builds는 CASCADE

    def client(self, user_id=None):
        c = dho_webapp.app.test_client()
        if user_id:
            with c.session_transaction(base_url=BASE) as s:
                s["user_id"] = user_id
        return c

    def save(self, user_id, prefix="", **body):
        body.setdefault("data", {"ship_id": self.ship, "rank": 20, "enh": [["", "", "", ""]]})
        return self.client(user_id).post(f"{prefix}/ship-build/save", json=body, base_url=BASE)

    def test_save_requires_login_and_valid_ship(self):
        self.assertEqual(self.save(None, "/public").status_code, 401)
        self.assertEqual(self.save(self.b, "/public", data={"ship_id": -1}).status_code, 400)
        self.assertEqual(self.save(self.b, "/public", data="x").status_code, 400)

    def test_create_update_and_name_default(self):
        r = self.save(self.a)
        self.assertEqual(r.status_code, 200)
        bid = r.get_json()["id"]
        self.assertEqual(r.get_json()["url"], f"/ship-build/{bid}")
        self.assertEqual(q("SELECT name, is_public FROM ship_builds WHERE id = %s", (bid,))[0], (self.ship_name, False))
        # 본인은 덮어쓰기, 남은 404
        self.assertEqual(self.save(self.a, id=bid, name="내 빌드", is_public=True).status_code, 200)
        self.assertEqual(self.save(self.b, "/public", id=bid, name="남의 것").status_code, 404)
        self.assertEqual(q("SELECT name, is_public FROM ship_builds WHERE id = %s", (bid,))[0], ("내 빌드", True))

    def test_visibility_readonly_and_copy(self):
        private = self.save(self.a, name="비공개").get_json()["id"]
        # 실측(enh_actual)과 이미 한 강화(enh_start)는 원본 배의 결과라 복사본에 넘기지 않는다
        data = {"ship_id": self.ship, "rank": 20, "enh": [["", "", "", ""]], "enh_actual": [None],
                "enh_start": {"count": 3, "seen": {"내구도": 50}, "gain": {"내구도": 50}, "mat": None}}
        public = self.save(self.a, name="공개", is_public=True, data=data).get_json()["id"]
        # 비공개는 본인만, 공개는 비로그인도
        self.assertEqual(self.client(self.b).get(f"/public/ship-build/{private}", base_url=BASE).status_code, 404)
        self.assertEqual(self.client(self.a).get(f"/ship-build/{private}", base_url=BASE).status_code, 200)
        html = self.client().get(f"/public/ship-build/{public}", base_url=BASE).get_data(as_text=True)
        self.assertIn("fieldset id=\"ship-build-form\" disabled", html)
        self.assertNotIn('id="ship-save"', html)
        self.assertIn("로그인</a>하면 내 빌드로 복사", html)
        self.assertNotIn("/ship/", html)  # 공개 사이트에는 선박 상세 링크 없음
        # 로그인한 남은 복사 → 내 비공개 빌드로
        html = self.client(self.b).get(f"/public/ship-build/{public}", base_url=BASE).get_data(as_text=True)
        self.assertIn(f'action="/public/ship-build/{public}/copy"', html)
        r = self.client(self.b).post(f"/public/ship-build/{public}/copy", base_url=BASE)
        self.assertEqual(r.status_code, 302)
        copy_id = int(r.headers["Location"].rsplit("/", 1)[1])
        row = q("SELECT user_id, name, is_public, data FROM ship_builds WHERE id = %s", (copy_id,))[0]
        self.assertEqual(row[:3], (self.b, "공개 (복사)", False))
        self.assertEqual(row[3]["ship_id"], self.ship)
        self.assertNotIn("enh_start", row[3])
        self.assertNotIn("enh_actual", row[3])
        html = self.client(self.b).get(f"/public/ship-build/{copy_id}", base_url=BASE).get_data(as_text=True)
        self.assertIn('id="ship-save"', html)
        self.assertNotIn("disabled>", html.split('id="ship-build-form"')[1][:20])
        # 비공개는 복사 불가
        self.assertEqual(self.client(self.b).post(f"/public/ship-build/{private}/copy", base_url=BASE).status_code, 404)

    def test_delete_owner_only(self):
        bid = self.save(self.a, is_public=True).get_json()["id"]
        self.assertEqual(self.client(self.b).post(f"/public/ship-build/{bid}/delete", base_url=BASE).status_code, 404)
        r = self.client(self.a).post(f"/ship-build/{bid}/delete", base_url=BASE)
        self.assertEqual((r.status_code, r.headers["Location"]), (302, "/ship-build?tab=mine"))
        self.assertEqual(q("SELECT COUNT(*) FROM ship_builds WHERE id = %s", (bid,))[0][0], 0)

    def test_list_tabs_and_paging(self):
        mine = [self.save(self.b, "/public", name=f"목록{i}", is_public=(i == 0)).get_json()["id"] for i in range(3)]
        html = self.client(self.b).get("/public/ship-build", base_url=BASE).get_data(as_text=True)  # 기본 = 내 빌드
        for bid in mine:
            self.assertIn(f'href="/public/ship-build/{bid}"', html)
        self.assertEqual(html.count('href="/public/ship-build/new"'), 2)  # 상·하단 새 빌드
        leaks = {h for h in LINK_RE.findall(html) if not h.startswith(("/public", "/static", "/login", "/logout"))}
        self.assertEqual(leaks, set())
        # 비로그인: 공개 탭 기본, 공개 빌드만, 내 빌드 탭은 로그인 안내
        anon = self.client().get("/public/ship-build", base_url=BASE).get_data(as_text=True)
        self.assertIn(f'href="/public/ship-build/{mine[0]}"', anon)
        self.assertNotIn(f'href="/public/ship-build/{mine[1]}"', anon)
        self.assertIn("로그인</a>하면 내 빌드를", self.client().get("/public/ship-build?tab=mine", base_url=BASE).get_data(as_text=True))
        # 페이징
        old = dho_webapp.SHIP_BUILDS_PER_PAGE
        dho_webapp.SHIP_BUILDS_PER_PAGE = 2
        try:
            p2 = self.client(self.b).get("/public/ship-build?tab=mine&page=2", base_url=BASE).get_data(as_text=True)
        finally:
            dho_webapp.SHIP_BUILDS_PER_PAGE = old
        self.assertIn("2 / 2", p2)
        self.assertIn(f'href="/public/ship-build/{mine[0]}"', p2)  # 가장 오래된 것이 2쪽

    def test_material_order_setting(self):
        # 사이트 전체 강화 재료 순서 — 저장하면 선박 빌드 화면의 칸별 순서 맨 앞에 온다
        sails = [r[0] for r in q('SELECT item_id FROM refined."shipMaterial" WHERE "재료 종류" = \'돛\' ORDER BY name')]
        if len(sails) < 2:
            self.skipTest("돛 재료가 2개 미만")
        before = q("SELECT value FROM app_settings WHERE key = 'ship_material_order'")
        try:
            self.assertEqual(self.client(self.b).post("/settings/ship-build", data={"order": "{}"}, base_url=BASE).status_code, 403)
            self.assertEqual(self.client(self.a).post("/settings/ship-build", data={"order": "x"}, base_url=BASE).status_code, 400)
            r = self.client(self.a).post("/settings/ship-build", data={"order": json.dumps({"돛": [sails[-1]]})}, base_url=BASE)
            self.assertEqual((r.status_code, r.headers["Location"]), (302, "/settings/ship-build?saved=1"))
            html = self.client(self.a).get("/settings/ship-build?saved=1", base_url=BASE).get_data(as_text=True)
            self.assertIn("저장했습니다.", html)
            html = self.client().get("/public/ship-build/new", base_url=BASE).get_data(as_text=True)
            order = json.loads(re.search(r'id="ship-material-order"[^>]*>(.*?)</script>', html).group(1))
            self.assertEqual(order["돛"][0], sails[-1])
            self.assertEqual(sorted(order["돛"]), sorted(sails))
        finally:
            with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
                conn.execute("DELETE FROM app_settings WHERE key = 'ship_material_order'")
                if before:
                    conn.execute("INSERT INTO app_settings (key, value) VALUES ('ship_material_order', %s)", (before[0][0],))

    def test_full_site_still_gated(self):
        r = self.client(self.b).get("/ship-build", base_url=BASE)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.client(self.a).get("/ship-build/new", base_url=BASE).status_code, 200)

    def test_material_cash_means_not_made_or_bought(self):
        # 일반 재료는 게임 안에서 만들거나 살 수 있는 재료(레시피 생산·판매NPC·변성연금), 그 밖은 캐시
        with psycopg.connect(dho_webapp.DATABASE_URL, row_factory=psycopg.rows.dict_row) as conn:
            mats = dho_webapp.ship_build_materials(conn)
            kinds = {}
            for r in conn.execute("SELECT item_id, \"종류\" FROM refined.item_acquisitions WHERE category = 'shipMaterial'"):
                kinds.setdefault(r["item_id"], set()).add(r["종류"])
        self.assertTrue(mats)
        for m in mats:
            k = kinds.get(m["item_id"], set())
            self.assertEqual(m["cash"], not (k & {"레시피 생산", "판매NPC", "변성연금"}), (m["name"], k))
        by_kinds = {frozenset(kinds.get(m["item_id"], ())): m["cash"] for m in mats}
        if frozenset({"메모리얼 앨범 보상"}) in by_kinds:  # 델핀 스톰 세일처럼 보상으로만 얻는 재료
            self.assertTrue(by_kinds[frozenset({"메모리얼 앨범 보상"})])
        if frozenset({"판매NPC"}) in by_kinds:  # 범용 대형 포문처럼 상점에서만 사는 재료
            self.assertFalse(by_kinds[frozenset({"판매NPC"})])

    def test_material_dislikes(self):
        # 비선호 재료: 즐겨찾기와 같이 계정에 저장, 한 재료는 둘 중 하나만, dislikes를 안 보내면 그대로 둔다
        c, url = self.client(self.a), "/ship-build/favorites"
        try:
            r = c.post(url, json={"ids": [1, 2], "dislikes": [2, 3]}, base_url=BASE).get_json()
            self.assertEqual(r, {"ids": [1, 2], "dislikes": [3]})
            r = c.post(url, json={"ids": [1]}, base_url=BASE).get_json()  # 설정 화면처럼 즐겨찾기만 보냄
            self.assertEqual(r, {"ids": [1], "dislikes": [3]})
            page = c.get("/ship-build/new", base_url=BASE).get_data(as_text=True)
            self.assertIn('<script id="ship-material-dislikes" type="application/json">[3]</script>', page)
            # 설정 화면은 실제 재료만 칸별로 보인다
            with psycopg.connect(dho_webapp.DATABASE_URL, row_factory=psycopg.rows.dict_row) as conn:
                m = dho_webapp.ship_build_materials(conn)[0]  # 선박 빌드가 쓰는 재료(선체는 빠짐)
            mat, name = m["item_id"], m["name"]
            c.post(url, json={"ids": [], "dislikes": [mat]}, base_url=BASE)
            page = c.get("/settings/ship-favorites", base_url=BASE).get_data(as_text=True)
            self.assertIn(f'aria-label="{name} 비선호에서 빼기"', page)
            self.assertNotIn("즐겨찾기에서 빼기", page)
        finally:
            c.post(url, json={"ids": [], "dislikes": []}, base_url=BASE)
        # 비로그인은 쿠키
        anon = self.client()
        r = anon.post(f"/public{url}", json={"ids": [], "dislikes": [7]}, base_url=BASE)
        self.assertEqual(r.get_json(), {"ids": [], "dislikes": [7]})
        self.assertIn("ship_material_dislikes=", " ".join(r.headers.getlist("Set-Cookie")))


if __name__ == "__main__":
    unittest.main()
