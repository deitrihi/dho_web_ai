# ship_list_filter(선박 목록 필터)의 인자 해석·SQL 조건·주소 인자 단위 테스트 (DB 없음)
import unittest

from werkzeug.datastructures import MultiDict

import ship_list_filter as slf


def text(composed) -> str:
    return composed.as_string(None)


class ParseTest(unittest.TestCase):
    def test_empty(self):
        f = slf.parse(MultiDict())
        self.assertEqual(f, {"use": [], "size": [], "drive": [], "levels": {}, "skills": [], "and": False, "beech": False})
        cond, params = slf.where(f)
        self.assertEqual(text(cond), "")
        self.assertEqual(params, [])

    def test_bad_level_ignored(self):
        f = slf.parse(MultiDict([("adv_min", "abc"), ("trade_min", " 20 "), ("battle_min", ""), ("battle_max", "30")]))
        self.assertEqual(f["levels"], {"교역": (20, None), "전투": (None, 30)})


class WhereTest(unittest.TestCase):
    SKILL = (' AND EXISTS (SELECT 1 FROM jsonb_array_elements(r."선박 스킬") e '
             "WHERE (e->'스킬'->>'item_id')::int = ANY(%s))")

    def test_choices_and_levels(self):
        f = slf.parse(MultiDict([("use", "모험용"), ("use", "교역용"), ("size", "대형2"),
                                 ("adv_max", "30"), ("battle_min", "40"), ("trade_min", "5"), ("trade_max", "10")]))
        cond, params = slf.where(f)
        need = "COALESCE((r.\"필요 레벨\" ->> '{}')::int, 0)"
        self.assertEqual(text(cond),
                         ' AND "r"."용도" = ANY(%s) AND "r"."선박 크기" = ANY(%s)'
                         f" AND {need.format('모험')} <= %s"
                         f" AND {need.format('교역')} >= %s AND {need.format('교역')} <= %s"
                         f" AND {need.format('전투')} >= %s")
        self.assertEqual(params, [["모험용", "교역용"], ["대형2"], 30, 5, 10, 40])

    def test_skills_or(self):
        # 두 기술이 필요한 스킬은 두 줄에서 같은 값이 넘어온다
        f = slf.parse(MultiDict([("skill", "3"), ("skill", "4"), ("skill", "3"), ("skill", "abc")]))
        cond, params = slf.where(f)
        self.assertEqual(text(cond), self.SKILL)
        self.assertEqual(params, [[3, 4]])

    def test_skills_and(self):
        f = slf.parse(MultiDict([("skill", "3"), ("skill", "4"), ("and", "1")]))
        cond, params = slf.where(f)
        self.assertEqual(text(cond), self.SKILL * 2)
        self.assertEqual(params, [[3], [4]])

    def test_and_without_skills(self):
        self.assertEqual(slf.where(slf.parse(MultiDict([("and", "1")])))[1], [])

    def test_beech_expr(self):
        # 매개변수 쿼리라 '%'는 '%%'로 들어간다
        self.assertEqual(text(slf.beech_expr("세로돛")),
                         'COALESCE(ROUND("r"."세로돛" * 100.0 / NULLIF("m"."세로돛(%%)", 0))::int, "r"."세로돛")')


class QueryPairsTest(unittest.TestCase):
    def test_round_trip(self):
        pairs = [("use", "전투용"), ("drive", "갤리"), ("adv_min", "10"), ("adv_max", "20"), ("trade_max", "5"),
                 ("skill", "3"), ("skill", "4"), ("and", "1"), ("beech", "1")]
        f = slf.parse(MultiDict(pairs))
        self.assertEqual(slf.query_pairs(f), pairs)
        self.assertEqual(slf.parse(MultiDict(slf.query_pairs(f))), f)


if __name__ == "__main__":
    unittest.main()
