# 변성연금 생산 페이지·재료 펼치기·생산 담기 테스트 (dev/fake_data.py의 가상 변성연금이 든 Postgres 필요)
import os
import unittest

os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")
os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")

import psycopg

import dho_webapp

AUTH = {"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"}


class TransmutationProduceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL) as db:
            row = db.execute("SELECT name FROM items_core WHERE category = 'transmutation' AND item_id = 1").fetchone()
        if not row or row[0] != "가상 이상한 황금 특수제련":
            raise unittest.SkipTest("가상 변성연금 데이터가 아님")
        cls.client = dho_webapp.app.test_client()

    def data(self, path, item_id="t1"):
        """그 주소의 입력으로 계산한 결과."""
        with dho_webapp.app.test_request_context(path):
            if item_id is None:
                return dho_webapp.produce_cart_data({"start": None, "end": None})
            return dho_webapp.recipe_produce_data(item_id, {"start": None, "end": None})

    def get(self, path, status=200):
        r = self.client.get(path, headers=AUTH)
        self.assertEqual(r.status_code, status, path)
        return r.get_data(as_text=True)

    def test_parse_produce_id(self):
        for text, want in {"12": 12, "t12": "t12", " t12 ": "t12", "0": None, "": None, "t": None, "12b": None,
                           "tt1": None, "-1": None, "１２": None, "9999999999": None}.items():
            self.assertEqual(dho_webapp.parse_produce_id(text), want, text)

    def test_base_is_one_material_and_sophia(self):
        d = self.data("/?count=5")
        self.assertEqual([(n["key"], n["total"]) for n in d["tree"]], [("consumable_3", 5), ("shipMaterial_1", 50)])
        self.assertEqual(d["sophia"], 500)
        self.assertTrue(d["recipe"]["can_fail"])
        self.assertEqual(d["recipe"]["yields"], {("consumable", 2): 3})  # 실패 결과는 생산량에서 뺀다

    def test_material_expands_only_when_chosen(self):
        d = self.data("/?count=1", "t2")
        node = d["tree"][0]
        self.assertEqual([(r["value"], r["kind"]) for r in node["recipes"]], [("t1", "변성연금")])
        self.assertEqual((node["choice"], node["children"], d["sophia"]), ("buy", None, 0))
        d = self.data("/?count=2&src_consumable_2=t1", "t2")
        node = d["tree"][0]
        self.assertEqual((node["need"], node["crafts"]), (8, 3))  # 8개 필요, 1회 3개
        self.assertEqual({p["key"]: p["total"] for p in d["purchases"]}, {"consumable_3": 3, "shipMaterial_1": 30})
        self.assertEqual(d["sophia"], 300)

    def test_failure_product_is_not_a_source(self):
        with dho_webapp.app.test_request_context("/"):
            self.assertEqual(dho_webapp.transmutation_sources(dho_webapp.get_db(), "consumable", 1), [])

    def test_cart_mixes_recipe_and_transmutation(self):
        d = self.data("/?items=1,t1,t1,t999,x&count_1=2&count_t1=3", None)
        self.assertEqual(d["cart"], ["1:2", "t1:3"])
        self.assertEqual({p["key"]: p["total"] for p in d["purchases"]}, {"shipMaterial_1": 32, "consumable_3": 3})
        self.assertEqual(d["sophia"], 300)

    def test_pages(self):
        self.assertIn('href="/transmutation/1"', self.get("/transmutation/1/produce"))
        self.assertIn("기본소재(장비품)", self.get("/transmutation/2/produce"))
        self.get("/transmutation/999/produce", 404)
        html = self.get("/produce?items=1,t1&count_t1=3")
        self.assertIn('href="/transmutation/1/produce?count=3"', html)
        self.assertIn('name="count_t1"', html)
        self.assertIn('data-produce-toggle="t1"', self.get("/transmutation/1"))
        self.assertIn('href="/transmutation/1/produce">생산</a>', self.get("/transmutation"))
        self.assertIn('href="/transmutation/1/produce">생산</a>', self.get("/consumable/2"))
        self.assertIn('href="/recipe/1/produce">생산</a>', self.get("/recipe"))

    def test_public_pages_do_not_link_private_detail(self):
        for path in ("/public/transmutation/1/produce", "/public/produce?items=1,t1"):
            html = self.get(path)
            self.assertNotRegex(html, r'href="/transmutation')
        self.assertIn('href="/public/transmutation/1/produce?count=1"', html)

    def test_search_categories(self):
        keys = lambda c: {r["key"].split(":")[0] for r in self.client.get(
            f"/compare/search?q=가상&category={c}", headers=AUTH).get_json()["results"]}
        self.assertEqual(keys("recipe,transmutation"), {"recipe", "transmutation"})
        self.assertEqual(keys("recipe"), {"recipe"})

    def test_saved_title_and_kind(self):
        with dho_webapp.app.test_request_context("/produce?items=t1,1"):
            self.assertEqual(dho_webapp._default_saved_title("produce_cart", ""),
                             "생산 담기: 가상 이상한 황금 특수제련, 가상 조리법 1")
        self.assertEqual(dho_webapp.save_kind("public.transmutation_produce"), "transmutation_produce")

    def test_save_recompute_and_share(self):
        base = "https://dho.test"
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as db:
            uid = db.execute("INSERT INTO users (google_sub, email, name) VALUES ('test-sub-trans', 't@example.com', 't') "
                             "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id").fetchone()[0]
        token = None
        try:
            c = dho_webapp.app.test_client()
            with c.session_transaction(base_url=base) as s:
                s["user_id"] = uid
            for path, query, kind in (("/public/transmutation/1/produce", "count=5", "변성연금 생산"),
                                      ("/public/produce", "items=1,t1&count_t1=3", "생산 담기")):
                r = c.post("/public/saved", data={"path": path, "query": query, "title": ""}, base_url=base)
                self.assertEqual(r.status_code, 302)
                url = r.headers["Location"]
                html = c.get(url, base_url=base).get_data(as_text=True)
                self.assertIn("가상 이상한 황금", html)
                self.assertIn(kind, html)
                with psycopg.connect(dho_webapp.DATABASE_URL) as db:
                    version = db.execute("SELECT max(id) FROM saved_versions WHERE saved_id = %s",
                                         (int(url.split("/")[-1]),)).fetchone()[0]
                r = c.post(url + "/recompute", data={"version_id": version}, base_url=base)
                self.assertEqual(r.status_code, 302)
            r = c.post("/public/share", json={"path": "/transmutation/1/produce", "query": "count=5"}, base_url=base)
            self.assertEqual(r.status_code, 200)
            token = r.json["url"].rstrip("/").split("/")[-1]
            shared = dho_webapp.app.test_client().get(f"/public/s/{token}", base_url=base)
            self.assertEqual(shared.status_code, 200)
            self.assertIn("변성연금 생산", shared.get_data(as_text=True))
        finally:
            with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as db:
                db.execute("DELETE FROM shared_results WHERE token = %s", (token,))
                db.execute("DELETE FROM users WHERE id = %s", (uid,))


if __name__ == "__main__":
    unittest.main()
