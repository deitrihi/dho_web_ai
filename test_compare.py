# compare.py의 비교 섹션/행 생성과 URL 키 파싱 테스트
import unittest

from compare import build_compare_sections, parse_compare_keys, parse_number


def cell(text, links=None):
    return {"text": text, "links": links or []}


def attr(label, text, position):
    return {"label": label, "text": text, "links": [], "position": position}


def table(label, headers, rows, position):
    return {"label": label, "headers": headers, "rows": [[cell(t) for t in r] for r in rows], "position": position}


SHIP_A = {
    "attrs": [attr("분류", "모험용", 0), attr("강화 횟수", "8", 1), attr("기본 재질", "나무", 9)],
    "tables": [
        table("기본 성능", ["내구도", "선회"], [["847", "9"]], 2),
        table("선박 스킬", ["돛"], [["고층 감시대"], ["급가속"]], 5),
    ],
}
SHIP_B = {
    "attrs": [attr("분류", "전투용", 0), attr("강화 횟수", "6", 1), attr("기본 재질", "나무", 9)],
    "tables": [
        table("기본 성능", ["내구도", "선회"], [["1,200", "9"]], 2),
        table("선박 스킬", ["돛"], [["대 마스트"]], 5),
    ],
}


def text_of(c):
    return None if c is None else [[p["text"] for p in line] for line in c]


class BuildCompareSectionsTest(unittest.TestCase):
    def test_single_row_table_flattened_per_header(self):
        secs = build_compare_sections([SHIP_A, SHIP_B])
        perf = next(s for s in secs if s["title"] == "기본 성능")
        self.assertEqual([r["label"] for r in perf["rows"]], ["내구도", "선회"])
        self.assertEqual(text_of(perf["rows"][0]["cells"][1]), [["1,200"]])

    def test_max_marked_only_when_values_differ(self):
        perf = next(s for s in build_compare_sections([SHIP_A, SHIP_B]) if s["title"] == "기본 성능")
        self.assertEqual(perf["rows"][0]["max"], {1})  # 1,200 > 847
        self.assertEqual(perf["rows"][1]["max"], set())  # 9 == 9

    def test_below_shows_gap_from_max(self):
        c = {"attrs": [], "tables": [table("기본 성능", ["내구도"], [["1,000"]], 0)]}
        secs = build_compare_sections([SHIP_A, SHIP_B, c])
        perf = next(s for s in secs if s["title"] == "기본 성능")  # 847, 1,200, 1,000
        self.assertEqual(perf["rows"][0]["below"], {0: "▼353", 2: "▼200"})
        same = next(s for s in build_compare_sections([SHIP_A, SHIP_B]) if s["title"] == "기본 성능")
        self.assertEqual(same["rows"][1]["below"], {})  # 선회 9 == 9

    def test_below_formats_thousands_and_decimals(self):
        a = {"attrs": [attr("x", "5,000", 0), attr("y", "1.5", 1)], "tables": []}
        b = {"attrs": [attr("x", "1,000", 0), attr("y", "1", 1)], "tables": []}
        rows = build_compare_sections([a, b])[0]["rows"]
        self.assertEqual(rows[0]["below"], {1: "▼4,000"})
        self.assertEqual(rows[1]["below"], {1: "▼0.5"})

    def test_multi_row_table_becomes_one_row_of_lines(self):
        secs = build_compare_sections([SHIP_A, SHIP_B])
        rows = [r for s in secs if s["title"] is None for r in s["rows"]]
        skill = next(r for r in rows if r["label"] == "선박 스킬")
        self.assertEqual(text_of(skill["cells"][0]), [["고층 감시대"], ["급가속"]])
        self.assertEqual(text_of(skill["cells"][1]), [["대 마스트"]])

    def test_order_follows_positions_and_groups_attrs(self):
        secs = build_compare_sections([SHIP_A, SHIP_B])
        self.assertEqual(
            [(s["title"], [r["label"] for r in s["rows"]]) for s in secs],
            [(None, ["분류", "강화 횟수"]), ("기본 성능", ["내구도", "선회"]), (None, ["선박 스킬", "기본 재질"])],
        )

    def test_missing_values_are_none_across_categories(self):
        cannon = {"attrs": [attr("사정거리", "500", 0), attr("분류", "대포", 1)], "tables": []}
        secs = build_compare_sections([SHIP_A, cannon])
        rows = {r["label"]: r for s in secs for r in s["rows"]}
        self.assertIsNone(rows["사정거리"]["cells"][0])
        self.assertIsNone(rows["내구도"]["cells"][1])
        self.assertEqual(text_of(rows["분류"]["cells"][1]), [["대포"]])

    def test_union_of_differing_headers(self):
        a = {"attrs": [], "tables": [table("선박 스킬", ["돛", "c5"], [["A", "B"]], 0)]}
        b = {"attrs": [], "tables": [table("선박 스킬", ["돛", "포문", "c5"], [["C", "", "D"]], 0)]}
        sec = build_compare_sections([a, b])[0]
        self.assertEqual([r["label"] for r in sec["rows"]], ["돛", "포문", "c5"])
        self.assertEqual([text_of(c) for c in sec["rows"][1]["cells"]], [None, None])

    def test_new_key_inserted_after_its_predecessor(self):
        a = {"attrs": [attr("x", "1", 0), attr("z", "1", 1)], "tables": []}
        b = {"attrs": [attr("x", "1", 0), attr("y", "1", 1), attr("z", "1", 2)], "tables": []}
        rows = build_compare_sections([a, b])[0]["rows"]
        self.assertEqual([r["label"] for r in rows], ["x", "y", "z"])


class ParseTest(unittest.TestCase):
    def test_parse_number(self):
        self.assertEqual(parse_number("1,200"), 1200)
        self.assertEqual(parse_number("-3.5"), -3.5)
        self.assertIsNone(parse_number("Lv 30"))
        self.assertIsNone(parse_number(""))

    def test_parse_compare_keys(self):
        self.assertEqual(
            parse_compare_keys("ship:1, cannon:2,ship:1,bad,ship:x,:3"),
            [("ship", 1), ("cannon", 2)],
        )
        self.assertEqual(parse_compare_keys(None), [])


if __name__ == "__main__":
    unittest.main()
