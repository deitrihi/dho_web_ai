# 창고 적재 시뮬레이션과 슬롯 나누기의 단위 테스트
import unittest

from produce_cargo import collect_craft_steps, simulate_cargo, split_by_caps


def step(name, crafts, inputs, output=None, per_craft=1, npc=False, depth=0):
    return {"key": (name, npc), "name": name, "npc": npc, "crafts": crafts, "inputs": inputs,
            "output": output, "yield": per_craft, "depth": depth}


def stop(buys, npcs=()):
    return {"buys": buys, "npcs": set(npcs)}


class SimulateCargoTest(unittest.TestCase):
    def test_book_craft_frees_cargo_at_each_stop(self):
        steps = [step("수프", 100, {"tradeGoods_1": 100, "tradeGoods_2": 100}, "consumable_9")]
        r = simulate_cargo([stop([("tradeGoods_1", 100)]), stop([("tradeGoods_2", 100)])], steps, 150)
        self.assertEqual([s["load"] for s in r["stops"]], [100, 0])
        self.assertEqual(r["peak"], 100)
        self.assertEqual(r["over"], 0)
        self.assertEqual(r["stops"][1]["crafts"], [{"name": "수프", "count": 100}])
        self.assertEqual(r["unfinished"], [])

    def test_goods_output_stays_in_cargo(self):
        steps = [step("밀가루", 50, {"tradeGoods_1": 50}, "tradeGoods_2")]
        r = simulate_cargo([stop([("tradeGoods_1", 50)])], steps, 100)
        self.assertEqual(r["peak"], 50)

    def test_npc_craft_only_at_its_stop(self):
        steps = [step("요리", 10, {"tradeGoods_1": 10}, "consumable_9", npc=True)]
        r = simulate_cargo([stop([("tradeGoods_1", 10)]), stop([], [("요리", True)])], steps, 100)
        self.assertEqual([s["load"] for s in r["stops"]], [10, 0])

    def test_missing_material_blocks_craft_and_reports_unfinished(self):
        steps = [step("수프", 10, {"tradeGoods_1": 10, "tradeGoods_2": 10}, "consumable_9")]
        r = simulate_cargo([stop([("tradeGoods_1", 10)])], steps, 100)
        self.assertEqual(r["stops"][0]["load"], 10)
        self.assertEqual(r["unfinished"], [{"name": "수프", "count": 10}])

    def test_chain_uses_intermediate_and_counts_surplus(self):
        steps = [step("소금", 2, {"tradeGoods_1": 2}, "tradeGoods_2", per_craft=3, depth=1),
                 step("요리", 5, {"tradeGoods_2": 5}, "consumable_9")]
        r = simulate_cargo([stop([("tradeGoods_1", 2)])], steps, 100)
        self.assertEqual(r["stops"][0]["load"], 1)  # 소금 6개 중 5개 사용, 1개 남음
        self.assertEqual(r["unfinished"], [])

    def test_output_that_never_fits_counts_as_over(self):
        steps = [step("분할", 1, {"tradeGoods_1": 1}, "tradeGoods_2", per_craft=5)]
        r = simulate_cargo([stop([("tradeGoods_1", 1)])], steps, 3)
        self.assertEqual(r["peak"], 5)
        self.assertEqual(r["over"], 2)
        self.assertEqual(r["unfinished"], [{"name": "분할", "count": 1}])

    def test_growing_craft_runs_in_batches_through_consumer(self):
        # 재료 1개로 교역품 5개를 만들지만 상위 제작이 바로 소비품으로 바꾸므로 나눠 하면 창고 안에서 끝난다
        steps = [step("분할", 10, {"tradeGoods_1": 10}, "tradeGoods_2", per_craft=5, depth=1),
                 step("요리", 50, {"tradeGoods_2": 50}, "consumable_9")]
        r = simulate_cargo([stop([("tradeGoods_1", 10)])], steps, 16)
        self.assertEqual(r["unfinished"], [])
        self.assertEqual(r["over"], 0)
        self.assertEqual(r["stops"][0]["load"], 0)

    def test_partial_batch_stops_at_cap(self):
        steps = [step("분할", 4, {"tradeGoods_1": 4}, "tradeGoods_2", per_craft=3)]
        r = simulate_cargo([stop([("tradeGoods_1", 4)])], steps, 8)
        self.assertEqual(r["stops"][0]["load"], 8)  # 2회: 재료 2 + 결과 6
        self.assertEqual(r["unfinished"], [{"name": "분할", "count": 2}])
        self.assertEqual(r["over"], 4)  # 다 만들면 결과물 12개, 창고 8

    def test_overflow_reported(self):
        r = simulate_cargo([stop([("tradeGoods_1", 120)])], [], 100)
        self.assertEqual(r["over"], 20)

    def test_non_goods_material_is_not_cargo(self):
        steps = [step("수프", 10, {"consumable_1": 10, "tradeGoods_2": 10}, "consumable_9")]
        r = simulate_cargo([stop([("consumable_1", 10)])], steps, 100)
        self.assertEqual(r["peak"], 0)

    def test_partial_consumption_totals_exactly(self):
        steps = [step("수프", 3, {"tradeGoods_1": 4}, "consumable_9")]
        r = simulate_cargo([stop([("tradeGoods_1", 2)]), stop([("tradeGoods_1", 2)])], steps, 100)
        self.assertEqual(r["unfinished"], [])
        self.assertEqual(r["stops"][-1]["load"], 0)


class SplitByCapsTest(unittest.TestCase):
    def test_split_sums_to_quantity_in_proportion(self):
        self.assertEqual(split_by_caps(1160, [3000, 3000, 2800, 2800]), [300, 300, 280, 280])
        self.assertEqual(sum(split_by_caps(1001, [3000, 3000, 2800, 2800])), 1001)

    def test_proportional_loads_fit_every_slot(self):
        caps = [3000, 3000, 2800, 2800]
        goods = [4001, 3333, 2222, 2044]
        loads = [sum(col) for col in zip(*(split_by_caps(q, caps) for q in goods))]
        self.assertEqual(sum(loads), sum(goods))
        for load, cap in zip(loads, caps):
            self.assertLessEqual(load, cap + len(goods))

    def test_zero_caps(self):
        self.assertEqual(split_by_caps(10, [0, 0]), [0, 0])


class CollectCraftStepsTest(unittest.TestCase):
    def test_merges_same_recipe_and_skips_owned(self):
        sub = {"item_id": 2, "name": "밀가루", "npcs": [], "yields": {("tradeGoods", 20): 1}}
        def node(key, need, children=None, recipe=None, crafts=None, skip=False):
            return {"key": key, "name": key, "need": need, "skip": skip, "children": children, "recipe": recipe,
                    "crafts": crafts, "yield": 1}
        flour = lambda n: node("tradeGoods_20", n, [node("tradeGoods_10", n)], sub, n)
        a = {"item_id": 1, "name": "빵", "npcs": [{"place": "리스본"}], "yields": {("consumable", 9): 2}}
        b = {"item_id": 3, "name": "과자", "npcs": [], "yields": {("consumable", 8): 1}}
        steps = collect_craft_steps([
            {"recipe": a, "count": 5, "tree": [flour(5), node("tradeGoods_30", 0), node("tradeGoods_31", 3, skip=True)]},
            {"recipe": b, "count": 2, "tree": [flour(2)]},
        ])
        self.assertEqual(steps[0]["name"], "밀가루")
        self.assertEqual(steps[0]["crafts"], 7)
        self.assertEqual(steps[0]["inputs"], {"tradeGoods_10": 7})
        top = next(s for s in steps if s["name"] == "빵")
        self.assertTrue(top["npc"])
        self.assertEqual(top["inputs"], {"tradeGoods_20": 5})
        self.assertEqual((top["output"], top["yield"]), ("consumable_9", 2))


if __name__ == "__main__":
    unittest.main()
