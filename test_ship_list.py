# 선박 목록 열(주·부 돛 4칸 숨김, 총 돛수치 = 세로돛 + 가로돛)과 선박 스킬 필터 테스트 (DATABASE_URL의 Postgres와 정제 데이터 필요)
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
        i = heads.index("내구도")
        self.assertEqual(heads[i:i + 4], ["내구도", "총돛수치", "세로돛", "가로돛"])

    def test_total_value(self):
        html = self.get(f"q={self.name}")
        cells, heads = self.row(html), self.headers(html)
        i = heads.index("총돛수치")
        self.assertEqual(cells[i:i + 3], [f"{self.v + self.h:,}", f"{self.v:,}", f"{self.h:,}"])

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

    def total(self, html):
        return int(re.search(r">([\d,]+)건<", html)[1].replace(",", ""))

    def test_skill_filter(self):
        # 어느 한쪽만 가진 배가 있는 스킬 두 개를 골라 OR·AND 건수를 비교
        have = {}
        for ship, skill in q("SELECT s.item_id, (e->'스킬'->>'item_id')::int FROM refined.ship s "
                             'CROSS JOIN jsonb_array_elements(s."선박 스킬") e'):
            have.setdefault(skill, set()).add(ship)
        have.pop(None, None)
        a, b = next((a, b) for a in sorted(have) for b in sorted(have) if a < b and have[a] & have[b] and have[a] ^ have[b])
        self.assertEqual(self.total(self.get(f"skill={a}&skill={b}")), len(have[a] | have[b]))
        html = self.get(f"skill={a}&skill={b}&and=1")
        self.assertEqual(self.total(html), len(have[a] & have[b]))
        self.assertIn(f"&skill={a}&skill={b}&and=1", html.replace("&amp;", "&"))  # 정렬 링크에도 유지

    def test_skill_rows(self):
        """기술별 줄에는 그 기술이 필요하고 가진 배가 있는 선박 스킬이 모두 나온다."""
        form = self.get()
        form = form[form.index('ship-filter">'):form.index("</form>", form.index('ship-filter">'))]
        for need in ("항해기술", "병기기술", "관리기술"):
            start = form.index(f">{need}</th>")
            shown = {int(v) for v in re.findall(r'name="skill" value="(\d+)"', form[start:form.index("</tr>", start)])}
            want = {r[0] for r in q(
                'SELECT ss.item_id FROM refined."shipSkill" ss WHERE EXISTS (SELECT 1 FROM jsonb_array_elements(ss."필요 스킬") n '
                "WHERE n->'스킬'->>'name' = %s) AND EXISTS (SELECT 1 FROM refined.ship s CROSS JOIN "
                "jsonb_array_elements(s.\"선박 스킬\") e WHERE (e->'스킬'->>'item_id')::int = ss.item_id)", (need,))}
            self.assertEqual(shown, want)


if __name__ == "__main__":
    unittest.main()
