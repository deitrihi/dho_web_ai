# 교역품 100% 매각 단가 API(/api/sell-prices) 저장·조회·인증 테스트 (DATABASE_URL의 Postgres 필요)
import os
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg
from psycopg.rows import dict_row

import dho_webapp

BASE = "https://dho.test"
AUTH = {"Authorization": f"Bearer {dho_webapp.ADMIN_TOKEN}"}


def one(sql, params=()):
    with psycopg.connect(dho_webapp.DATABASE_URL, row_factory=dict_row) as conn:
        return conn.execute(sql, params).fetchone()


class SellPricesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.city = one("SELECT c.item_id, c.\"문화권\" AS culture_id FROM refined.city c "
                       "JOIN items_core i ON i.category = 'city' AND i.item_id = c.item_id WHERE i.name = '사그레스'")
        cls.tile = one("SELECT item_id FROM items_core WHERE category = 'tradeGoods' AND name = '쿠엔카 타일'")["item_id"]
        cls.wheat = one("SELECT item_id FROM items_core WHERE category = 'tradeGoods' AND name = '밀'")["item_id"]
        cls.client = dho_webapp.app.test_client()

    def tearDown(self):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM trade_sell_prices WHERE city_id = %s AND goods_id IN (%s, %s)",
                         (self.city["item_id"], self.tile, self.wheat))

    def post(self, body, headers=AUTH):
        return self.client.post("/api/sell-prices", json=body, headers=headers, base_url=BASE)

    def test_token_required(self):
        self.assertEqual(self.client.get("/api/sell-prices/meta", base_url=BASE).status_code, 403)  # 앱이 알아보게 리다이렉트 대신 403
        self.assertEqual(self.client.get("/api/sell-prices", headers={"Authorization": "Bearer wrong"},
                                         base_url=BASE).status_code, 403)
        self.assertEqual(self.post({"city_id": 1, "entries": []}, headers={}).status_code, 403)

    def test_meta_lists_cities_with_culture_and_goods(self):
        r = self.client.get("/api/sell-prices/meta", headers=AUTH, base_url=BASE).get_json()
        sagres = next(c for c in r["cities"] if c["item_id"] == self.city["item_id"])
        self.assertEqual(sagres["culture_id"], self.city["culture_id"])
        self.assertTrue(sagres["culture"])
        self.assertIn({"item_id": self.wheat, "name": "밀"}, r["goods"])

    def test_save_computes_base_price_and_culture_then_upserts(self):
        r = self.post({"city_id": self.city["item_id"], "by": "test",
                       "entries": [{"goods_id": self.tile, "price": 722, "percent": 74},
                                   {"goods_id": self.wheat, "price": 21, "percent": 107}]})
        self.assertEqual(r.status_code, 200, r.get_data(as_text=True))
        saved = {s["goods"]: s for s in r.get_json()["saved"]}
        self.assertEqual(saved["쿠엔카 타일"]["base_price"], 976)
        self.assertEqual(saved["밀"]["base_price"], 20)
        self.assertEqual(saved["밀"]["culture_id"], self.city["culture_id"])
        self.assertEqual(saved["밀"]["city"], "사그레스")

        self.post({"city_id": self.city["item_id"], "entries": [{"goods_id": self.wheat, "price": 18, "percent": 90}]})
        row = one("SELECT base_price, observed_percent FROM trade_sell_prices WHERE city_id = %s AND goods_id = %s",
                  (self.city["item_id"], self.wheat))
        self.assertEqual((row["base_price"], row["observed_percent"]), (20, 90))

        by_culture = self.client.get(f"/api/sell-prices?culture_id={self.city['culture_id']}", headers=AUTH,
                                     base_url=BASE).get_json()["prices"]
        self.assertIn(self.wheat, [p["goods_id"] for p in by_culture])

    def test_page_lists_and_filters(self):
        cid = self.city["item_id"]
        self.post({"city_id": cid, "entries": [{"goods_id": self.tile, "price": 722, "percent": 74},
                                               {"goods_id": self.wheat, "price": 21, "percent": 107}]})

        def page(query=""):
            r = self.client.get(f"/sell-prices{query}", headers=AUTH, base_url=BASE)
            self.assertEqual(r.status_code, 200)
            return r.get_data(as_text=True)

        html = page(f"?city={cid}")
        self.assertIn("쿠엔카 타일", html)
        self.assertIn("976 D", html)
        self.assertIn("722 D (74%)", html)
        self.assertIn("사그레스", html)
        html = page(f"?culture={self.city['culture_id']}&goods=쿠엔카타일")  # 공백 무시
        self.assertIn("쿠엔카 타일", html)
        self.assertNotIn(f"tradeGoods/{self.wheat}\"", html)
        self.assertIn("조건에 맞는 단가가 없습니다", page("?goods=없는교역품이름"))
        self.assertIn("교역품 매각 단가</a>", page())  # 사이드바 링크
        self.assertEqual(self.client.get("/sell-prices", base_url=BASE).status_code, 302)  # 비허용 → 공개 페이지

    def test_rejects_bad_input(self):
        cid = self.city["item_id"]
        self.assertEqual(self.post({"city_id": cid, "entries": [{"goods_id": self.tile, "price": 722, "percent": 0}]}).status_code, 400)
        self.assertEqual(self.post({"city_id": cid, "entries": [{"goods_id": cid, "price": 722, "percent": 74}]}).status_code, 400)
        self.assertEqual(self.post({"city_id": -5, "entries": [{"goods_id": self.tile, "price": 722, "percent": 74}]}).status_code, 400)
        self.assertEqual(self.post({"city_id": cid, "entries": []}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
