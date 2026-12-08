# 수치 붙은 링크(draft_item_schema.linked_amounts) 단위 테스트 — 원본에 수치가 빠진 경우 포함, DB 없이
import unittest
from unittest import mock

import draft_item_schema
import draft_person_schema
from draft_item_schema import linked_amounts
from schema_draft import Item


def equip(text, links):
    it = Item("equipment", 1, "장비")
    it.attrs["장비효과"] = (text, links)
    return it


def effect(iid, name):
    return {"category": "equippedEffect", "item_id": iid, "text": name}


class LinkedAmountsTest(unittest.TestCase):
    def test_value_after_link(self):
        it = equip("항해 속도 상승 8, 육지 이동속도 상승 3", [effect(1, "항해 속도 상승"), effect(2, "육지 이동속도 상승")])
        self.assertEqual([x["수치"] for x in linked_amounts(it, "장비효과", "equippedEffect", "효과", "수치")], [8, 3])

    def test_missing_value_keeps_link(self):
        # 보이저 재킷 (육지 이동속도) — 원본 사이트에도 수치가 없다
        it = equip("육지 이동속도 상승", [effect(707579, "육지 이동속도 상승")])
        self.assertEqual(linked_amounts(it, "장비효과", "equippedEffect", "효과", "수치"),
                         [{"효과": {"category": "equippedEffect", "item_id": 707579, "name": "육지 이동속도 상승"}, "수치": None}])

    def test_reverse_lists_put_missing_value_last(self):
        # 장비효과 → 장비, 스킬 → 장비 역방향 목록 정렬이 수치 None에서 깨지지 않고 뒤로 보낸다
        a = equip("육지 이동속도 상승", [effect(7, "육지 이동속도 상승")])
        a.attrs["스킬"] = ("종교학", [{"category": "skill", "item_id": 9, "text": "종교학"}])
        b = Item("equipment", 2, "가")
        b.attrs["장비효과"] = ("육지 이동속도 상승 3", [effect(7, "육지 이동속도 상승")])
        b.attrs["스킬"] = ("종교학 +3", [{"category": "skill", "item_id": 9, "text": "종교학"}])
        fake = lambda db, cats: {"equipment": {1: a, 2: b}}
        with mock.patch.object(draft_item_schema, "load_items", fake), mock.patch("schema_draft.load_items", fake), \
                mock.patch.dict(draft_item_schema.EFFECT_EQUIPS, clear=True), mock.patch.dict(draft_person_schema.SKILL_EQUIPS, clear=True):
            draft_item_schema.load_effect_equips(None)
            draft_person_schema.load_skill_equips(None)
            self.assertEqual([r["수치"] for r in draft_item_schema.EFFECT_EQUIPS[7]], [3, None])
            self.assertEqual([r["수치"] for r in draft_person_schema.SKILL_EQUIPS[9]], [3, None])


if __name__ == "__main__":
    unittest.main()
