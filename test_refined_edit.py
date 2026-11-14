# 정제 값 ↔ 수정 화면 글자 변환(refined_edit)의 왕복 테스트 — 실제 정제 데이터로 '글자로 바꿨다 되돌려도 같은 값'인지 (DATABASE_URL의 Postgres 필요)
import json
import os
import re
import unittest

import psycopg
from psycopg import sql

import refined_edit as re_

DATABASE_URL = os.environ.get("DATABASE_URL")
SAMPLE_ROWS = 100  # 칸마다 표본 수(전체로 돌리면 70초 — 진단은 전체로 따로)


def make_resolver(db):
    """테스트용 이름 → 참조: 지금 값의 참조를 먼저, 없으면 items_core에서 이름으로."""
    def resolve(text, cats, known):
        m = re.fullmatch(r"(.*)#(\d+)", text)
        if m:
            rows = db.execute("SELECT category, item_id, name FROM items_core WHERE item_id = %s AND category = ANY(%s)",
                              (int(m.group(2)), cats)).fetchall()
        else:
            rows = db.execute("SELECT category, item_id, name FROM items_core WHERE name = %s AND category = ANY(%s)",
                              (text, cats)).fetchall()
        name = text
        if len(rows) != 1:
            raise re_.EditError(f"이름 '{name}' 찾기 실패 ({len(rows)}건)")
        return {"category": rows[0][0], "item_id": rows[0][1], "name": rows[0][2]}
    return resolve


@unittest.skipUnless(DATABASE_URL, "DATABASE_URL 필요")
class RefinedEditRoundTrip(unittest.TestCase):
    def test_all_categories_round_trip(self):
        db = psycopg.connect(DATABASE_URL)
        if not db.execute("SELECT to_regclass('refined.fields')").fetchone()[0]:
            self.skipTest("refined 스키마 없음")
        resolve = make_resolver(db)
        names = {(c, i): n for c, i, n in db.execute("SELECT category, item_id, name FROM items_core")}
        dups = re_.name_counts((c, n) for (c, _), n in names.items())
        failures, checked = [], 0
        fields = db.execute("SELECT category, name, type, column_type FROM refined.fields ORDER BY category, position").fetchall()
        for category, name, ftype, ctype in fields:
            col = sql.Identifier(name)
            values = [v for (v,) in db.execute(
                sql.SQL("SELECT {} FROM {} WHERE {} IS NOT NULL LIMIT {}").format(
                    col, sql.Identifier("refined", category), col, sql.Literal(SAMPLE_ROWS * 4)))]
            spec = re_.field_kind({"type": ftype, "column_type": ctype}, values)
            for v in values[:SAMPLE_ROWS]:
                checked += 1
                text = re_.encode(v, spec, names, dups=dups)
                try:
                    back = re_.decode(text, spec, resolve, v)
                except re_.EditError as e:
                    failures.append(f"{category}.{name} [{spec['kind']}] 오류 {e}: {text[:80]!r}")
                    continue
                if re_.canonical(back, spec) != re_.canonical(v, spec):
                    failures.append(f"{category}.{name} [{spec['kind']}] 다름: {json.dumps(v, ensure_ascii=False)[:120]} → {text[:80]!r}")
        db.close()
        self.assertEqual(failures[:15], [], f"{len(failures)}/{checked} 실패")


if __name__ == "__main__":
    unittest.main()
