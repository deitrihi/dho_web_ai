#!/usr/bin/env python3
# 확정된 아이템 그룹 정제 규칙으로 로컬 Postgres `refined` 스키마에 아이템 그룹 정제 테이블과 획득처 목록을 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python build_refined_item.py

원본 계층은 읽기만 한다. 규칙 정의는 draft_item_schema.py(보고서와 같은 코드)를 그대로 쓴다.
아이템 그룹 15개 카테고리 테이블 + 획득처 refined.item_acquisitions(카테고리 테이블에는 넣지 않고 행 단위로 따로).
'채집 구분'은 사용자가 나중에 채우는 값이라 다시 적재해도 같은 행(카테고리·항목·종류·출처·상세)이면 유지한다.
"""
import json

from psycopg.types.json import Jsonb

from draft_item_schema import ACQ_CATEGORIES, GROUP, SCHEMA, acquisition, prepare
from pg_conn import connect
from refined_db import write_group
from schema_draft import ParseError, group_categories, load_items

ACQ_FIELD = "획득처"


def row_key(category: str, item_id: int, kind: str, sources, detail) -> tuple:
    """사용자 입력(채집 구분)을 다시 붙일 때 쓰는 행 식별값 — 순서가 바뀌어도 같은 행을 찾는다."""
    return (category, item_id, kind, json.dumps(sources, ensure_ascii=False, sort_keys=True),
            json.dumps(detail, ensure_ascii=False, sort_keys=True))


def write_acquisitions(db, items, categories: list[str]) -> None:
    """획득처 행을 categories 것만 지우고 다시 넣는다(다른 그룹이 넣은 행은 그대로). 선박·모험 그룹도 쓴다."""
    db.execute(
        'CREATE TABLE IF NOT EXISTS refined.item_acquisitions ('
        'category TEXT NOT NULL, item_id INTEGER NOT NULL, "순서" INTEGER NOT NULL, "종류" TEXT NOT NULL, '
        '"출처" JSONB NOT NULL, "상세" JSONB NOT NULL, "원본 표에 없음" BOOLEAN NOT NULL, "채집 구분" TEXT, '
        'PRIMARY KEY (category, item_id, "순서"))'
    )
    kept = {
        row_key(c, i, k, s, d): v
        for c, i, k, s, d, v in db.execute(
            'SELECT category, item_id, "종류", "출처", "상세", "채집 구분" FROM refined.item_acquisitions '
            'WHERE "채집 구분" IS NOT NULL AND category = ANY(%s)', (categories,))
    }
    db.execute("DELETE FROM refined.item_acquisitions WHERE category = ANY(%s)", (categories,))
    values, fails, restored = [], 0, 0
    for slug in categories:
        for it in sorted(items[slug].values(), key=lambda x: x.item_id):
            try:
                rows = acquisition(it) or []
            except ParseError:
                fails += 1
                continue
            for n, r in enumerate(rows):
                choice = kept.get(row_key(slug, it.item_id, r["종류"], r["출처"], r["상세"]))
                restored += choice is not None
                values.append((slug, it.item_id, n, r["종류"], Jsonb(r["출처"]), Jsonb(r["상세"]),
                               bool(r.get("원본 표에 없음")), choice))
    with db.cursor() as cur:
        cur.executemany("INSERT INTO refined.item_acquisitions VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", values)
    print(f"  획득처 (item_acquisitions): {len(values):,}행, 파싱 실패 항목 {fails}, 채집 구분 유지 {restored}/{len(kept)}")


def main() -> None:
    db = connect()
    prepare(db)
    slugs = [s for s, _ in group_categories(db, GROUP)]
    items = load_items(db, slugs)
    # 획득처는 행 단위 테이블로 따로 두므로 카테고리 테이블 컬럼에서는 뺀다
    schema = {slug: ([f for f in fields if f.name != ACQ_FIELD], rels) for slug, (fields, rels) in SCHEMA.items()}
    print(f"{GROUP} 그룹 정제 테이블 적재 (refined 스키마)")
    write_group(db, GROUP, schema, items)
    write_acquisitions(db, items, ACQ_CATEGORIES)
    db.commit()
    print("완료")


if __name__ == "__main__":
    main()
