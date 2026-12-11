# ship_builder.py의 선박 선택 목록 묶음·정렬 테스트
import unittest

from ship_builder import group_ships, ship_spec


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


if __name__ == "__main__":
    unittest.main()
