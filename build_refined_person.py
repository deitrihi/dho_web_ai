#!/usr/bin/env python3
# 확정된 인물·스킬 그룹 정제 규칙으로 로컬 Postgres `refined` 스키마에 인물·스킬 그룹 정제 테이블을 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python build_refined_person.py

원본 계층은 읽기만 한다. 규칙 정의는 draft_person_schema.py(보고서와 같은 코드)를 그대로 쓴다.
"""
from draft_person_schema import GROUP, SCHEMA, load_skill_equips
from pg_conn import connect
from refined_db import write_group
from schema_draft import group_categories, load_items


def main() -> None:
    db = connect()
    load_skill_equips(db)  # 스킬별 보너스 장비(장비 쪽에서 역방향)
    items = load_items(db, [s for s, _ in group_categories(db, GROUP)])
    print(f"{GROUP} 그룹 정제 테이블 적재 (refined 스키마)")
    write_group(db, GROUP, SCHEMA, items)
    db.commit()
    print("완료")


if __name__ == "__main__":
    main()
