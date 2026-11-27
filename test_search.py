# /search 결과 묶음(get_search_results) 테스트 (DATABASE_URL의 Postgres 필요, 읽기 전용)
import os
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import dho_webapp


class SearchResultsTest(unittest.TestCase):
    def search(self, q):
        with dho_webapp.app.test_request_context("/search"):
            db = dho_webapp.get_db()
            return db, dho_webapp.get_search_results(db, q)

    def test_groups_match_per_category_query(self):
        with dho_webapp.app.test_request_context("/search"):
            db = dho_webapp.get_db()
            results = dho_webapp.get_search_results(db, "대포")
            self.assertGreater(len(results["groups"]), 1)
            self.assertEqual(results["total"], sum(g["count"] for g in results["groups"]))
            # 정제 검색 글자가 있으면 그걸 찾는다(refined_index.py)
            table = "refined.search" if dho_webapp._refined_on(db, "search") else "items_search"
            for g in results["groups"]:
                expected = db.execute(
                    f"SELECT item_id FROM {table} WHERE category = %s AND search_text ILIKE %s "
                    "ORDER BY item_id LIMIT %s",
                    (g["category"], "%대포%", dho_webapp.SEARCH_PER_CATEGORY),
                ).fetchall()
                self.assertEqual([e["item_id"] for e in g["entries"]], [r["item_id"] for r in expected])
                self.assertEqual(g["more"], g["count"] - len(g["entries"]))
                self.assertEqual(g["category_label"], dho_webapp.get_category_label(db, g["category"]))

    def test_large_category_is_capped(self):
        _, results = self.search("a")
        big = [g for g in results["groups"] if g["count"] > dho_webapp.SEARCH_PER_CATEGORY]
        self.assertTrue(big)
        for g in big:
            self.assertEqual(len(g["entries"]), dho_webapp.SEARCH_PER_CATEGORY)

    def test_category_prefix_narrows(self):
        # '직업 조선공' → 직업 카테고리만, 그 안의 결과는 '조선공' 검색과 같다
        _, everything = self.search("조선공")
        _, jobs = self.search("직업 조선공")
        self.assertEqual([g["category"] for g in jobs["groups"]], ["job"])
        self.assertEqual(jobs["groups"][0], next(g for g in everything["groups"] if g["category"] == "job"))
        _, goods = self.search("교역품 철광석")
        self.assertEqual([g["category"] for g in goods["groups"]], ["tradeGoods"])

    def test_category_suffix_narrows(self):
        # 뒤에 붙여도 같다: '조선공 연구' == '연구 조선공'
        _, before = self.search("연구 조선공")
        _, after = self.search("조선공 연구")
        self.assertEqual([g["category"] for g in after["groups"]], ["research"])
        self.assertEqual(after, before)
        _, goods = self.search("철광석 교역품")
        self.assertEqual([g["category"] for g in goods["groups"]], ["tradeGoods"])

    def test_category_name_alone_searches_everything(self):
        # 카테고리 이름만 넣으면 예전처럼 그 글자로 전체 검색
        _, results = self.search("직업")
        self.assertGreater(len(results["groups"]), 1)

    def test_no_match(self):
        _, results = self.search("없는검색어zzz")
        self.assertEqual(results, {"groups": [], "total": 0})


if __name__ == "__main__":
    unittest.main()
