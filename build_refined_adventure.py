#!/usr/bin/env python3
# 확정된 모험 그룹 정제 규칙으로 로컬 Postgres `refined` 스키마에 모험 그룹 정제 테이블과 보물지도 획득처를 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python build_refined_adventure.py

원본 계층은 읽기만 한다. 규칙 정의는 draft_adventure_schema.py(보고서와 같은 코드)를 그대로 쓰고, 보물지도 획득처는
아이템·선박 그룹과 같은 refined.item_acquisitions에 모험 그룹 카테고리 행만 바꿔 넣는다.
퀘스트 공략 동선(quest_route.py)은 refined.quest_route에 따로 넣는다(quest 테이블 칸이 아님 — context-notes-quest-route.md).
"""
from psycopg.types.json import Jsonb

from build_refined_item import ACQ_FIELD, write_acquisitions
from draft_adventure_schema import GROUP, SCHEMA, prepare, refs_of
from pg_conn import connect
from quest_route import parse_route
from refined_db import write_group
from schema_draft import group_categories, load_items


def write_quest_routes(db, quests) -> None:
    """퀘스트 공략 → 정류지 목록. 번호 단계가 없는 자유 서술 공략은 행을 넣지 않는다.
    공략 글은 웹앱 수정본이 반영된 refined.quest 값(plan-quest-route-images.md), 장소 링크는 크롤링 원본."""
    texts = {r[0]: r[1] for r in db.execute('SELECT item_id, "공략" FROM refined.quest')}
    db.execute("DROP TABLE IF EXISTS refined.quest_route")
    db.execute("CREATE TABLE refined.quest_route (item_id INTEGER PRIMARY KEY, stops JSONB NOT NULL)")
    rows = [(it.item_id, Jsonb(stops)) for it in quests.values()
            if (stops := parse_route(texts.get(it.item_id), it.links("공략"), refs_of(it, "의뢰 장소", {"city"})))]
    with db.cursor() as cur:
        cur.executemany("INSERT INTO refined.quest_route VALUES (%s, %s)", rows)
    print(f"퀘스트 공략 동선 {len(rows):,}건")


def main() -> None:
    db = connect()
    prepare(db)  # 레시피 생산 보완 + 퀘스트 난이도(다른 페이지 참조)
    items = load_items(db, [s for s, _ in group_categories(db, GROUP)])
    acq_categories = [s for s, (fields, _) in SCHEMA.items() if any(f.name == ACQ_FIELD for f in fields)]
    schema = {slug: ([f for f in fields if f.name != ACQ_FIELD], rels) for slug, (fields, rels) in SCHEMA.items()}
    print(f"{GROUP} 그룹 정제 테이블 적재 (refined 스키마)")
    write_group(db, GROUP, schema, items)
    write_acquisitions(db, items, acq_categories)
    write_quest_routes(db, items["quest"])
    db.commit()
    print("완료")


if __name__ == "__main__":
    main()
