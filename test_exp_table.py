# exp_table.json(현재 레벨 → 다음 레벨까지 필요한 캐릭터·부관 경험치)의 단위 테스트 (DB 없음)
import json
import unittest
from pathlib import Path

TABLE = json.loads((Path(__file__).parent / "exp_table.json").read_text(encoding="utf-8"))


class DataTest(unittest.TestCase):
    def test_levels_continuous(self):
        self.assertEqual(list(TABLE), [str(n) for n in range(95)])

    def test_required_exp_increases(self):
        for kind in ("캐릭터", "부관"):
            values = [row[kind] for row in TABLE.values()]
            self.assertTrue(all(a < b for a, b in zip(values, values[1:])), kind)

    def test_cumulative_matches_excel(self):
        # 엑셀 '누적' 열의 값 — 레벨 49, 74, 94까지의 합
        for kind, expected in (("캐릭터", (429250, 3809850, 14993630)), ("부관", (4292500, 38098500, 149936300))):
            values = [row[kind] for row in TABLE.values()]
            self.assertEqual(tuple(sum(values[:n + 1]) for n in (49, 74, 94)), expected, kind)


if __name__ == "__main__":
    unittest.main()
