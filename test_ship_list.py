# 선박 목록 열(주·부 돛 4칸 숨김, 총 돛수치 = 세로돛 + 가로돛) 테스트 (DATABASE_URL의 Postgres와 정제 데이터 필요)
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


def q(sql, params=()):
    with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
        return conn.execute(sql, params).fetchall()


class ShipListTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 재질이 100%가 아니라 너도밤나무 환산이 달라지는 배 하나
        cls.ship, cls.name, cls.v, cls.h, cls.vp, cls.hp = q(
            'SELECT s.item_id, ic.name, s."세로돛", s."가로돛", m."세로돛(%%)", m."가로돛(%%)" FROM refined.ship s '
            "JOIN items_core ic ON ic.category = 'ship' AND ic.item_id = s.item_id "
            'JOIN refined."shipBaseMaterial" m ON m.item_id = s."기본 재질" '
            'WHERE s."세로돛" IS NOT NULL AND s."가로돛" IS NOT NULL AND m."세로돛(%%)" <> 100 ORDER BY s.item_id LIMIT 1')[0]

    def get(self, query=""):
        r = dho_webapp.app.test_client().get(f"/ship?{query}", base_url=BASE,
                                              headers={"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"})
        self.assertEqual(r.status_code, 200)
        return r.get_data(as_text=True)

    def row(self, html):
        """이 배의 행 셀 텍스트 목록."""
        start = html.index(f"/ship/{self.ship}")
        tr = html[html.rindex("<tr", 0, start):html.index("</tr>", start)]
        return [re.sub(r"<[^>]+>|\s+", "", c) for c in re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)]

    def headers(self, html):
        thead = html[html.index("<thead"):html.index("</thead>")]
        return [re.sub(r"<[^>]+>|\s+|[▲▼]", "", h) for h in re.findall(r"<th[^>]*>(.*?)</th>", thead, re.S)]

    def test_columns(self):
        heads = self.headers(self.get(f"q={self.name}"))
        for hidden in ("주세로돛", "부세로돛", "주가로돛", "부가로돛"):
            self.assertNotIn(hidden, heads)
        i = heads.index("가로돛")
        self.assertEqual(heads[i - 1:i + 2], ["세로돛", "가로돛", "총돛수치"])

    def test_total_value(self):
        html = self.get(f"q={self.name}")
        cells, heads = self.row(html), self.headers(html)
        i = heads.index("총돛수치")
        self.assertEqual(cells[i - 2:i + 1], [f"{self.v:,}", f"{self.h:,}", f"{self.v + self.h:,}"])

    def test_total_beech(self):
        html = self.get(f"q={self.name}&beech=1")
        cells, heads = self.row(html), self.headers(html)
        v, h = round(self.v * 100 / self.vp), round(self.h * 100 / self.hp)
        self.assertEqual(cells[heads.index("총돛수치")], f"{v + h:,}")

    def test_sort_by_total(self):
        html = self.get("sort=총 돛수치&dir=desc")
        top = q('SELECT max("세로돛" + "가로돛") FROM refined.ship')[0][0]
        heads = self.headers(html)
        first = html[html.index("<tbody", html.index("</thead>")):]
        first_row = [re.sub(r"<[^>]+>|\s+", "", c) for c in re.findall(r"<td[^>]*>(.*?)</td>", first[:first.index("</tr>")], re.S)]
        self.assertEqual(first_row[heads.index("총돛수치")], f"{top:,}")


if __name__ == "__main__":
    unittest.main()
