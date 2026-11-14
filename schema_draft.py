#!/usr/bin/env python3
# 그룹별 정제 스키마 초안 스크립트(draft_*_schema.py)가 공유하는 원본 접근 헬퍼·파싱 규칙·보고서 엔진
"""
각 그룹 스크립트는 카테고리별 Field(기본 속성)/Relation(관계)을 정의하고 build_report()를 호출한다.
여기 있는 파싱 규칙(시대 eras(), 가격 price(), NPC 위치 npc_location() 등)은 그룹을 가리지 않고
확정된 규칙이다(context-notes-data-structure.md).
"""
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Callable

from pg_conn import connect

SAMPLES_PER_CATEGORY = 5
FAIL_EXAMPLES = 3


class ParseError(Exception):
    """원본 값은 있는데 규칙에 안 맞는 경우 — 보고서에 실패 예시로 남는다."""


class Item:
    def __init__(self, category: str, item_id: int, name: str):
        self.category, self.item_id, self.name = category, item_id, name
        self.attrs: dict[str, tuple[str, list[dict]]] = {}
        self.tables: dict[str, list[tuple[list[str], list[list[dict]]]]] = defaultdict(list)

    def text(self, label: str) -> str | None:
        """속성 원문. 없거나 빈 문자열이면 None(= 원본 없음)."""
        v = self.attrs.get(label)
        return v[0].strip() if v and v[0] and v[0].strip() else None

    def links(self, label: str, category: str | None = None) -> list[dict]:
        v = self.attrs.get(label)
        return [l for l in (v[1] if v else []) if category is None or l.get("category") == category]


def ref(link: dict) -> dict:
    return {"category": link["category"], "item_id": link["item_id"], "name": link.get("text")}


def one_link(item: Item, label: str, category: str):
    """속성의 링크 1개를 (category,item_id) 참조로. 원문은 있는데 링크가 없으면 실패."""
    if item.text(label) is None:
        return None
    found = item.links(label, category)
    if not found:
        raise ParseError(f"{category} 링크 없음: {item.text(label)!r}")
    return ref(found[0])


def many_links(item: Item, label: str, category: str | None = None):
    if item.text(label) is None:
        return None
    found = item.links(label, category)
    if not found:
        raise ParseError(f"링크 없음: {item.text(label)!r}")
    return [ref(l) for l in found]


def int_with_unit(item: Item, label: str, unit: str):
    """'5,000 두캇', '30 %', '15 분', '1580 년' → 정수."""
    t = item.text(label)
    if t is None:
        return None
    m = re.fullmatch(rf"([\d,]+)\s*{re.escape(unit)}", t)
    if not m:
        raise ParseError(f"'숫자 {unit}' 형식 아님: {t!r}")
    return int(m.group(1).replace(",", ""))


def plain_int(item: Item, label: str):
    t = item.text(label)
    if t is None:
        return None
    if not re.fullmatch(r"-?[\d,]+", t):
        raise ParseError(f"정수 아님: {t!r}")
    return int(t.replace(",", ""))


def xy(text: str | None):
    """'13268, 6847' → {x, y}. 천 단위 쉼표와 구분하려고 '숫자, 숫자'(쉼표+공백)만 좌표로 본다."""
    if text is None:
        return None
    m = re.search(r"(\d+), (\d+)", text)
    if not m:
        raise ParseError(f"좌표 형식 아님: {text!r}")
    return {"x": int(m.group(1)), "y": int(m.group(2))}


def list_split(text: str | None, sep: str = r"\s*,\s*|\n+"):
    if text is None:
        return None
    return [p.strip() for p in re.split(sep, text) if p.strip()]


def enum(item: Item, label: str, allowed: set[str]):
    t = item.text(label)
    if t is None:
        return None
    if t not in allowed:
        raise ParseError(f"정의되지 않은 값: {t!r}")
    return t


def map_source(text: str | None):
    if text is None:
        return None
    m = re.search(r"지도 출처\s*:\s*(.+)$", text)
    if not m:
        raise ParseError(f"'지도 출처 :' 없음: {text!r}")
    return m.group(1).strip()


TOOLTIP_MARK = re.compile(r"\s*\?(?![…?!])")


def no_tip(text: str | None) -> str | None:
    """원본 사이트 툴팁 아이콘 자리 '?'를 지운다(2026-11-14 사용자 확인: '?'는 모두 툴팁).
    '희귀?' → '희귀', '투자 ?: 2,000,000' → '투자: 2,000,000', '?' 단독 → None. '?…'(목록 생략 표시)는 그대로.
    짧은 구조화 값에만 쓴다 — 공략·진행 같은 자유 서술에는 진짜 물음표가 있다."""
    if text is None:
        return None
    t = TOOLTIP_MARK.sub("", text).strip()
    return t or None


SPECIAL_ERAS = {"신화시대", "기원전"}


ERA_SEGMENT = re.compile(r"(\d+)세기(?:\s*:\s*([\d,\s]+?)(?=\s*\d+세기|$)|\s+(\d)기)?")


def eras(text: str | None):
    """시대 문자열 → [{세기, 기}] 목록. 하나의 대상이 여러 시대를 가질 수 있다(2026-11-14 사용자 확인).
    '16세기 5기' → [(16,5)], '17세기 : 1, 2' → [(17,1),(17,2)], '15세기 : 4, 5 16세기 : 1' → [(15,4),(15,5),(16,1)],
    '14세기'·'19세기'처럼 기 없이 세기만 있는 시대도 있다(기 None), '신화시대'/'기원전'은 특수 시대."""
    t = (text or "").strip()
    if not t:
        return None
    if t in SPECIAL_ERAS:
        return [{"특수": t}]
    result, pos = [], 0
    for m in ERA_SEGMENT.finditer(t):
        if t[pos:m.start()].strip():
            raise ParseError(f"시대 해석 불가: {t!r}")
        century = int(m.group(1))
        if m.group(2):
            periods = [int(x) for x in re.split(r"[,\s]+", m.group(2).strip()) if x]
        elif m.group(3):
            periods = [int(m.group(3))]
        else:
            periods = [None]
        if any(p is not None and not 1 <= p <= 5 for p in periods):
            raise ParseError(f"기는 1~5여야 함: {t!r}")
        result += [{"세기": century, "기": p} for p in periods]
        pos = m.end()
    if not result or t[pos:].strip():
        raise ParseError(f"시대 해석 불가: {t!r}")
    return result


def show_eras(value) -> str:
    """[{세기,기}] → '15세기 4·5기, 16세기 1기' 처럼 세기별로 묶어서 표시."""
    if not value:
        return "–"
    if isinstance(value, str):
        return value
    parts: dict[Any, list] = {}
    for e in value:
        parts.setdefault(e.get("특수") or e["세기"], []).append(e.get("기"))
    return ", ".join(
        k if isinstance(k, str) else (f"{k}세기" if v == [None] else f"{k}세기 {'·'.join(str(x) for x in v)}기")
        for k, v in parts.items()
    )


@dataclass
class Field:
    name: str
    type: str
    source: str
    rule: str
    fn: Callable[[Item], Any]
    note: str = ""


@dataclass
class Relation:
    """표에서 뽑는 관계 — 지정한 열의 링크를 target 카테고리 참조 목록으로."""
    name: str
    table: str
    column: str
    target: str
    note: str = ""


def ducat(value: Any) -> str:
    """가격은 숫자로 저장하고, 보여줄 때만 '두캇'을 붙인다(게임 화폐는 두캇 하나)."""
    return f"{value:,} 두캇" if isinstance(value, int) else show(value)


def num(value: Any) -> str:
    return f"{value:,}" if isinstance(value, int) else show(value)


def show(value: Any) -> str:
    if value is None:
        return "–"
    if isinstance(value, dict) and "item_id" in value:
        return f"{value['name']}"
    if isinstance(value, dict):
        return ", ".join(f"{k} {show(v)}" for k, v in value.items())
    if isinstance(value, list) and value and isinstance(value[0], dict) and ("세기" in value[0] or "특수" in value[0]):
        return show_eras(value)
    if isinstance(value, list):
        return " / ".join(show(v) for v in value) if value else "(없음)"
    if isinstance(value, bool):
        return "예" if value else "아니오"
    return str(value).replace("\n", " ")


def cell(text: str, limit: int = 60) -> str:
    text = text.replace("|", "\\|").replace("\n", " ")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def refs_in(value: Any) -> list[dict]:
    if isinstance(value, dict) and "item_id" in value:
        return [value]
    if isinstance(value, dict):
        return [r for v in value.values() for r in refs_in(v)]
    if isinstance(value, list):
        return [r for v in value for r in refs_in(v)]
    return []


def table_links(item: Item, table: str, column: str, target: str) -> list[dict]:
    found = []
    for headers, rows in item.tables.get(table, []):
        if column in headers:
            col = headers.index(column)
            found += [l for r in rows if col < len(r) for l in r[col].get("links", []) if l.get("category") == target]
    return found


def safe(fn: Callable[[], Any]) -> Any:
    try:
        return fn()
    except ParseError:
        return None


def amount(text: str | None):
    """발전도/투자 같은 조건 수치: '85,000' → 85000, '필요' → '필요'(수치 없이 조건만 있음), 빈 값 → None."""
    t = (text or "").strip()
    if not t:
        return None
    if t == "필요":
        return "필요"
    if not re.fullmatch(r"[\d,]+", t):
        raise ParseError(f"수치 아님: {t!r}")
    return int(t.replace(",", ""))


def price(text: str | None):
    t = (text or "").strip()
    if not t:
        return None
    m = re.fullmatch(r"([\d,]+) 두캇", t)
    if not m:
        raise ParseError(f"'n 두캇' 형식 아님: {t!r}")
    return int(m.group(1).replace(",", ""))


def sale_rows(table: list[tuple[list[str], list[list[dict]]]]):
    """'판매 아이템' 표에서 교역품 행만 {헤더: 셀} 형태로."""
    for headers, rows in table:
        for row in rows:
            cells = {h: row[k] for k, h in enumerate(headers) if k < len(row)}
            good = next((l for l in cells.get("아이템", {}).get("links", []) if l.get("category") == "tradeGoods"), None)
            if good:
                yield good, {h: c.get("text", "") for h, c in cells.items()}


def npc_location(item: Item, label: str = "장소") -> dict | None:
    """NPC 위치는 링크 경로다 — '리마 리마 북동쪽 마추픽추' = 도시 리마 → 필드 리마 북동쪽 → 도시 마추픽추.
    마지막 링크가 실제 위치이고, 위치가 도시면 그 도시가 소속 도시다(판매NPC 1,033건 장소 텍스트가 전부 링크로 덮임)."""
    links = item.links(label)
    if not links:
        return None if item.text(label) is None else {"경로": [], "위치": None, "도시": None}
    path = [ref(l) for l in links]
    last = path[-1]
    return {"경로": path, "위치": last, "도시": last if last["category"] == "city" else None}


def group_categories(db, group: str) -> list[tuple[str, str]]:
    """그룹에 속한 (slug, 한글 이름) 목록 — 사이트 메뉴 순서."""
    return list(db.execute(
        "SELECT slug, label_ko FROM category_localization WHERE group_title_ko = %s ORDER BY order_in_group", (group,)
    ))


def load_items(db, slugs: list[str]) -> dict[str, dict[int, Item]]:
    """원본 계층(items_core/raw_attrs/raw_tables)에서 카테고리들의 항목을 Item으로 읽는다."""
    items: dict[str, dict[int, Item]] = defaultdict(dict)
    for c, i, n in db.execute("SELECT category, item_id, name FROM items_core WHERE category = ANY(%s)", (slugs,)):
        items[c][i] = Item(c, i, n)
    for c, i, label, text, links in db.execute(
        "SELECT category, item_id, label, text, links_json FROM raw_attrs WHERE category = ANY(%s)", (slugs,)
    ):
        items[c][i].attrs[label] = (text or "", json.loads(links or "[]"))
    for c, i, label, headers, rows in db.execute(
        "SELECT category, item_id, label, headers_json, rows_json FROM raw_tables WHERE category = ANY(%s)", (slugs,)
    ):
        items[c][i].tables[label].append((json.loads(headers or "[]"), json.loads(rows or "[]")))
    return items


def relation_links(item: Item, rel: Relation) -> list[dict]:
    """관계 정의(표·열·대상)에 맞는 셀 링크 목록. target '*'는 모든 카테고리."""
    found = []
    for headers, rows in item.tables.get(rel.table, []):
        if rel.column not in headers:
            continue
        col = headers.index(rel.column)
        for r in rows:
            if col < len(r):
                found += [l for l in r[col].get("links", []) if rel.target == "*" or l.get("category") == rel.target]
    return found


def build_report(group: str, schema: dict[str, tuple[list[Field], list[Relation]]], output: str, script: str,
                 decisions: list[str], questions: list[str], extra_slugs: tuple[str, ...] = (),
                 extra_sections: Callable[[dict[str, dict[int, Item]]], list[str]] | None = None,
                 prepare: Callable[[Any], None] | None = None) -> None:
    """그룹의 카테고리마다 schema(기본 속성 + 관계)를 원본에 적용해 Markdown 보고서를 쓴다.
    extra_slugs: 교차 검증용으로만 함께 적재할 다른 그룹 카테고리, extra_sections: 그룹 고유 섹션(교차 검증 등),
    prepare: 파싱 전에 DB에서 참조표(국가 이름 등)를 채우는 훅."""
    db = connect()
    if prepare:
        prepare(db)
    categories = group_categories(db, group)
    slugs = [s for s, _ in categories] + list(extra_slugs)
    known = {(c, i) for c, i in db.execute("SELECT category, item_id FROM items_core")}
    items = load_items(db, slugs)

    out = [
        f"# 정제 스키마 초안 — {group} 그룹",
        "",
        f"`{script}`가 원본 데이터에 초안 규칙을 적용해서 만든 검증 보고서다. 카테고리마다",
        "**기본 속성**(정제 후 컬럼)과 **관계**(표에서 뽑는 다른 항목 목록)를 정의했다.",
        "",
        "- **채움**: 값이 정상적으로 파싱된 항목 수 / **없음**: 원본에 그 값이 없음 / **실패**: 원본 값은 있는데 규칙에 안 맞음",
        "- `→category`는 다른 항목을 가리키는 참조(외래키)다. **끊긴 링크**는 가리키는 항목이 DB에 없는 경우.",
        "",
        "## 요약",
        "",
        "| 카테고리 | 항목 수 | 기본 속성 | 관계 | 파싱 실패 | 끊긴 링크 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    body: list[str] = []
    for slug, label in categories:
        fields, relations = schema.get(slug, ([], []))
        cat_items = sorted(items[slug].values(), key=lambda x: x.item_id)
        stats = {f.name: Counter() for f in fields}
        fails: dict[str, list[str]] = defaultdict(list)
        parsed: dict[int, dict[str, Any]] = {}
        broken = Counter()
        for it in cat_items:
            row = {}
            for f in fields:
                try:
                    v = f.fn(it)
                except ParseError as e:
                    stats[f.name]["실패"] += 1
                    if len(fails[f.name]) < FAIL_EXAMPLES:
                        fails[f.name].append(f"{it.name}: {e}")
                    row[f.name] = "⚠ 실패"
                    continue
                stats[f.name]["없음" if v is None or v == [] else "채움"] += 1
                row[f.name] = v
                for r in refs_in(v):
                    if (r["category"], r["item_id"]) not in known:
                        broken[f.name] += 1
            parsed[it.item_id] = row

        rel_stats = []
        for rel in relations:
            have, total_links, targets, rel_broken = 0, 0, Counter(), 0
            for it in cat_items:
                found = relation_links(it, rel)
                if found:
                    have += 1
                    total_links += len(found)
                    targets.update(l.get("category") for l in found)
                    rel_broken += sum(1 for l in found if (l.get("category"), l.get("item_id")) not in known)
            rel_stats.append((rel, have, total_links, targets, rel_broken))

        total_fail = sum(s["실패"] for s in stats.values())
        total_broken = sum(broken.values()) + sum(r[4] for r in rel_stats)
        out.append(
            f"| [{label}](#{label}-{slug.lower()}) | {len(cat_items):,} | {len(fields)} | {len(relations)} | "
            f"{total_fail} | {total_broken} |"
        )

        body += ["", f"## {label} ({slug})", "", f"항목 {len(cat_items):,}건", ""]
        if fields:
            body += ["### 기본 속성", "", "| 속성 | 타입 | 원본 | 파싱 규칙 | 채움 | 없음 | 실패 | 비고 |", "|---|---|---|---|---:|---:|---:|---|"]
            for f in fields:
                s = stats[f.name]
                note = f.note + (f" · 끊긴 링크 {broken[f.name]}" if broken[f.name] else "")
                body.append(
                    f"| {f.name} | `{f.type}` | {f.source} | {cell(f.rule, 80)} | {s['채움']} | {s['없음']} | "
                    f"{'**' + str(s['실패']) + '**' if s['실패'] else 0} | {cell(note, 80)} |"
                )
            if fails:
                body += ["", "**파싱 실패 예시**", ""]
                for name, ex in fails.items():
                    for e in ex:
                        body.append(f"- {name} — {cell(e, 120)}")
            body.append("")
        else:
            body += ["기본 속성 없음 (원본에 속성이 없고 관계만 있음)", ""]

        if relations:
            body += ["### 관계", "", "| 관계 | 원본 표 · 열 | 대상 | 보유 항목 | 링크 수 | 대상 분포 | 비고 |", "|---|---|---|---:|---:|---|---|"]
            for rel, have, n, targets, rb in rel_stats:
                dist = ", ".join(f"{c} {k}" for c, k in targets.most_common(4))
                note = rel.note + (f" · 끊긴 링크 {rb}" if rb else "")
                body.append(f"| {rel.name} | {rel.table} · {rel.column} | `{rel.target}` | {have} | {n:,} | {dist} | {cell(note, 80)} |")
            body.append("")

        if fields and cat_items:
            # 채워진 속성이 많은 순으로 샘플 — 단, 맨 마지막 칸은 가장 덜 채워진 항목(빈 값 확인용)
            ranked = sorted(cat_items, key=lambda it: -sum(1 for v in parsed[it.item_id].values() if v not in (None, [], "⚠ 실패")))
            picks = ranked[: SAMPLES_PER_CATEGORY - 1] + ([ranked[-1]] if len(ranked) >= SAMPLES_PER_CATEGORY else [])
            body += ["### 샘플 (정제 후 모습)", "", "| 속성 | " + " | ".join(cell(p.name, 20) for p in picks) + " |",
                     "|---|" + "---|" * len(picks)]
            for f in fields:
                body.append(f"| {f.name} | " + " | ".join(
                    cell(ducat(parsed[p.item_id][f.name]) if f.type == "두캇" else show(parsed[p.item_id][f.name]), 40)
                    for p in picks) + " |")
            body.append("")

    out += ["", "## 결정 사항", ""] + ([f"- {d}" for d in decisions] or ["(아직 없음)"])
    out += ["", "## 확인 필요", ""] + ([f"{n}. {q}" for n, q in enumerate(questions, 1)] or [f"없음 — {group} 그룹 규칙 확정."])
    extra = extra_sections(items) if extra_sections else []

    with open(output, "w", encoding="utf-8") as fp:
        fp.write("\n".join(out + extra + body) + "\n")
    print(f"{output} 작성 완료 — {group} 그룹 {len(categories)}개 카테고리")
