#!/usr/bin/env python3
# 이미 저장된 선박 "선박 스킬" 표의 한 칸 밀린 머리글을 바로잡는 일회성 스크립트(plan-ship-skill-headers.md)
"""raw_tables에서 category='ship', label='선박 스킬'이고 머리글이 밀린 형태(돛…c5)인 행만
build_structured_db.fix_shifted_headers로 고친다. 이미 고친 행은 건드리지 않아 여러 번 돌려도 안전하다.

    python fix_ship_skill_headers.py            # 고칠 행 수만 보고(바꾸지 않음)
    python fix_ship_skill_headers.py --apply    # 실제로 고침

고친 뒤에는 파생 데이터를 다시 만든다(materialize_generic.py, build_wikijs_pages.py --categories ship,
build_wiki_chunks.py, build_embeddings.py)."""
import json
import sys

from build_structured_db import fix_shifted_headers
from pg_conn import connect


def main() -> None:
    apply = "--apply" in sys.argv[1:]
    with connect() as conn:
        rows = conn.execute(
            "SELECT category, item_id, label, position, headers_json FROM raw_tables "
            "WHERE category = 'ship' AND label = '선박 스킬'"
        ).fetchall()
        changed = 0
        for category, item_id, label, position, headers_json in rows:
            headers = json.loads(headers_json)
            fixed = fix_shifted_headers(label, headers)
            if fixed == headers:
                continue
            changed += 1
            if apply:
                conn.execute(
                    "UPDATE raw_tables SET headers_json = %s "
                    "WHERE category = %s AND item_id = %s AND label = %s AND position = %s",
                    (json.dumps(fixed, ensure_ascii=False), category, item_id, label, position),
                )
        if apply:
            conn.commit()
    print(f"선박 스킬 표 {len(rows)}개 중 {changed}개 {'고침' if apply else '고칠 대상(--apply로 실행)'}")


if __name__ == "__main__":
    main()
