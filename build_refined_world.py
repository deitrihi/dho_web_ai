#!/usr/bin/env python3
# 확정된 세계 그룹 정제 규칙으로 로컬 Postgres `refined` 스키마에 세계 그룹 정제 테이블을 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python build_refined_world.py

원본 계층은 읽기만 한다. 규칙 정의는 draft_world_schema.py(보고서와 같은 코드)를 그대로 쓴다.
세계 그룹 11개 카테고리 테이블 + 도시 교역품 판매(판매NPC 목록 ∪ 도시 판매 표) refined.city_trade_sales.
"""
from psycopg.types.json import Jsonb

from draft_world_schema import GROUP, SCHEMA, TRADE_SELLER_ROLE, load_nations, merge_trade_sales
from pg_conn import connect
from refined_db import write_group
from schema_draft import group_categories, load_items


def write_trade_sales(db, items) -> None:
    rows, fails = merge_trade_sales(items)
    db.execute("DROP TABLE IF EXISTS refined.city_trade_sales")
    db.execute(
        'CREATE TABLE refined.city_trade_sales ('
        '"도시" INTEGER NOT NULL, "교역품" INTEGER NOT NULL, "교역품 이름" TEXT, "판매자 역할" TEXT NOT NULL, '
        '"판매자" TEXT, "가격" INTEGER, "구매 조건" JSONB, "시대" JSONB, "출처" TEXT[] NOT NULL, '
        '"가격 충돌" BOOLEAN NOT NULL, PRIMARY KEY ("도시", "교역품"))'
    )
    with db.cursor() as cur:
        cur.executemany(
            "INSERT INTO refined.city_trade_sales VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            [
                (
                    r["도시"], r["품목 id"], r["품목"], TRADE_SELLER_ROLE, r["판매자"], r["가격"],
                    # 발전도/투자/공헌도는 구매 조건 — 정수 또는 '필요'(수치 없이 조건만), 없는 건 뺀다
                    Jsonb({k: r[k] for k in ("발전도", "투자", "공헌도") if r[k] is not None}) if any(
                        r[k] is not None for k in ("발전도", "투자", "공헌도")) else None,
                    Jsonb(r["시대"]) if r["시대"] else None,
                    sorted(r["출처"]), r["가격 충돌"],
                )
                for r in rows
            ],
        )
    print(f"  교역품 판매 (city_trade_sales): {len(rows):,}행, 도시 {len({r['도시'] for r in rows})}곳, "
          f"가격 없음 {sum(1 for r in rows if r['가격'] is None)}, 파싱 실패 {len(fails)}")


def main() -> None:
    db = connect()
    load_nations(db)
    slugs = [s for s, _ in group_categories(db, GROUP)]
    items = load_items(db, slugs + ["sellerNpc"])
    print(f"{GROUP} 그룹 정제 테이블 적재 (refined 스키마)")
    write_group(db, GROUP, SCHEMA, items)
    write_trade_sales(db, items)
    db.commit()
    print("완료")


if __name__ == "__main__":
    main()
