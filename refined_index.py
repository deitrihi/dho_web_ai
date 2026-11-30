#!/usr/bin/env python3
# 정제 데이터로 웹앱 검색 글자(refined.search)와 역링크(refined.backlinks)를 만드는 모듈 — 정제 재적재 끝과 정제 수정 저장 때 갱신
"""
정제 데이터가 웹앱의 원본이므로(plan-refined-source.md) 검색·'이 항목을 참조하는 곳'도 정제 값에서 만든다.

- refined.search     (category, item_id, name, title, search_text) — 이름·타이틀·설명 + 값이 있는 정제 칸의 '칸 이름 값' 글자
- refined.backlinks  (target_category, target_item_id, source_category, source_item_id, source_label)
                     — 정제 칸·관계(refined.relations)·획득처(refined.item_acquisitions)의 참조를 뒤집은 것
                       + 원본 속성·표의 링크(그 자리의 정제 칸을 사용자가 고치지 않은 동안 — raw_kept)

사용법
------
    python refined_index.py   (DATABASE_URL 필요, build_refined_all.py가 마지막에 부른다)
"""
import json
import re

from psycopg import sql

from refined_edit import is_eras, is_ref, refs_in
from schema_draft import show_eras

REF_TYPE_RE = re.compile(r"→(\w+)")
ACQUISITION_LABEL = "획득 방법"  # 원본 역링크 라벨과 같게


def source_parts(source: str) -> list[tuple[str, str, str | None]]:
    """정제 칸의 원본 표기 → [(attr|table, 라벨, 하위)]. '기본 성능 표 · 내구도' → (table, 기본 성능, 내구도),
    '분류 툴팁' → (attr, 분류), '필요 / 필요 표' → 둘 다, '장비 부분 X' / '내구도·세로돛 …' → 와일드카드."""
    out = []
    for part in re.split(r" / | \+ ", source):
        part = part.strip().strip("'")
        if m := re.fullmatch(r"(.+) 표 · (.+)", part):
            out.append(("table", m.group(1), m.group(2)))
        elif m := re.fullmatch(r"(.+) 표", part):
            out.append(("table", m.group(1), None))
        elif m := re.fullmatch(r"(.+) 툴팁", part):
            out.append(("attr", m.group(1), None))
        else:
            out.append(("attr", part, None))
    return out


def attr_matches(part_label: str, raw_label: str, value) -> bool:
    if part_label == raw_label or raw_label in part_label.split("/"):
        return True
    if part_label.endswith(" X' 속성") or part_label.endswith(" X"):  # '장비 부분 X' → '장비 부분 깃발'
        return raw_label.startswith(part_label.split(" X")[0] + " ")
    if "…" in part_label and isinstance(value, dict):  # '내구도·세로돛 … 속성' → 값의 키(성능 이름)인 원본 속성
        return raw_label in value
    return False


def covers(field: dict, kind: str, label: str, rec: dict) -> bool:
    """정제 칸이 이 원본 속성·표 자리를 차지하는지(dho_webapp.refined_display의 배치 규칙과 같음)."""
    if kind == "attr":
        return field["name"] == label or any(k == "attr" and attr_matches(lab, label, rec.get(field["name"]))
                                             for k, lab, _ in field["parts"])
    return any(k == "table" and lab == label for k, lab, _ in field["parts"])


def raw_kept(kind: str, label: str, fields: list[dict], rec: dict, overridden: set) -> bool:
    """원본 속성·표의 링크를 역링크에 쓸지 — 그 자리를 차지하는 정제 칸을 사용자가 고쳤으면 정제 값만 쓴다.
    안 고쳤으면 원본 링크도 쓴다(정제는 글자로만 남긴 장소 언급 링크 — '[입항] 리가', 퀘스트 공략 등 — 까지 남기려고)."""
    return not any(f["name"] in overridden and covers(f, kind, label, rec) for f in fields)


def ensure_tables(db) -> None:
    db.execute("CREATE TABLE IF NOT EXISTS refined.search (category TEXT NOT NULL, item_id INTEGER NOT NULL, "
               "name TEXT, title TEXT, search_text TEXT, PRIMARY KEY (category, item_id))")
    db.execute("CREATE INDEX IF NOT EXISTS search_trgm ON refined.search USING GIN (search_text gin_trgm_ops)")
    db.execute("CREATE TABLE IF NOT EXISTS refined.backlinks (target_category TEXT NOT NULL, target_item_id INTEGER NOT NULL, "
               "source_category TEXT NOT NULL, source_item_id INTEGER NOT NULL, source_label TEXT NOT NULL, "
               "PRIMARY KEY (target_category, target_item_id, source_category, source_item_id, source_label))")
    db.execute("CREATE INDEX IF NOT EXISTS backlinks_source ON refined.backlinks (source_category, source_item_id)")


def value_text(value, names: dict) -> str:
    """정제 값 → 검색용 글자. 참조는 항목 이름, 시대는 '15세기 4·5기', 묶음 값은 '키 값'."""
    if value is None or isinstance(value, bool):
        return ""
    if is_ref(value):
        return names.get((value["category"], value["item_id"])) or value.get("name") or ""
    if is_eras(value):
        return show_eras(value)
    if isinstance(value, dict):
        return " ".join(f"{k} {t}" for k, v in value.items() if (t := value_text(v, names)))
    if isinstance(value, list):
        return " ".join(t for v in value if (t := value_text(v, names)))
    return str(value)


def field_value(value, field: dict):
    """정수로 저장된 단일 참조(→city 등)를 참조 dict로."""
    m = REF_TYPE_RE.fullmatch(field["type"])
    if m and field["column_type"] == "integer" and isinstance(value, int):
        return {"category": m[1], "item_id": value}
    return value


def item_index(category: str, rec: dict, core: dict, fields: list[dict], names: dict,
               relations: list[dict], acquisitions: list[dict], raw: list[dict], overridden: set) -> tuple[str, set[tuple]]:
    """한 항목의 (검색 글자, 역링크 행 집합). core: items_core 행(name/title/description),
    raw: 원본 속성·표 [{kind, label, links}], overridden: 사용자가 고친 정제 칸 이름."""
    parts = [core.get("name") or "", core.get("title") or "", core.get("description") or ""]
    links: set[tuple] = set()

    def add_links(value, label):
        for r in refs_in(value):
            if (r["category"], r["item_id"]) != (category, rec["item_id"]):  # 자기 자신은 역링크로 안 침
                links.add((r["category"], r["item_id"], category, rec["item_id"], label))

    for f in fields:
        value = field_value(rec.get(f["name"]), f)
        if value is None or value in ([], {}, "") or value is False:
            continue
        text = value_text(value, names)
        parts.append(f"{f['name']} {text}".strip() if value is not True else f["name"])
        add_links(value, f["name"])
    for r in relations:
        add_links({"category": r["target_category"], "item_id": r["target_item_id"]}, r["relation"])
    for a in acquisitions:
        add_links(a["출처"], ACQUISITION_LABEL)
    raw_links: set[tuple] = set()
    for r in raw:
        if raw_kept(r["kind"], r["label"], fields, rec, overridden):
            for t in refs_in(r["links"]):
                if (t["category"], t["item_id"]) != (category, rec["item_id"]):
                    raw_links.add((t["category"], t["item_id"], category, rec["item_id"], r["label"]))
    # 같은 대상을 원본 라벨로 이미 가리키면 정제 칸 이름으로 한 번 더 넣지 않는다(화면에 같은 항목이 두 줄로 나오지 않게)
    raw_targets = {link[:2] for link in raw_links}
    return " ".join(p for p in parts if p), raw_links | {link for link in links if link[:2] not in raw_targets}


def _load(db, category: str, item_id: int | None):
    """카테고리(또는 한 항목)의 정제 행·items_core·관계·획득처·원본 링크·사용자 수정 칸."""
    where, args = ("WHERE item_id = %s", (item_id,)) if item_id is not None else ("", ())
    recs = db.execute(sql.SQL("SELECT * FROM {} " + where).format(sql.Identifier("refined", category)), args).fetchall()
    item_filter = " AND item_id = %s" if item_id is not None else ""
    core = {r["item_id"]: r for r in db.execute(
        "SELECT item_id, name, title, description FROM items_core WHERE category = %s" + item_filter, (category, *args))}
    relations: dict[int, list] = {}
    for r in db.execute("SELECT item_id, relation, target_category, target_item_id FROM refined.relations "
                        "WHERE category = %s AND target_item_id IS NOT NULL" + item_filter, (category, *args)):
        relations.setdefault(r["item_id"], []).append(r)
    acquisitions: dict[int, list] = {}
    if db.execute("SELECT to_regclass('refined.item_acquisitions') IS NOT NULL AS ok").fetchone()["ok"]:
        for a in db.execute('SELECT item_id, "출처" FROM refined.item_acquisitions WHERE category = %s' + item_filter,
                            (category, *args)):
            acquisitions.setdefault(a["item_id"], []).append(a)
    raw: dict[int, list] = {}
    for r in db.execute("SELECT item_id, label, links_json FROM raw_attrs WHERE category = %s "
                        "AND links_json IS NOT NULL AND links_json != '[]'" + item_filter, (category, *args)):
        raw.setdefault(r["item_id"], []).append({"kind": "attr", "label": r["label"], "links": json.loads(r["links_json"])})
    for r in db.execute("SELECT item_id, label, rows_json FROM raw_tables WHERE category = %s" + item_filter, (category, *args)):
        links = [link for row in json.loads(r["rows_json"]) for cell in row for link in cell.get("links", [])]
        if links:
            raw.setdefault(r["item_id"], []).append({"kind": "table", "label": r["label"], "links": links})
    overridden: dict[int, set] = {}
    for r in db.execute("SELECT item_id, field FROM refined.overrides WHERE category = %s" + item_filter, (category, *args)):
        overridden.setdefault(r["item_id"], set()).add(r["field"])
    return recs, core, relations, acquisitions, raw, overridden


def _fields(db, category: str) -> list[dict]:
    fields = db.execute("SELECT name, type, column_type, source FROM refined.fields WHERE category = %s ORDER BY position",
                        (category,)).fetchall()
    for f in fields:
        f["parts"] = source_parts(f["source"])
    return fields


def _names(db) -> dict:
    return {(r["category"], r["item_id"]): r["name"]
            for r in db.execute("SELECT category, item_id, COALESCE(name, title) AS name FROM items_core")}


def _write(db, category: str, recs, core, relations, acquisitions, raw, overridden, fields, names) -> tuple[int, int]:
    search_rows, link_rows = [], set()
    for rec in recs:
        c = core.get(rec["item_id"], {})
        text, links = item_index(category, rec, c, fields, names,
                                 relations.get(rec["item_id"], []), acquisitions.get(rec["item_id"], []),
                                 raw.get(rec["item_id"], []), overridden.get(rec["item_id"], set()))
        search_rows.append((category, rec["item_id"], c.get("name"), c.get("title"), text))
        link_rows |= links
    with db.cursor() as cur:
        for table, rows in (("search", search_rows), ("backlinks", sorted(link_rows))):
            with cur.copy(sql.SQL("COPY {} FROM STDIN").format(sql.Identifier("refined", table))) as copy:
                for row in rows:
                    copy.write_row(row)
    return len(search_rows), len(link_rows)


def build(db) -> None:
    """정제 카테고리 전체의 검색 글자·역링크를 새로 만든다. 커밋은 호출하는 쪽에서. db는 dict_row 커넥션."""
    ensure_tables(db)
    db.execute("DROP INDEX IF EXISTS refined.search_trgm")  # 다 넣은 뒤 한 번에 만든다(행마다 갱신하면 느림)
    db.execute("TRUNCATE refined.search, refined.backlinks")
    names = _names(db)
    total_s = total_l = 0
    for category in [r["category"] for r in db.execute("SELECT category FROM refined.categories ORDER BY category")]:
        s, l = _write(db, category, *_load(db, category, None), _fields(db, category), names)
        total_s, total_l = total_s + s, total_l + l
    ensure_tables(db)
    print(f"[refined_index] 검색 {total_s:,}건, 역링크 {total_l:,}건")


def refresh_item(db, category: str, item_id: int) -> None:
    """정제 수정 저장 뒤 그 항목의 검색 글자·자기가 건 역링크만 다시 만든다(같은 트랜잭션 안에서)."""
    if not db.execute("SELECT to_regclass('refined.search') IS NOT NULL AS ok").fetchone()["ok"]:
        return
    db.execute("DELETE FROM refined.search WHERE category = %s AND item_id = %s", (category, item_id))
    db.execute("DELETE FROM refined.backlinks WHERE source_category = %s AND source_item_id = %s", (category, item_id))
    _write(db, category, *_load(db, category, item_id), _fields(db, category), _names(db))


def main() -> None:
    from psycopg.rows import dict_row

    from pg_conn import connect

    db = connect()
    db.row_factory = dict_row
    build(db)
    db.commit()
    db.close()


if __name__ == "__main__":
    main()
