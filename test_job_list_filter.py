# job_list_filter(직업 목록 필터)의 인자 해석·SQL 조건·주소 인자 단위 테스트 (DB 없음)
import json
import unittest

from werkzeug.datastructures import MultiDict

import job_list_filter as jlf


def text(composed) -> str:
    return composed.as_string(None)


class ParseTest(unittest.TestCase):
    def test_empty(self):
        f = jlf.parse(MultiDict())
        self.assertEqual(f, {"line": [], "levels": {}, "skills": []})
        cond, params = jlf.where(f)
        self.assertEqual(text(cond), "")
        self.assertEqual(params, [])

    def test_bad_values_ignored(self):
        f = jlf.parse(MultiDict([("adv_min", "abc"), ("total_max", " 20 "), ("skill", "x"), ("skill", "2275"), ("line", "")]))
        self.assertEqual(f, {"line": [], "levels": {"합계": (None, 20)}, "skills": [2275]})


class WhereTest(unittest.TestCase):
    def test_all(self):
        f = jlf.parse(MultiDict([("line", "모험"), ("line", "교역"), ("adv_min", "5"), ("total_max", "30"),
                                 ("skill", "2275"), ("skill", "2281")]))
        cond, params = jlf.where(f)
        need = "COALESCE((r.\"필요 레벨\" ->> '{}')::int, 0)"
        self.assertEqual(text(cond),
                         ' AND r."계열" = ANY(%s)'
                         f" AND {need.format('모험')} >= %s AND {need.format('합계')} <= %s"
                         ' AND r."우대 스킬" @> %s::jsonb')
        self.assertEqual(params[:3], [["모험", "교역"], 5, 30])
        # 고른 스킬을 모두 우대 — 배열 포함은 원소마다 포함이어야 참
        self.assertEqual(json.loads(params[3]), [{"대상": {"item_id": 2275}}, {"대상": {"item_id": 2281}}])


class QueryPairsTest(unittest.TestCase):
    def test_round_trip(self):
        pairs = [("line", "전투"), ("adv_min", "10"), ("adv_max", "20"), ("total_max", "5"), ("skill", "2275")]
        f = jlf.parse(MultiDict(pairs))
        self.assertEqual(jlf.query_pairs(f), pairs)
        self.assertEqual(jlf.parse(MultiDict(jlf.query_pairs(f))), f)


if __name__ == "__main__":
    unittest.main()
