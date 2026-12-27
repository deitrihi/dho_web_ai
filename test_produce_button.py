# 생산품 상세의 레시피 생산 표와 레시피 목록에 생산 버튼이 붙는지 테스트 (DATABASE_URL의 Postgres 필요)
import os
import unittest

os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

AUTH = {"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"}


class ProduceButtonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL) as db:
            row = db.execute(
                """SELECT a.category, a.item_id, a."출처" FROM refined.item_acquisitions a
                   JOIN items_core USING (category, item_id)
                   WHERE a."종류" = '레시피 생산' AND a.category <> 'shipMaterial'
                   AND jsonb_array_length(a."출처") > 0 LIMIT 1""").fetchone()
        if not row:
            raise unittest.SkipTest("레시피로 만드는 아이템이 없음")
        cls.category, cls.item_id, sources = row
        cls.recipe = next(s["item_id"] for s in sources if s["category"] == "recipe")
        cls.client = dho_webapp.app.test_client()

    def get(self, path):
        r = self.client.get(path, headers=AUTH)
        self.assertEqual(r.status_code, 200, path)
        return r.get_data(as_text=True)

    def test_product_detail(self):
        html = self.get(f"/{self.category}/{self.item_id}")
        self.assertIn("<th>생산</th>", html)
        self.assertIn(f'href="/recipe/{self.recipe}/produce">생산</a>', html)

    def test_compare_has_no_button_column(self):
        self.assertNotIn(f"/recipe/{self.recipe}/produce", self.get(f"/compare?items={self.category}:{self.item_id}"))

    def test_no_recipe_link(self):
        self.assertEqual(dho_webapp._produce_button(None), "")
        self.assertEqual(dho_webapp._produce_button([{"category": "city", "item_id": 1, "name": "리스본"}]), "")

    def test_recipe_list(self):
        self.assertRegex(self.get("/recipe"), r'href="/recipe/\d+/produce">생산</a>')
        self.assertNotIn('/produce">생산</a>', self.get(f"/{self.category}"))


if __name__ == "__main__":
    unittest.main()
