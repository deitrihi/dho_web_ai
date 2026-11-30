#!/usr/bin/env python3
# 확정된 그룹 정제 규칙(schema_draft의 Field/Relation)을 Postgres `refined` 스키마의 파생 테이블로 적재하는 공용 엔진
"""
원본 계층(items_core/raw_attrs/raw_tables)은 건드리지 않는다. 그룹을 다시 적재하면 그 그룹의 카테고리 테이블과
메타 행을 지우고 새로 만든다(원본에서 언제든 재생성 가능).

- refined."<slug>"     카테고리별 테이블: item_id, name + 기본 속성 컬럼
- refined.categories   적재된 카테고리(그룹, 한글 이름, 항목 수, 적재 시각)
- refined.fields       카테고리별 속성 정의(웹앱이 화면을 그릴 때 읽음)
- refined.relations    표에서 뽑은 관계 링크
"""
import re
from collections import Counter

from psycopg import sql
from psycopg.types.json import Jsonb

from schema_draft import Field, Item, ParseError, Relation, group_categories, ref, relation_links

SCHEMA = "refined"


def column_type(field: Field) -> str:
    """Field.type → Postgres 컬럼 타입. 단일 대상 참조(→region)는 item_id 정수, 복합 값은 jsonb."""
    t = field.type
    if t in ("int", "두캇"):
        return "integer"
    if t == "bool":
        return "boolean"
    if t in ("enum", "text"):
        return "text"
    if t == "text[]":
        return "text[]"
    if re.fullmatch(r"→\w+", t):
        return "integer"
    return "jsonb"


def to_db(value, coltype: str):
    if value is None:
        return None
    if coltype == "integer" and isinstance(value, dict):
        return value["item_id"]
    if coltype == "jsonb":
        return Jsonb(value)
    return value


def ensure_meta(db) -> None:
    db.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(SCHEMA)))
    db.execute(
        "CREATE TABLE IF NOT EXISTS refined.categories ("
        "category TEXT PRIMARY KEY, group_title TEXT NOT NULL, label TEXT NOT NULL, position INTEGER NOT NULL, "
        "item_count INTEGER NOT NULL, built_at TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS refined.fields ("
        "category TEXT NOT NULL, position INTEGER NOT NULL, name TEXT NOT NULL, type TEXT NOT NULL, "
        "column_type TEXT NOT NULL, source TEXT NOT NULL, rule TEXT NOT NULL, note TEXT NOT NULL, "
        "PRIMARY KEY (category, name))"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS refined.relations ("
        "category TEXT NOT NULL, item_id INTEGER NOT NULL, relation TEXT NOT NULL, position INTEGER NOT NULL, "
        "target_category TEXT, target_item_id INTEGER, target_name TEXT)"
    )
    db.execute("CREATE INDEX IF NOT EXISTS relations_item ON refined.relations (category, item_id)")
    # 웹앱에서 사용자가 고친 칸 — 재적재해도 지우지 않고, 원본에서 만든 값 위에 덮어쓴다(plan-refined-source.md)
    db.execute(
        "CREATE TABLE IF NOT EXISTS refined.overrides ("
        "category TEXT NOT NULL, item_id INTEGER NOT NULL, field TEXT NOT NULL, value JSONB, "
        "updated_by TEXT, updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), PRIMARY KEY (category, item_id, field))"
    )


def param_ident(name: str) -> sql.Identifier:
    """매개변수(%s)를 쓰는 쿼리 안의 칸 이름 — '최대 속도 증가(%)'의 '%'를 '%%'로(psycopg가 자리표시자로 읽지 않게)."""
    return sql.Identifier(name.replace("%", "%%"))


def apply_overrides(db, slug: str, types: dict[str, str]) -> int:
    """카테고리 테이블에 사용자 수정 칸을 덮어쓴다. types: 칸 이름 → 컬럼 타입. 반환: 덮어쓴 칸 수."""
    n = 0
    for item_id, field, value in db.execute(
        "SELECT item_id, field, value FROM refined.overrides WHERE category = %s", (slug,)
    ).fetchall():
        if field not in types:
            continue  # 규칙이 바뀌어 없어진 칸은 건너뛴다(기록은 남김)
        cur = db.execute(
            sql.SQL("UPDATE {} SET {} = %s WHERE item_id = %s").format(sql.Identifier(SCHEMA, slug), param_ident(field)),
            (to_db(value, types[field]), item_id),
        )
        n += cur.rowcount
    return n


def write_category(db, slug: str, fields: list[Field], relations: list[Relation], items: list[Item]) -> tuple[Counter, int]:
    """카테고리 테이블을 새로 만들고 채운 뒤 사용자 수정 칸을 덮어쓴다. 반환: (속성별 파싱 실패 수, 덮어쓴 칸 수)."""
    table = sql.Identifier(SCHEMA, slug)
    types = [column_type(f) for f in fields]
    db.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(table))
    db.execute(sql.SQL("CREATE TABLE {} ({})").format(table, sql.SQL(", ").join(
        [sql.SQL("item_id INTEGER PRIMARY KEY"), sql.SQL("name TEXT")]
        + [sql.SQL("{} {}").format(sql.Identifier(f.name), sql.SQL(t)) for f, t in zip(fields, types)]
    )))
    fails: Counter = Counter()
    rows = []
    for it in items:
        values = []
        for f, t in zip(fields, types):
            try:
                v = f.fn(it)
            except ParseError:
                fails[f.name] += 1
                v = None
            values.append(to_db(v, t))
        rows.append((it.item_id, it.name, *values))
    insert = sql.SQL("INSERT INTO {} VALUES ({})").format(table, sql.SQL(", ").join(sql.Placeholder() * (len(fields) + 2)))
    with db.cursor() as cur:
        cur.executemany(insert, rows)
    overridden = apply_overrides(db, slug, {f.name: t for f, t in zip(fields, types)})
    with db.cursor() as cur:

        cur.execute("DELETE FROM refined.fields WHERE category = %s", (slug,))
        cur.executemany(
            "INSERT INTO refined.fields VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            [(slug, n, f.name, f.type, t, f.source, f.rule, f.note) for n, (f, t) in enumerate(zip(fields, types))],
        )
        cur.execute("DELETE FROM refined.relations WHERE category = %s", (slug,))
        cur.executemany(
            "INSERT INTO refined.relations VALUES (%s, %s, %s, %s, %s, %s, %s)",
            [
                (slug, it.item_id, rel.name, n, r["category"], r["item_id"], r["name"])
                for it in items for rel in relations for n, r in enumerate(map(ref, relation_links(it, rel)))
            ],
        )
    return fails, overridden


def write_group(db, group: str, schema: dict[str, tuple[list[Field], list[Relation]]],
                items: dict[str, dict[int, Item]]) -> None:
    """그룹의 모든 카테고리를 적재한다. 커밋은 호출하는 쪽에서."""
    ensure_meta(db)
    for position, (slug, label) in enumerate(group_categories(db, group)):
        fields, relations = schema.get(slug, ([], []))
        cat_items = sorted(items[slug].values(), key=lambda x: x.item_id)
        fails, overridden = write_category(db, slug, fields, relations, cat_items)
        db.execute(
            "INSERT INTO refined.categories (category, group_title, label, position, item_count) VALUES (%s, %s, %s, %s, %s) "
            "ON CONFLICT (category) DO UPDATE SET group_title = EXCLUDED.group_title, label = EXCLUDED.label, "
            "position = EXCLUDED.position, item_count = EXCLUDED.item_count, built_at = now()",
            (slug, group, label, position, len(cat_items)),
        )
        print(f"  {label} ({slug}): {len(cat_items):,}건, 속성 {len(fields)}개"
              + (f", 파싱 실패 {dict(fails)}" if fails else "") + (f", 사용자 수정 {overridden}칸" if overridden else ""))
