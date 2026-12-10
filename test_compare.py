# compare.py의 비교 섹션/행 생성과 URL 키 파싱 테스트
import unittest

from compare import (
    apply_material, build_compare_sections, group_materials, parse_compare_keys, parse_material_choices,
    parse_number, ship_material_id,
)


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
        a = {"attrs": [], "tables": [table("획득 방법", ["장소"], [["런던"], ["리스본"]], 0)]}
        b = {"attrs": [], "tables": [table("획득 방법", ["장소"], [["세비야"]], 0)]}
        row = build_compare_sections([a, b])[0]["rows"][0]
        self.assertEqual(row["label"], "획득 방법")
        self.assertEqual([text_of(c) for c in row["cells"]], [[["런던"], ["리스본"]], [["세비야"]]])

    def test_ship_skill_one_row_per_skill(self):
        a = {"attrs": [], "tables": [table("선박 스킬", ["돛", "선박 재료 2", "c5"], [
            ["강화포문", "화약고", "제독실"], ["배수펌프", "수리도구 셋트", "특수 선창"]], 0)]}
        b = {"attrs": [], "tables": [table("선박 스킬", ["돛", "선박 재료 1", "선박 재료 2", "c5"], [
            ["갑판 장벽", "", "", ""], ["강화포문", "개량 중형 포문", "화약고", "제독실"]], 0)]}
        sec = build_compare_sections([a, b])[0]
        self.assertEqual(sec["title"], "선박 스킬")
        self.assertEqual([(r["label"], [text_of(c) for c in r["cells"]]) for r in sec["rows"]], [
            ("강화포문", [[["화약고", "제독실"]], [["개량 중형 포문", "화약고", "제독실"]]]),
            ("배수펌프", [[["수리도구 셋트", "특수 선창"]], None]),
            ("갑판 장벽", [None, [["기본 보유"]]]),
        ])

    def test_ship_skill_edited_value_splits_materials(self):
        links = [{"category": "shipMaterial", "item_id": n, "text": t} for n, t in ((1, "화약고"), (2, "제독실"))]
        rows = [[cell("강화포문"), cell("화약고, 제독실", links)], [cell("급가속"), cell("–")]]
        it = {"attrs": [], "tables": [{"label": "선박 스킬", "headers": ["스킬", "필요 재료"], "rows": rows, "position": 0}]}
        sec = build_compare_sections([it])[0]
        self.assertEqual([text_of(r["cells"][0]) for r in sec["rows"]], [[["화약고", "제독실"]], [["기본 보유"]]])

    def test_order_follows_positions_and_groups_attrs(self):
        secs = build_compare_sections([SHIP_A, SHIP_B])
        self.assertEqual(
            [(s["title"], [r["label"] for r in s["rows"]]) for s in secs],
            [(None, ["분류", "강화 횟수"]), ("기본 성능", ["내구도", "선회"]),
             ("선박 스킬", ["고층 감시대", "급가속", "대 마스트"]), (None, ["기본 재질"])],
        )

    def test_missing_values_are_none_across_categories(self):
        cannon = {"attrs": [attr("사정거리", "500", 0), attr("분류", "대포", 1)], "tables": []}
        secs = build_compare_sections([SHIP_A, cannon])
        rows = {r["label"]: r for s in secs for r in s["rows"]}
        self.assertIsNone(rows["사정거리"]["cells"][0])
        self.assertIsNone(rows["내구도"]["cells"][1])
        self.assertEqual(text_of(rows["분류"]["cells"][1]), [["대포"]])

    def test_union_of_differing_headers(self):
        a = {"attrs": [], "tables": [table("적재", ["창고", "포실"], [["A", "B"]], 0)]}
        b = {"attrs": [], "tables": [table("적재", ["창고", "선원", "포실"], [["C", "", "D"]], 0)]}
        sec = build_compare_sections([a, b])[0]
        self.assertEqual([r["label"] for r in sec["rows"]], ["창고", "선원", "포실"])
        self.assertEqual([text_of(c) for c in sec["rows"][1]["cells"]], [None, None])

    def test_new_key_inserted_after_its_predecessor(self):
        a = {"attrs": [attr("x", "1", 0), attr("z", "1", 1)], "tables": []}
        b = {"attrs": [attr("x", "1", 0), attr("y", "1", 1), attr("z", "1", 2)], "tables": []}
        rows = build_compare_sections([a, b])[0]["rows"]
        self.assertEqual([r["label"] for r in rows], ["x", "y", "z"])


MATERIALS = {
    33797: {"item_id": 33797, "name": "너도밤나무", "pct": {"내구도": 100, "세로돛": 100, "가로돛": 100}},
    33821: {"item_id": 33821, "name": "철", "pct": {"내구도": 140, "세로돛": 95, "가로돛": 95}},
    33845: {"item_id": 33845, "name": "제례용 금속 소재", "pct": {"내구도": 140, "세로돛": 95, "가로돛": 95}},
}
IRON_SHIP = {  # /ship/251175 — 기본 재질 철
    "attrs": [{"label": "기본 재질", "text": "철", "position": 10,
               "links": [{"category": "shipBaseMaterial", "item_id": 33821, "text": "철"}]}],
    "tables": [table("기본 성능", ["내구도", "세로돛", "가로돛", "선회"], [["1,064", "308", "170", "5"]], 4)],
}


class MaterialTest(unittest.TestCase):
    def test_iron_to_beech_divides_out_material_pct(self):
        it = apply_material(IRON_SHIP, MATERIALS, 33797)
        perf = it["tables"][0]["rows"][0]
        self.assertEqual([c["text"] for c in perf], ["760", "324", "179", "5"])  # 1064/1.4, 308/0.95, 170/0.95
        self.assertEqual([c.get("orig") for c in perf], ["1,064", "308", "170", None])
        mat = it["attrs"][0]
        self.assertEqual((mat["text"], mat["orig"], mat["links"][0]["item_id"]), ("너도밤나무", "철", 33797))
        self.assertEqual(IRON_SHIP["tables"][0]["rows"][0][0]["text"], "1,064")  # 원본은 그대로

    def test_same_or_unknown_material_is_noop(self):
        self.assertIs(apply_material(IRON_SHIP, MATERIALS, 33821), IRON_SHIP)
        self.assertIs(apply_material(IRON_SHIP, MATERIALS, 999), IRON_SHIP)
        cannon = {"attrs": [attr("사정거리", "500", 0)], "tables": []}
        self.assertIs(apply_material(cannon, MATERIALS, 33797), cannon)

    def test_converted_values_feed_compare_and_orig(self):
        beech = apply_material(IRON_SHIP, MATERIALS, 33797)
        secs = build_compare_sections([beech, IRON_SHIP])
        perf = next(s for s in secs if s["title"] == "기본 성능")
        self.assertEqual(perf["rows"][0]["below"], {0: "▼304"})  # 760 vs 1,064
        rows = {r["label"]: r for s in secs for r in s["rows"]}
        self.assertEqual(rows["기본 재질"]["cells"][0][0][0]["orig"], "철")

    def test_ship_material_id(self):
        self.assertEqual(ship_material_id(IRON_SHIP), 33821)
        self.assertIsNone(ship_material_id({"attrs": [], "tables": []}))

    def test_group_materials_by_effect(self):
        groups = group_materials(MATERIALS)
        self.assertEqual([g["label"] for g in groups], ["내구 100% · 돛 100%", "내구 140% · 돛 95%"])
        self.assertEqual([m["name"] for m in groups[1]["materials"]], ["철", "제례용 금속 소재"])

    def test_parse_material_choices(self):
        self.assertEqual(parse_material_choices("251175:33797, 1:2,bad,3:x,:4"), {251175: 33797, 1: 2})
        self.assertEqual(parse_material_choices(None), {})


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
