# ship_builder.py의 선박 선택 목록 묶음·정렬 테스트
import unittest

from ship_builder import (
    bonus_grades, enhance_rows, group_bonuses, group_ships, material_expect, result_stats, ship_spec, slot_materials,
)


def ship(item_id, name, size, kind="전투용"):
    return {"item_id": item_id, "name": name, "선박 크기": size, "용도": kind}


class GroupShipsTest(unittest.TestCase):
    def test_groups_follow_size_order(self):
        groups = group_ships([ship(1, "갤리온", "대형2"), ship(2, "바사", "소형1"), ship(3, "캐럭", "중형")])
        self.assertEqual([g["size"] for g in groups], ["소형1", "중형", "대형2"])

    def test_ships_sorted_by_name_within_size(self):
        groups = group_ships([ship(5, "상업용 바사", "소형1"), ship(4, "전투용 바사", "소형1"), ship(6, "소형 캐러벨", "소형1")])
        self.assertEqual([s["name"] for s in groups[0]["ships"]], ["상업용 바사", "소형 캐러벨", "전투용 바사"])

    def test_missing_or_unknown_size_goes_last_as_other(self):
        groups = group_ships([ship(7, "개조 유송형 대만선", None), ship(8, "바사", "소형1"), ship(9, "무언가", "특대")])
        self.assertEqual([g["size"] for g in groups], ["소형1", "기타"])
        self.assertEqual([s["item_id"] for s in groups[-1]["ships"]], [7, 9])

    def test_keeps_id_name_and_kind(self):
        groups = group_ships([ship(10, "바사", "소형1", "교역용")])
        self.assertEqual(groups[0]["ships"], [{"item_id": 10, "name": "바사", "용도": "교역용"}])

    def test_empty(self):
        self.assertEqual(group_ships([]), [])


SPEC_REC = {
    "용도": "전투용", "선박 크기": "대형2", "추진 방식": "범선", "최대 조타 숙련도": 200,
    "필요 레벨": {"전투": 30, "모험": 15, "교역": 15}, "기본 재질": 42, "강화 횟수": 7, "기본 강화": 5, "재강화": 2,
    "내구도": 1200, "세로돛": 190, "가로돛": 230, "조력": 0, "선회": 6, "내파": 13, "장갑": 15,
    "선실": 600, "필요 선원": 120, "포실": 80, "창고": 1450,
}


class ShipSpecTest(unittest.TestCase):
    def test_attr_rows_layout(self):
        rows = ship_spec(SPEC_REC, "참나무")["attr_rows"]
        self.assertEqual([[k for k, _ in r] for r in rows], [["분류", "조타 숙련도", "필요 레벨"], ["기본 재질", "강화 횟수"]])
        attrs = dict(a for r in rows for a in r)
        self.assertEqual(attrs["조타 숙련도"], "200")
        self.assertEqual(attrs["분류"], "전투용 (대형2, 범선)")
        self.assertEqual(attrs["필요 레벨"], "모험 15, 교역 15, 전투 30")
        self.assertEqual(attrs["기본 재질"], {"item_id": 42, "name": "참나무"})
        self.assertEqual(attrs["강화 횟수"], "7 (기본 강화 : 5, 재강화 : 2)")

    def test_tables_keep_original_columns_and_commas(self):
        tables = ship_spec(SPEC_REC)["tables"]
        self.assertEqual([(h, cols) for h, cols, _ in tables], [
            ("기본 성능", ["내구도", "세로돛", "가로돛", "조력", "선회", "내파", "장갑"]),
            ("적재", ["선실", "필요 선원", "포실", "창고"])])
        self.assertEqual(tables[0][2][0], "1,200")
        self.assertEqual(tables[0][2][3], "0")
        self.assertEqual(tables[1][2][3], "1,450")

    def test_missing_values(self):
        spec = ship_spec({"item_id": 1, "name": "개조 유송형 대만선"})
        self.assertTrue(all(v is None for r in spec["attr_rows"] for _, v in r))
        self.assertEqual(set(spec["tables"][0][2]), {"–"})

    def test_material_name_falls_back_to_id(self):
        self.assertEqual(dict(ship_spec({"기본 재질": 7})["attr_rows"][1])["기본 재질"], {"item_id": 7, "name": "7"})


class GradeTest(unittest.TestCase):
    def test_bonus_grades(self):
        self.assertEqual([bonus_grades(g) for g in (None, 0, 1, 2, 3, 4, 5, 6, 8)],
                         [[], [], [1], [1], [1, 3], [1, 3], [1, 3], [1, 3, 6], [1, 3, 6]])


    def test_group_bonuses_in_class_order(self):
        rows = [{"item_id": 1, "name": "스킬 계승", "분류": "옵션 스킬"}, {"item_id": 2, "name": "선회 성능 강화", "분류": "기본 성능"},
                {"item_id": 3, "name": "내구력 강화", "분류": "기본 성능"}, {"item_id": 4, "name": "보조돛 추가", "분류": "선박 부품"}]
        groups = group_bonuses(rows)
        self.assertEqual([g["분류"] for g in groups], ["기본 성능", "옵션 스킬", "선박 부품"])
        self.assertEqual([b["name"] for b in groups[0]["bonuses"]], ["내구력 강화", "선회 성능 강화"])


def mat(item_id, name, kind, size=None, drive=None, ranges=None):
    return {"item_id": item_id, "name": name, "재료 종류": kind, "장착 선박 크기": size, "장착 추진 방식": drive,
            "성능 범위": ranges}


class SlotMaterialsTest(unittest.TestCase):
    ROWS = [
        mat(1, "체험 훈련용 세일", "돛", ranges={"세로돛": {"최소": 0, "최대": 10, "기대": 5}}),
        mat(2, "특수 주문 대형 노", "일반", "대형", "갤리"),
        mat(3, "삼나무 선박재료", "재질"),
        mat(4, "공용 대형 도선", "선체", "대형"),
        mat(5, "개량 포문", "포문"),
        mat(6, "대형 보강재", "일반", "대형", ranges={"선회": {"최소": -2, "최대": 0}, "내구도": {"최소": 40, "최대": 60}}),
    ]

    def test_kinds_and_hull_excluded(self):
        out = slot_materials(self.ROWS, {"선박 크기": "대형2", "추진 방식": "범선"})
        self.assertEqual({k: [m["item_id"] for m in v] for k, v in out.items()},
                         {"돛": [1], "포문": [5], "일반": [6], "재질": [3]})

    def test_size_and_propulsion_filter(self):
        small = slot_materials(self.ROWS, {"선박 크기": "소형1", "추진 방식": "범선"})
        self.assertEqual(small["일반"], [])
        galley = slot_materials(self.ROWS, {"선박 크기": "대형1", "추진 방식": "갤리"})
        self.assertEqual([m["item_id"] for m in galley["일반"]], [6, 2])

    def test_range_text_in_stat_order(self):
        out = slot_materials(self.ROWS, {"선박 크기": "대형1", "추진 방식": "범선"})
        self.assertEqual(out["일반"][0]["성능"], "내구도 40~60, 선회 -2~0")
        self.assertEqual(out["돛"][0]["성능"], "세로돛 0~10")

    def test_expect_attached(self):
        out = slot_materials(self.ROWS, {"선박 크기": "대형1", "추진 방식": "범선"})
        self.assertEqual(out["돛"][0]["기대"], {"세로돛": 5})


class EnhanceResultTest(unittest.TestCase):
    def test_expect_uses_refined_value(self):
        self.assertEqual(material_expect({"세로돛": {"최소": 10, "최대": 25, "기대": 17.5}}), {"세로돛": 17.5})

    def test_expect_falls_back_to_midpoint(self):
        self.assertEqual(material_expect({"선회": {"최소": -2, "최대": 0}, "내구도": {"최소": 5, "최대": 10}}),
                         {"선회": -1, "내구도": 7.5})
        self.assertEqual(material_expect({"선회": {"최소": None, "최대": 3}}), {})
        self.assertEqual(material_expect(None), {})

    def test_result_stats_base_and_cap(self):
        rows = result_stats({"내구도": 620, "세로돛": 150, "강화 상한": {"내구도": 120, "조력": 0}})
        self.assertEqual([r["성능"] for r in rows],
                         ["내구도", "세로돛", "가로돛", "조력", "선회", "내파", "장갑", "선실", "포실", "창고"])
        self.assertEqual(rows[0], {"성능": "내구도", "기본": 620, "상한": 120})
        self.assertEqual(rows[1]["상한"], None)
        self.assertEqual(rows[2]["기본"], None)
        self.assertEqual(rows[3]["상한"], 0)


class EnhanceRowsTest(unittest.TestCase):
    def test_only_base_rows(self):
        self.assertEqual(enhance_rows({"기본 강화": 2, "재강화": 1}), ["강화 1", "강화 2"])

    def test_missing_counts(self):
        self.assertEqual(enhance_rows({}), [])


if __name__ == "__main__":
    unittest.main()
