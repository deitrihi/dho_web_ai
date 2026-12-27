# 목표 공략(goal_guide.py) 단위 테스트 — DB 없이 정제 레코드 모양의 가짜 데이터로 (plan-goal-guide.md)
import unittest

import goal_guide


def r(cat, iid, name):
    return {"category": cat, "item_id": iid, "name": name}


def cond_prereq(*targets, text=""):
    return {"종류": "선행 발견/퀘스트", "내용": text, "대상": list(targets)}


SK_RECOG, SK_BIO = r("skill", 1, "인식"), r("skill", 2, "생물학")

# 마카로니펭귄(애완동물) ← 권리서(소비품) ← 퀘스트 Q1 ← [발견물 D1 < 퀘스트 Q2] + 퀘스트 Q3 ← 발견물 D2(Q4 또는 지도 M1)
DATA = {
    ("pet", 1537812): {"name": "마카로니펭귄", "권리서": [r("consumable", 3334099, "마카로니펭귄 권리서")]},
    ("consumable", 3334099): {"name": "마카로니펭귄 권리서", "획득처": [
        {"종류": "퀘스트", "출처": [r("quest", 17677, "Q1")], "상세": {"목적지": "남극"}}]},
    ("quest", 17677): {"name": "Q1", "필요 스킬": [{"스킬": SK_RECOG, "레벨": 5}, {"스킬": SK_BIO, "레벨": 8}],
                       "필요 조건": [cond_prereq(r("discovery", 10, "D1"), r("quest", 20, "Q2"), r("city", 99, "리스본")),
                                    cond_prereq(r("quest", 30, "Q3")),
                                    {"종류": "명성", "내용": "모험 : 5,000", "대상": []}],
                       "의뢰 장소": [r("city", 99, "리스본")]},
    ("discovery", 10): {"name": "D1", "발견 방법 원문": "[퀘스트] Q2", "발견 방법 출처": [r("quest", 21, "Q2b"), r("quest", 20, "Q2")]},
    ("quest", 20): {"name": "Q2", "필요 스킬": [{"스킬": SK_RECOG, "레벨": 3}]},
    ("quest", 21): {"name": "Q2b"},
    ("quest", 30): {"name": "Q3", "필요 스킬": [{"스킬": SK_BIO, "레벨": 10}],
                    "필요 조건": [cond_prereq(r("discovery", 40, "D2"))]},
    ("discovery", 40): {"name": "D2", "발견 방법 출처": [r("quest", 50, "Q4"), r("treasureMap", 60, "M1")]},
    ("quest", 50): {"name": "Q4", "필요 조건": [cond_prereq(r("quest", 51, "Q5"))]},
    ("quest", 51): {"name": "Q5"},
    ("treasureMap", 60): {"name": "M1", "필요 스킬": [{"스킬": SK_RECOG, "레벨": 2}]},
}


def fetch(cat, iid):
    return DATA.get((cat, iid))


class GoalGuideTest(unittest.TestCase):
    def keys(self, plan):
        return [s["key"] for s in plan["steps"]]

    def test_chain_order_prereqs_first(self):
        plan = goal_guide.build(fetch, "pet:1537812")
        keys = self.keys(plan)
        self.assertEqual(keys[-1], "pet:1537812")
        pos = {k: i for i, k in enumerate(keys)}
        for s in plan["steps"]:
            for d in s["deps"]:
                self.assertLess(pos[d], pos[s["key"]], f"{d}가 {s['key']}보다 먼저")
        self.assertLess(pos["quest:17677"], pos["consumable:3334099"])

    def test_found_by_quest_in_same_row_is_discovery_hint(self):
        plan = goal_guide.build(fetch, "pet:1537812")
        steps = {s["key"]: s for s in plan["steps"]}
        # Q2는 D1을 찾는 퀘스트 — Q1의 직접 선행이 아니라 D1의 선행, D1은 원문 힌트대로 Q2(단계 수가 같은 Q2b보다 우선)
        self.assertNotIn("quest:20", steps["quest:17677"]["deps"])
        self.assertEqual(steps["discovery:10"]["chosen"], "quest:20")
        self.assertNotIn("quest:21", steps)
        self.assertNotIn("city:99", steps)

    def test_auto_pick_fewest_steps_and_user_pick(self):
        plan = goal_guide.build(fetch, "pet:1537812")
        steps = {s["key"]: s for s in plan["steps"]}
        self.assertEqual(steps["discovery:40"]["chosen"], "treasureMap:60")  # Q4는 Q5까지 2단계, 지도는 1단계
        self.assertEqual([o["key"] for o in steps["discovery:40"]["option_nodes"]], ["quest:50", "treasureMap:60"])
        plan = goal_guide.build(fetch, "pet:1537812", {"discovery:40": "quest:50"})
        keys = self.keys(plan)
        self.assertIn("quest:51", keys)
        self.assertNotIn("treasureMap:60", keys)

    def test_summary_max_skill_conds_and_ready(self):
        plan = goal_guide.build(fetch, "pet:1537812")
        sm = plan["summary"]
        levels = {s["name"]: (s["level"], s["step"]) for s in sm["skills"]}
        self.assertEqual(levels, {"생물학": (10, "Q3"), "인식": (5, "Q1")})
        self.assertEqual([(c["kind"], c["text"], c["steps"]) for c in sm["conds"]], [("명성", "모험 : 5,000", ["Q1"])])
        self.assertEqual({s["key"] for s in sm["ready"]}, {"quest:20", "treasureMap:60"})
        # Q3까지 끝냈다면 남은 건 Q2 → D1 → Q1 → 권리서 → 펭귄, 생물학은 Q1의 8
        done = {"treasureMap:60", "discovery:40", "quest:30"}
        sm = goal_guide.summarize(plan["steps"], done)
        self.assertEqual(sm["left"], sm["total"] - 3)
        self.assertEqual({s["name"]: s["level"] for s in sm["skills"]}, {"생물학": 8, "인식": 5})

    def test_acquisition_leaf_and_missing_and_cycle(self):
        data = {
            ("equipment", 1): {"name": "검", "획득처": [{"종류": "판매NPC", "출처": [r("city", 5, "리스본")], "상세": {"가격": "100"}}]},
            ("quest", 1): {"name": "A", "필요 조건": [cond_prereq(r("quest", 2, "B"))]},
            ("quest", 2): {"name": "B", "필요 조건": [cond_prereq(r("quest", 1, "A")), cond_prereq(r("discovery", 7, "없는 발견물"))]},
        }
        plan = goal_guide.build(lambda c, i: data.get((c, i)), "equipment:1")
        self.assertEqual(self.keys(plan), ["equipment:1#0", "equipment:1"])
        self.assertEqual(plan["steps"][0]["name"], "판매NPC · 리스본 · 가격 100")
        plan = goal_guide.build(lambda c, i: data.get((c, i)), "quest:1")
        self.assertEqual(self.keys(plan), ["discovery:7", "quest:2", "quest:1"])
        self.assertTrue(plan["steps"][0]["missing"])

    def test_reward_quest_and_dead_end_option(self):
        # 권리서 4색 중 노랑은 획득 정보 없음(막힘), 파랑은 획득 방법 표 없이 퀘스트 보상으로만 — 파랑을 골라야 한다
        data = {
            ("pet", 1): {"name": "펭귄", "권리서": [r("consumable", 11, "노랑"), r("consumable", 12, "파랑")]},
            ("consumable", 11): {"name": "노랑", "획득처": None},
            ("consumable", 12): {"name": "파랑", "획득처": None},
            ("quest", 17677): {"name": "Q", "보상 아이템": [{"아이템": r("consumable", 12, "파랑"), "수량": 1}]},
        }
        rewards = {("consumable", 12): [r("quest", 17677, "Q")]}
        plan = goal_guide.build(lambda c, i: data.get((c, i)), "pet:1", rewarders=lambda c, i: rewards.get((c, i), []))
        self.assertEqual(self.keys(plan), ["quest:17677", "consumable:12", "pet:1"])
        steps = {s["key"]: s for s in plan["steps"]}
        self.assertEqual(steps["consumable:12"]["kind"], "아이템")
        # 노랑을 직접 고르면 막힌 단계로 안내
        plan = goal_guide.build(lambda c, i: data.get((c, i)), "pet:1", {"pet:1": "consumable:11"},
                                lambda c, i: rewards.get((c, i), []))
        self.assertEqual(plan["steps"][0]["note"], "획득 방법 정보가 없습니다")

    def test_prepare_item_recipe_and_book(self):
        # 면허장 ← 퀘스트 Q(프프란 100 준비) ← 프프란 ← 레시피(조리 12) ← 레시피 책 ← 퀘스트 B(보상)
        data = {
            ("certificate", 1): {"name": "면허장", "획득처": [{"종류": "퀘스트", "출처": [r("quest", 10, "Q")], "상세": {}}]},
            ("quest", 10): {"name": "Q", "준비 아이템": [{"아이템": r("consumable", 20, "프프란"), "수량": 100}]},
            ("consumable", 20): {"name": "프프란", "획득처": [
                {"종류": "레시피 생산", "출처": [r("recipe", 30, "프프란 레시피")], "상세": {"스킬": "조리 12"}}]},
            ("recipe", 30): {"name": "프프란 레시피", "레시피 책": 40, "필요 스킬": [{"스킬": r("skill", 3, "조리"), "레벨": 12}],
                             "재료": [{"아이템": r("tradeGoods", 50, "밀가루"), "수량": 2}]},
            ("recipeBook", 40): {"name": "요리책", "획득처": [{"종류": "퀘스트", "출처": [r("quest", 60, "B")], "상세": {}}]},
            ("quest", 60): {"name": "B"},
        }
        plan = goal_guide.build(lambda c, i: data.get((c, i)), "certificate:1")
        self.assertEqual(self.keys(plan), ["quest:60", "recipeBook:40", "recipe:30", "consumable:20", "quest:10", "certificate:1"])
        steps = {s["key"]: s for s in plan["steps"]}
        self.assertEqual(steps["consumable:20"]["amount"], 100)
        self.assertEqual(steps["recipe:30"]["kind"], "레시피")
        self.assertEqual(steps["recipe:30"]["makes"], {"key": "consumable:20", "name": "프프란", "amount": 100})
        self.assertEqual(steps["recipe:30"]["note"], "재료(1회) 밀가루 2")
        self.assertEqual(steps["recipeBook:40"]["kind"], "레시피 책")
        self.assertNotIn("tradeGoods:50", self.keys(plan))  # 재료는 단계로 펼치지 않는다(생산 계획 페이지 몫)
        self.assertEqual({s["name"]: s["level"] for s in plan["summary"]["skills"]}, {"조리": 12})

    def test_job_letter_levels_and_cost(self):
        data = {
            ("job", 1): {"name": "파티쉐", "추천장": 2, "필요 레벨": {"합계": 116, "교역": 48}, "전직 비용": 240000},
            ("certificate", 2): {"name": "면허장", "획득처": [{"종류": "퀘스트", "출처": [r("quest", 3, "Q")], "상세": {}}]},
            ("quest", 3): {"name": "Q"},
        }
        plan = goal_guide.build(lambda c, i: data.get((c, i)), "job:1")
        self.assertEqual(self.keys(plan), ["quest:3", "certificate:2", "job:1"])
        steps = {s["key"]: s for s in plan["steps"]}
        self.assertEqual(steps["job:1"]["kind"], "직업")
        self.assertEqual(steps["certificate:2"]["kind"], "추천장")
        self.assertEqual(steps["job:1"]["conds"], [{"kind": "레벨", "text": "교역 48, 합계 116"},
                                                   {"kind": "전직 비용", "text": "240,000 두캇"}])

    def test_chain_prereq_quest_followed(self):
        # 연속 퀘스트 앞 단계('선행 퀘스트')도 선행으로 따라간다 — 앞의 앞 단계까지 순서대로
        data = {
            ("quest", 3): {"name": "Q3", "필요 조건": [{"종류": "선행 퀘스트", "내용": "Q2", "대상": [r("quest", 2, "Q2")]}]},
            ("quest", 2): {"name": "Q2", "필요 조건": [{"종류": "선행 퀘스트", "내용": "Q1", "대상": [r("quest", 1, "Q1")]}]},
            ("quest", 1): {"name": "Q1"},
        }
        plan = goal_guide.build(lambda c, i: data.get((c, i)), "quest:3")
        self.assertEqual(self.keys(plan), ["quest:1", "quest:2", "quest:3"])
        self.assertEqual({s["key"]: s["conds"] for s in plan["steps"]}["quest:3"], [])

    def test_plan_many_order_merge_alone_and_prep_sum(self):
        # 할 일 계획(plan-todo-plan.md) — 담은 순서대로, 겹치는 선행은 한 번, 선행 끈 목표는 그 항목만, 준비 수량은 더한다
        data = {
            ("quest", 1): {"name": "A", "준비 아이템": [{"아이템": r("consumable", 9, "닻"), "수량": 3}],
                           "필요 조건": [{"종류": "선행 퀘스트", "내용": "S", "대상": [r("quest", 5, "S")]}]},
            ("quest", 2): {"name": "B", "준비 아이템": [{"아이템": r("consumable", 9, "닻"), "수량": 2}],
                           "필요 조건": [{"종류": "선행 퀘스트", "내용": "S", "대상": [r("quest", 5, "S")]}]},
            ("quest", 3): {"name": "C", "필요 조건": [{"종류": "선행 퀘스트", "내용": "T", "대상": [r("quest", 6, "T")]}]},
            ("quest", 5): {"name": "S"},
            ("quest", 6): {"name": "T"},
            ("consumable", 9): {"name": "닻", "획득처": [{"종류": "판매NPC", "출처": [r("npc", 1, "도구점")], "상세": {}}]},
        }
        planner = goal_guide.Planner(lambda c, i: data.get((c, i)))
        out = planner.plan_many([{"key": "quest:2"}, {"key": "quest:1"}, {"key": "quest:3", "with_prereq": False}])
        self.assertEqual(self.keys(out), ["quest:5", "consumable:9#0", "consumable:9", "quest:2", "quest:1", "quest:3"])
        steps = {s["key"]: s for s in out["steps"]}
        self.assertEqual(steps["consumable:9"]["prep"], 5)  # 두 퀘스트의 준비 수량 3 + 2
        self.assertEqual(steps["quest:3"]["deps"], [])  # 선행을 끄면 T는 담지 않는다
        self.assertNotIn("quest:6", steps)
        self.assertEqual([k for k, s in steps.items() if s["target"]], ["quest:2", "quest:1", "quest:3"])
        self.assertIsNone(steps["quest:5"]["prep"])
        # 목표 공략(build)은 그대로 — 준비 수량은 가장 큰 값
        self.assertEqual({s["key"]: s["amount"] for s in planner.plan("quest:1")["steps"]}["consumable:9"], 3)

    def test_city_is_a_place(self):
        step = goal_guide.Planner(lambda c, i: {"name": "리스본"}).plan_many([{"key": "city:1"}])["steps"][0]
        self.assertEqual((step["kind"], step["name"], step["note"], step["deps"]), ("도시", "리스본", None, []))


if __name__ == "__main__":
    unittest.main()
