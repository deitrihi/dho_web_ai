# list_filter(나머지 목록 필터)의 칸 종류·인자 해석·SQL 조건·주소 인자 단위 테스트 (DB 없음)
import unittest

from werkzeug.datastructures import MultiDict

import list_filter as lf

FIELDS = [
    {"name": "분류", "type": "enum", "column_type": "text"},
    {"name": "소속 국가", "type": "→nation", "column_type": "integer"},
    {"name": "공격력", "type": "int", "column_type": "integer"},
    {"name": "거래 불가", "type": "bool", "column_type": "boolean"},
    {"name": "시설", "type": "text[]", "column_type": "text[]"},
    {"name": "획득처", "type": "획득처[]", "column_type": "jsonb"},
]


def text(composed) -> str:
    return composed.as_string(None)


class SpecTest(unittest.TestCase):
    def test_kinds_and_order(self):
        lf.FILTERS["_test"] = ["공격력", "분류", "소속 국가", "거래 불가", "시설", "획득처", "없는 칸"]
        try:
            spec = lf.specs("_test", FIELDS)
        finally:
            del lf.FILTERS["_test"]
        self.assertEqual([(s["name"], s["kind"], s["target"]) for s in spec],
                         [("공격력", "range", None), ("분류", "choice", None), ("소속 국가", "ref", "nation"),
                          ("거래 불가", "bool", None), ("시설", "tags", None)])  # 묶음 값·없는 칸은 빠짐

    def test_unknown_category(self):
        self.assertEqual(lf.specs("_none", FIELDS), [])

    def test_config_names_exist_in_schema(self):
        # FILTERS의 칸 이름이 정제 규칙(draft_*_schema)에 있고 필터 종류가 정해지는지 — 오타·규칙 변경 감지
        import importlib
        from refined_db import column_type
        fields = {}
        for mod in ("draft_world_schema", "draft_npc_schema", "draft_item_schema", "draft_ship_schema",
                    "draft_person_schema", "draft_adventure_schema"):
            for slug, (fs, _) in importlib.import_module(mod).SCHEMA.items():
                fields[slug] = [{"name": f.name, "type": f.type, "column_type": column_type(f)} for f in fs]
        for category, names in lf.FILTERS.items():
            self.assertIn(category, fields)
            self.assertEqual([s["name"] for s in lf.specs(category, fields[category])], names, category)


SPEC = [{"name": n, "kind": k, "target": t} for n, k, t in
        [("분류", "choice", None), ("소속 국가", "ref", "nation"), ("공격력", "range", None),
         ("거래 불가", "bool", None), ("시설", "tags", None), ("최대 속도 증가(%)", "range", None)]]


class ParseTest(unittest.TestCase):
    def test_empty(self):
        f = lf.parse(MultiDict(), SPEC)
        self.assertEqual(f, {})
        cond, params = lf.where(f, SPEC)
        self.assertEqual(text(cond), "")
        self.assertEqual(params, [])

    def test_bad_values_ignored(self):
        f = lf.parse(MultiDict([("분류", ""), ("소속 국가", "x"), ("소속 국가", "3"), ("공격력_min", "abc"),
                                ("공격력_max", " 20 "), ("거래 불가", ""), ("최대 속도 증가(%)_min", "--1")]), SPEC)
        self.assertEqual(f, {"소속 국가": [3], "공격력": (None, 20)})

    def test_bool_false_kept(self):
        self.assertEqual(lf.parse(MultiDict([("거래 불가", "0")]), SPEC), {"거래 불가": False})


class WhereTest(unittest.TestCase):
    def test_all(self):
        f = lf.parse(MultiDict([("분류", "무기"), ("분류", "방어구"), ("소속 국가", "7"), ("공격력_min", "-5"),
                                ("공격력_max", "30"), ("거래 불가", "1"), ("시설", "교회"), ("시설", "조선소"),
                                ("최대 속도 증가(%)_min", "10")]), SPEC)
        cond, params = lf.where(f, SPEC)
        self.assertEqual(text(cond),
                         ' AND "r"."분류" = ANY(%s) AND "r"."소속 국가" = ANY(%s)'
                         ' AND "r"."공격력" >= %s AND "r"."공격력" <= %s'
                         ' AND COALESCE("r"."거래 불가", false) = %s AND "r"."시설" @> %s::text[]'
                         ' AND "r"."최대 속도 증가(%%)" >= %s')
        self.assertEqual(params, [["무기", "방어구"], [7], -5, 30, True, ["교회", "조선소"], 10])


class QueryPairsTest(unittest.TestCase):
    def test_round_trip(self):
        pairs = [("분류", "무기"), ("소속 국가", "7"), ("공격력_min", "10"), ("거래 불가", "0"), ("시설", "교회"),
                 ("최대 속도 증가(%)_max", "40")]
        f = lf.parse(MultiDict(pairs), SPEC)
        self.assertEqual(lf.query_pairs(f, SPEC), pairs)
        self.assertEqual(lf.parse(MultiDict(lf.query_pairs(f, SPEC)), SPEC), f)


class OptionsQueryTest(unittest.TestCase):
    def test_kinds(self):
        q = lambda s: text(lf.options_query("city", s))
        self.assertIn('SELECT DISTINCT "분류" AS v', q(SPEC[0]))
        self.assertIn("ic.category = 'nation'", q(SPEC[1]))
        self.assertIn('unnest("시설")', q(SPEC[4]))
        self.assertIsNone(lf.options_query("city", SPEC[2]))


if __name__ == "__main__":
    unittest.main()
