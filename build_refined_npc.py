#!/usr/bin/env python3
# 확정된 NPC 그룹 정제 규칙으로 로컬 Postgres `refined` 스키마에 NPC 그룹 정제 테이블과 상인 판매 목록을 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python build_refined_npc.py

원본 계층은 읽기만 한다. 규칙 정의는 draft_npc_schema.py(보고서와 같은 코드)를 그대로 쓴다.
NPC 그룹 5개 카테고리 테이블 + 판매NPC 판매 품목 전체(교역품 외 포함, 거래 수단별) refined.npc_sales.
"""
from psycopg.types.json import Jsonb

from draft_npc_schema import GROUP, SCHEMA, load_ganador_stages, sale_items
from pg_conn import connect
from refined_db import write_group
from schema_draft import group_categories, load_items

CONDITIONS = ("발전도", "투자", "공헌도")


def write_sales(db, items) -> None:
    rows, fails = sale_items(items)
    db.execute("DROP TABLE IF EXISTS refined.npc_sales")
    db.execute(
        'CREATE TABLE refined.npc_sales ('
        '"판매자" INTEGER NOT NULL, "순서" INTEGER NOT NULL, "판매자 이름" TEXT, "역할" TEXT NOT NULL, '
        '"소속 도시" INTEGER, "위치" JSONB, "거래 수단" TEXT NOT NULL, "분류" TEXT, '
        '"품목 카테고리" TEXT, "품목" INTEGER, "품목 이름" TEXT, "가격" INTEGER, "교환 대가" INTEGER, '
        '"수량" INTEGER, "그룹" INTEGER, "구매 조건" JSONB, "시대" JSONB, "중심 도시" BOOLEAN NOT NULL, '
        'PRIMARY KEY ("판매자", "순서"))'
    )
    db.execute('CREATE INDEX npc_sales_city ON refined.npc_sales ("소속 도시")')
    order: dict[int, int] = {}
    values = []
    for r in rows:
        n = order[r["판매자 id"]] = order.get(r["판매자 id"], -1) + 1
        good = r["품목"] or {}
        cond = {k: r[k] for k in CONDITIONS if r[k] is not None}
        values.append((
            r["판매자 id"], n, r["판매자"], r["역할"], (r["소속 도시"] or {}).get("item_id"),
            Jsonb(r["위치"]) if r["위치"] else None, r["거래 수단"], r["분류"] or None,
            good.get("category"), good.get("item_id"), good.get("text") or r["품목 원문"],
            r["가격"], r["교환 대가"], r["수량"], r["그룹"],
            Jsonb(cond) if cond else None, Jsonb(r["시대"]) if r["시대"] else None, r["중심 도시"],
        ))
    with db.cursor() as cur:
        cur.executemany("INSERT INTO refined.npc_sales VALUES (" + ", ".join(["%s"] * 18) + ")", values)
    print(f"  판매 품목 (npc_sales): {len(rows):,}행, 도시 소속 {sum(1 for r in rows if r['소속 도시']):,}행, "
          f"파싱 실패 {len(fails)}")


def main() -> None:
    db = connect()
    load_ganador_stages(db)
    slugs = [s for s, _ in group_categories(db, GROUP)]
    items = load_items(db, slugs)
    print(f"{GROUP} 그룹 정제 테이블 적재 (refined 스키마)")
    write_group(db, GROUP, SCHEMA, items)
    write_sales(db, items)
    db.commit()
    print("완료")


if __name__ == "__main__":
    main()
