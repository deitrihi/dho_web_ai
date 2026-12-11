# ship_builder.py의 선박 선택 목록 묶음·정렬 테스트
import unittest

from ship_builder import group_ships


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


if __name__ == "__main__":
    unittest.main()
