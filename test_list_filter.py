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
    {"name": "의뢰 장소", "type": "→city[]", "column_type": "jsonb"},
    {"name": "스킬 보너스", "type": "→skill×수치[]", "column_type": "jsonb"},
]


def text(composed) -> str:
    return composed.as_string(None)


class SpecTest(unittest.TestCase):
    def test_kinds_and_order(self):
        lf.FILTERS["_test"] = ["공격력", "분류", "소속 국가", "거래 불가", "시설", "획득처", "의뢰 장소", "스킬 보너스", "없는 칸"]
        try:
            spec = lf.specs("_test", FIELDS)
        finally:
            del lf.FILTERS["_test"]
        self.assertEqual([(s["name"], s["kind"], s["target"]) for s in spec],
                         [("공격력", "range", None), ("분류", "choice", None), ("소속 국가", "ref", "nation"),
                          ("거래 불가", "bool", None), ("시설", "tags", None),
                          ("의뢰 장소", "refs", "city"), ("스킬 보너스", "amounts", "skill")])  # 묶음 값·없는 칸은 빠짐

    def test_tuple_same_row(self):
        # 튜플로 묶은 칸은 같은 줄 번호, 없는 칸이 빠져도 줄 번호는 FILTERS 순서 그대로
        lf.FILTERS["_test"] = ["분류", ("공격력", "없는 칸"), ("거래 불가", "시설")]
        try:
            spec = lf.specs("_test", FIELDS)
        finally:
            del lf.FILTERS["_test"]
        self.assertEqual([(s["name"], s["row"]) for s in spec], [("분류", 0), ("공격력", 1), ("거래 불가", 2), ("시설", 2)])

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
        for category, entries in lf.FILTERS.items():
            self.assertIn(category, fields)
            names = [n for e in entries for n in (e if isinstance(e, tuple) else (e,))]
            self.assertEqual([s["name"] for s in lf.specs(category, fields[category])], names, category)


SPEC = [{"name": n, "kind": k, "target": t} for n, k, t in
        [("분류", "choice", None), ("소속 국가", "ref", "nation"), ("공격력", "range", None),
         ("거래 불가", "bool", None), ("시설", "tags", None), ("최대 속도 증가(%)", "range", None),
         ("의뢰 장소", "refs", "city"), ("스킬 보너스", "amounts", "skill")]]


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


    def test_refs_any_of(self):
        # 의뢰 장소처럼 참조 목록 칸은 고른 대상 중 하나라도 목록에 있으면 남긴다
        f = lf.parse(MultiDict([("의뢰 장소", "3"), ("의뢰 장소", "x"), ("의뢰 장소", "5")]), SPEC)
        self.assertEqual(f, {"의뢰 장소": [3, 5]})
        cond, params = lf.where(f, SPEC)
        self.assertEqual(text(cond), ' AND EXISTS (SELECT 1 FROM jsonb_array_elements("r"."의뢰 장소") e '
                                     "WHERE (e->>'item_id')::int = ANY(%s))")
        self.assertEqual(params, [[3, 5]])
        self.assertEqual(lf.query_pairs(f, SPEC), [("의뢰 장소", "3"), ("의뢰 장소", "5")])

    def test_amounts_any_of(self):
        # 스킬 보너스처럼 참조×수치 목록 칸은 고른 대상 중 하나라도 있는 항목
        f = lf.parse(MultiDict([("스킬 보너스", "11"), ("스킬 보너스", "y"), ("스킬 보너스", "12")]), SPEC)
        self.assertEqual(f, {"스킬 보너스": [11, 12]})
        cond, params = lf.where(f, SPEC)
        self.assertEqual(text(cond), ' AND EXISTS (SELECT 1 FROM jsonb_array_elements("r"."스킬 보너스") e '
                                     "CROSS JOIN jsonb_each(e) kv WHERE jsonb_typeof(kv.value) = 'object' "
                                     "AND (kv.value->>'item_id')::int = ANY(%s))")
        self.assertEqual(params, [[11, 12]])
        self.assertEqual(lf.query_pairs(f, SPEC), [("스킬 보너스", "11"), ("스킬 보너스", "12")])

    def test_and_all_of(self):
        # and=1이면 refs·amounts 칸은 고른 대상마다 조건 하나씩(모두 가진 항목), 다른 칸은 그대로
        f = lf.parse(MultiDict([("스킬 보너스", "11"), ("스킬 보너스", "12"), ("의뢰 장소", "3"), ("분류", "무기"),
                                ("분류", "방어구"), ("and", "1")]), SPEC)
        self.assertEqual(f, {"and": True, "분류": ["무기", "방어구"], "의뢰 장소": [3], "스킬 보너스": [11, 12]})
        cond, params = lf.where(f, SPEC)
        self.assertEqual(text(cond).count("EXISTS"), 3)
        self.assertEqual(params, [["무기", "방어구"], [3], [11], [12]])
        self.assertEqual(lf.query_pairs(f, SPEC)[-1], ("and", "1"))
        self.assertEqual(lf.parse(MultiDict(lf.query_pairs(f, SPEC)), SPEC), f)
        self.assertNotIn("and", lf.parse(MultiDict([("and", "0")]), SPEC))


class SkillPartTest(unittest.TestCase):
    # 퀘스트 '필요 스킬'을 나눈 액션·패시브 스킬 필터 — 조건은 필요 스킬 칸에, 선택지는 그 종류의 스킬만
    def setUp(self):
        self.spec = lf.specs("quest", [{"name": "필요 스킬", "type": "→skill×레벨[]", "column_type": "jsonb"}])

    def test_specs(self):
        self.assertEqual([(s["name"], s["kind"], s["target"], s["col"]) for s in self.spec],
                         [("액션 스킬", "amounts", "skill", "필요 스킬"), ("패시브 스킬", "amounts", "skill", "필요 스킬")])

    def test_where_and_pairs(self):
        f = lf.parse(MultiDict([("액션 스킬", "11"), ("액션 스킬", "12"), ("패시브 스킬", "13")]), self.spec)
        cond, params = lf.where(f, self.spec)
        self.assertEqual(text(cond).count('jsonb_array_elements("r"."필요 스킬")'), 2)
        self.assertEqual(params, [[11, 12], [13]])  # 같은 칸은 하나라도, 두 칸은 모두 만족
        self.assertEqual(lf.query_pairs(f, self.spec), [("액션 스킬", "11"), ("액션 스킬", "12"), ("패시브 스킬", "13")])

    def test_options_only_that_part(self):
        q = text(lf.options_query("quest", self.spec[1]))
        self.assertIn(lf.SKILL_PART_SQL + " = '패시브 스킬'", q)
        self.assertIn('jsonb_array_elements("필요 스킬")', q)


class AmountsOrderTest(unittest.TestCase):
    def test_sum_of_chosen(self):
        # 고른 스킬의 수치 합계로 정렬한다(고르지 않은 스킬의 수치는 더하지 않는다)
        q = text(lf.amounts_order("스킬 보너스", [11, 12]))
        self.assertIn("SUM((e->>'수치')::int)", q)
        self.assertIn('jsonb_array_elements("r"."스킬 보너스")', q)
        self.assertRegex(q, r"'item_id'\)::int = ANY\('\{11,12\}'")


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
        refs = q(SPEC[6])
        self.assertIn('jsonb_array_elements("의뢰 장소") e', refs)
        self.assertIn("e->>'category' = 'city'", refs)
        amounts = q(SPEC[7])
        self.assertIn("jsonb_each(e) kv", amounts)
        self.assertIn("kv.value->>'category' = 'skill'", amounts)
        self.assertIn('LEFT JOIN refined.skill s', amounts)
        self.assertIn('s."계열" AS grp', amounts)


if __name__ == "__main__":
    unittest.main()
