# 선박 빌드 재료 정렬(ship_material_order) 단위 테스트 — DB 없이 실행
import unittest

from ship_material_order import (FAVORITES_MAX, clean_favorites, general_category, material_effect_label, parse_favorites,
                                 parse_saved, slot_orders)

# 이름순으로 받는다(editor SQL의 ORDER BY m.name). 일반 3·4는 같은 카테고리(선회)
MATERIALS = [
    {"item_id": 5, "name": "가 재질", "재료 종류": "재질", "선박 기본 재질": 1},
    {"item_id": 1, "name": "나 돛", "재료 종류": "돛"},
    {"item_id": 3, "name": "다 일반", "재료 종류": "일반", "성능 범위": {"선회": {}}},
    {"item_id": 2, "name": "라 돛", "재료 종류": "돛"},
    {"item_id": 4, "name": "마 일반", "재료 종류": "일반", "성능 범위": {"선회": {}, "내구도": {}}},
    {"item_id": 6, "name": "바 선체", "재료 종류": "선체"},
]


class SlotOrdersTest(unittest.TestCase):
    def test_default_is_kind_then_name(self):
        self.assertEqual(slot_orders(MATERIALS, {}), {"돛": [1, 2], "포문": [], "일반": [3, 4, 5]})

    def test_saved_order_first_then_new_items_in_default_order(self):
        # 4·5만 저장, 3은 새로 생긴 재료 → 같은 카테고리(선회) 안에서 뒤에. 재질(5)은 저장 순서와 상관없이 맨 아래
        got = slot_orders(MATERIALS, {"일반": [5, 4], "돛": [2, 1]})
        self.assertEqual(got["일반"], [4, 3, 5])
        self.assertEqual(got["돛"], [2, 1])

    def test_unknown_and_other_slot_ids_are_dropped(self):
        got = slot_orders(MATERIALS, {"돛": [99, 3, 2, 2]})
        self.assertEqual(got["돛"], [2, 1])

    def test_general_categories_come_first(self):
        mats = [
            {"item_id": 10, "name": "가", "재료 종류": "일반", "성능 범위": {"조력": {}}},
            {"item_id": 11, "name": "나", "재료 종류": "재질", "선박 기본 재질": 1, "성능 범위": {"선회": {}}},
            {"item_id": 12, "name": "다", "재료 종류": "일반", "성능 범위": {"내구도": {}}},
            {"item_id": 13, "name": "라", "재료 종류": "일반", "성능 범위": {"가로돛": {}, "내파": {}}},
        ]
        # 저장 순서가 카테고리를 거슬러도 카테고리 순서(내구도 → … → 내파 → … → 조력 → 재질)가 먼저
        self.assertEqual(slot_orders(mats, {"일반": [11, 10, 13, 12]})["일반"], [12, 13, 10, 11])


class MaterialEffectTest(unittest.TestCase):
    @staticmethod
    def mat(item_id, d, v, h=None, base=1):
        return {"item_id": item_id, "name": str(item_id), "재료 종류": "재질", "선박 기본 재질": base,
                "재질 내구도(%)": d, "재질 세로돛(%)": v, "재질 가로돛(%)": v if h is None else h}

    def test_label(self):
        self.assertEqual(material_effect_label(self.mat(1, 141, 96)), "내구도 141% · 돛 96%")
        self.assertEqual(material_effect_label(self.mat(1, 120, 110, 105)), "내구도 120% · 세로 110% · 가로 105%")
        self.assertEqual(material_effect_label(self.mat(1, None, None)), "")  # 기본 재질 수치가 없음
        self.assertEqual(material_effect_label({"선박 기본 재질": None, "재질 내구도(%)": 100}), "")  # 재질 재료가 아님

    def test_material_category_sorted_by_effect_then_saved_order(self):
        mats = [self.mat(20, 111, 105), self.mat(21, 141, 96), self.mat(22, 120, 110), self.mat(23, 141, 96),
                self.mat(24, None, None), self.mat(25, 120, 103),
                {"item_id": 26, "name": "x", "재료 종류": "일반", "성능 범위": {"선회": {}}}]
        # 내구도 높은 순 → 돛 높은 순, 같은 효과 안에서는 저장 순서(23이 21보다 앞), 효과를 모르면 맨 뒤. 다른 카테고리가 먼저
        got = slot_orders(mats, {"일반": [23, 25, 20, 21, 24, 22]})["일반"]
        self.assertEqual(got, [26, 23, 21, 22, 25, 20, 24])


class GeneralCategoryTest(unittest.TestCase):
    def test_first_stat_in_priority_order(self):
        cat = lambda *keys, base=None: general_category({"성능 범위": {k: {} for k in keys}, "선박 기본 재질": base})
        self.assertEqual(cat("내파", "선회"), "선회")
        self.assertEqual(cat("가로돛", "세로돛", "장갑"), "장갑")
        self.assertEqual(cat("세로돛"), "돛")
        self.assertEqual(cat("창고", "포실"), "창고")
        self.assertEqual(cat("조력"), "조력")
        self.assertEqual(cat("내구도", "선실"), "선실")
        self.assertEqual(cat("내구도"), "내구도")
        self.assertEqual(cat(), "내구도")
        self.assertEqual(cat("내구도", "선회", base=3), "재질")  # 기본 재질이 있으면 성능과 상관없이 재질

    def test_raised_stat_before_lowered_stat(self):
        # 기대값이 +인 성능이 먼저(실제 재료 값)
        cat = lambda **stats: general_category({"성능 범위": {k: {"기대": v} for k, v in stats.items()}})
        self.assertEqual(cat(선실=-2, 창고=6), "창고")  # 금고
        self.assertEqual(cat(선회=-1, 포실=4), "포실")  # 납포탄
        self.assertEqual(cat(선회=-1, 조력=4), "조력")  # 특수 주문 대형 노
        self.assertEqual(cat(선회=-1, 장갑=1, 내구도=20), "장갑")  # 선미회랑
        self.assertEqual(cat(창고=-2, 내구도=20), "내구도")  # 선체 격벽판
        self.assertEqual(cat(선실=4, 창고=-2), "선실")  # 오락실 — 원래대로
        self.assertEqual(cat(장갑=2, 가로돛=-5, 세로돛=-5), "장갑")  # 목재 가공
        self.assertEqual(cat(창고=-2), "창고")  # 올려 주는 성능이 없으면 예전처럼


class ParseSavedTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_saved('{"돛": [2, 1], "일반": [3]}'), {"돛": [2, 1], "일반": [3]})

    def test_bad_values_are_ignored(self):
        self.assertEqual(parse_saved(None), {})
        self.assertEqual(parse_saved("not json"), {})
        self.assertEqual(parse_saved("[1, 2]"), {})
        self.assertEqual(parse_saved('{"돛": [1, "2", true, 3.5], "선체": [1], "포문": "x"}'), {"돛": [1]})


class FavoritesTest(unittest.TestCase):
    def test_clean_keeps_order_and_drops_bad_and_duplicate_ids(self):
        self.assertEqual(clean_favorites([3, "4", True, 3.5, 1, 3]), [3, 1])
        self.assertEqual(clean_favorites("1,2"), [])
        self.assertEqual(clean_favorites(None), [])

    def test_clean_limits_count(self):
        self.assertEqual(clean_favorites(list(range(FAVORITES_MAX + 5))), list(range(FAVORITES_MAX)))

    def test_parse(self):
        self.assertEqual(parse_favorites("[5, 2]"), [5, 2])
        self.assertEqual(parse_favorites(None), [])
        self.assertEqual(parse_favorites(""), [])
        self.assertEqual(parse_favorites("not json"), [])
        self.assertEqual(parse_favorites('{"a": 1}'), [])


if __name__ == "__main__":
    unittest.main()
