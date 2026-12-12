# 선박 빌드 재료 정렬(ship_material_order) 단위 테스트 — DB 없이 실행
import unittest

from ship_material_order import parse_saved, slot_orders

# 이름순으로 받는다(editor SQL의 ORDER BY m.name)
MATERIALS = [
    {"item_id": 5, "name": "가 재질", "재료 종류": "재질"},
    {"item_id": 1, "name": "나 돛", "재료 종류": "돛"},
    {"item_id": 3, "name": "다 일반", "재료 종류": "일반"},
    {"item_id": 2, "name": "라 돛", "재료 종류": "돛"},
    {"item_id": 4, "name": "마 일반", "재료 종류": "일반"},
    {"item_id": 6, "name": "바 선체", "재료 종류": "선체"},
]


class SlotOrdersTest(unittest.TestCase):
    def test_default_is_kind_then_name(self):
        self.assertEqual(slot_orders(MATERIALS, {}), {"돛": [1, 2], "포문": [], "일반": [3, 4, 5]})

    def test_saved_order_first_then_new_items_in_default_order(self):
        # 4·5만 저장(재질이 일반보다 앞으로 섞임), 3은 새로 생긴 재료 → 뒤에 기본 순서로
        got = slot_orders(MATERIALS, {"일반": [5, 4], "돛": [2, 1]})
        self.assertEqual(got["일반"], [5, 4, 3])
        self.assertEqual(got["돛"], [2, 1])

    def test_unknown_and_other_slot_ids_are_dropped(self):
        got = slot_orders(MATERIALS, {"돛": [99, 3, 2, 2]})
        self.assertEqual(got["돛"], [2, 1])


class ParseSavedTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_saved('{"돛": [2, 1], "일반": [3]}'), {"돛": [2, 1], "일반": [3]})

    def test_bad_values_are_ignored(self):
        self.assertEqual(parse_saved(None), {})
        self.assertEqual(parse_saved("not json"), {})
        self.assertEqual(parse_saved("[1, 2]"), {})
        self.assertEqual(parse_saved('{"돛": [1, "2", true, 3.5], "선체": [1], "포문": "x"}'), {"돛": [1]})


if __name__ == "__main__":
    unittest.main()
