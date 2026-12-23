# 선박스킬 '전용함 스킬' 표의 조선 랭크·건조증 정제 규칙(draft_ship_schema) 테스트, DB 없이
import unittest

from draft_ship_schema import SCHEMA
from schema_draft import Item, ParseError

FIELDS = {f.name: f.fn for f in SCHEMA["shipSkill"][0]}


def skill(headers, *cells):
    it = Item("shipSkill", 1, "내포격장갑")
    it.tables["전용함 스킬"].append((headers, [[{"text": c, "links": []} for c in cells]]))
    return it


class ExclusiveCostTest(unittest.TestCase):
    def test_rank_and_permits(self):
        it = skill(["조선 랭크", "전용함 건조증", "재료"], "1", "1 장", "철판 1, 수리도구 셋트 1")
        self.assertEqual((FIELDS["전용함 조선 랭크"](it), FIELDS["전용함 건조증"](it)), (1, 1))

    def test_missing_table_column_or_value(self):
        self.assertIsNone(FIELDS["전용함 건조증"](Item("shipSkill", 1, "구명정")))
        self.assertIsNone(FIELDS["전용함 조선 랭크"](skill(["전용함 건조증", "재료"], "2 장", "철판 1")))
        self.assertIsNone(FIELDS["전용함 건조증"](skill(["조선 랭크", "전용함 건조증"], "3", "")))

    def test_unknown_format_fails(self):
        with self.assertRaises(ParseError):
            FIELDS["전용함 건조증"](skill(["전용함 건조증"], "여러 장"))


if __name__ == "__main__":
    unittest.main()
