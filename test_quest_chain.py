# 연속 퀘스트 원문 → 순서 목록·바로 앞 단계 선행 퀘스트(draft_adventure_schema) 단위 테스트 — DB 없이 (plan-quest-chain.md)
import unittest

import draft_adventure_schema as d
from schema_draft import Item


def quest(item_id, name, chain_text, links, need_rows=None):
    it = Item("quest", item_id, name)
    it.attrs["연속 퀘스트"] = (chain_text, links)
    if need_rows:
        it.tables["필요"].append((["종류", "내용"], need_rows))
    return it


def link(cat, iid, text):
    return {"category": cat, "item_id": iid, "text": text}


TWO = "상인 | 선배의 가르침 ( 8 주조 11, 영어 1) - 런던\n상인 | 전하고 싶은 것 ( 8 주조 13, 영어 1) - 런던"
TWO_LINKS = [link("quest", 16200, "선배의 가르침"), link("skill", 2318, "주조"), link("city", 11609, "런던")]


class QuestChainTest(unittest.TestCase):
    def test_order_includes_self_and_prev_row(self):
        it = quest(16298, "전하고 싶은 것", TWO, TWO_LINKS)
        self.assertEqual([s["item_id"] for s in d.chain_slots(it)], [16200, 16298])
        self.assertEqual(d.quest_needs(it), [{"종류": "선행 퀘스트", "내용": "선배의 가르침",
                                             "대상": [{"category": "quest", "item_id": 16200, "name": "선배의 가르침"}]}])

    def test_first_step_has_no_prev(self):
        text = "상인 | 선배의 가르침 ( 8 주조 11) - 런던\n상인 | 전하고 싶은 것 ( 8 주조 13) - 런던"
        it = quest(16200, "선배의 가르침", text, [link("quest", 16298, "전하고 싶은 것")])
        self.assertEqual([s["item_id"] for s in d.chain_slots(it)], [16200, 16298])
        self.assertIsNone(d.quest_needs(it))

    def test_same_names_use_unlinked_line(self):
        # 같은 이름 퀘스트 3개 — 자기 줄은 이름이 아니라 링크 없는 줄
        text = "모험 | 강탈 ( 3 ) - 리스본\n모험 | 의심스러운 해도 ( 4 ) - 리스본\n모험 | 의심스러운 해도 ( 4 ) - 리스본"
        it = quest(2, "의심스러운 해도 (두번째)", text, [link("quest", 9, "강탈"), link("quest", 1, "의심스러운 해도")])
        self.assertEqual([s["item_id"] for s in d.chain_slots(it)], [9, 1, 2])
        self.assertEqual(d.chain_prev(it)["item_id"], 1)

    def test_skip_chain_and_existing_prereq(self):
        text = "공통 | 위험해역에 대해서 ( 1 ) - 피사\n모험 | 항해자 양성학교 모험과정졸업시험 ( 7 ) - 제노바"
        it = quest(5, "항해자 양성학교 모험과정졸업시험", text, [link("quest", 4, "위험해역에 대해서")])
        self.assertIsNone(d.chain_prev(it))
        text = "해양 | 대해전이란 ( 1 ) - 피사\n해양 | 항해자 양성학교 해군과정 졸업시험 ( 3 ) - 피사"
        it = quest(6, "항해자 양성학교 해군과정 졸업시험", text, [link("quest", 7, "대해전이란")])
        self.assertIsNone(d.chain_prev(it))
        # 앞 단계가 이미 선행 발견/퀘스트에 있으면 선행 퀘스트를 또 넣지 않는다
        need = [[{"text": "선행 발견/퀘스트"}, {"text": "[퀘스트] 상인 | 선배의 가르침", "links": [TWO_LINKS[0]]}]]
        it = quest(16298, "전하고 싶은 것", TWO, TWO_LINKS, need)
        self.assertEqual([c["종류"] for c in d.quest_needs(it)], ["선행 발견/퀘스트"])


if __name__ == "__main__":
    unittest.main()
