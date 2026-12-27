#!/usr/bin/env python3
# 선박 그룹 14개 카테고리의 정제 스키마 초안(기본 속성 + 파싱 규칙)을 원본 데이터에 적용해 검증 보고서를 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python draft_ship_schema.py [출력파일]   # 기본: 정제-스키마-초안-선박.md

DB는 읽기만 한다. 획득처·수치 붙은 링크·재료 셀 등 아이템 그룹에서 확정한 규칙은 draft_item_schema.py에서 가져온다.
"""
import re
import sys
from collections import defaultdict

from draft_item_schema import (
    ACQ_SOURCE_ONLY, acq_field, acquisition, cell_amounts, linked_amounts, load_recipe_made, memorial, no_trade,
    seller_pairs,
)
from schema_draft import (
    Field, Item, ParseError, Relation, amount, build_report, cell, load_items, many_links, one_link, plain_int, ref, safe,
    table_links,
)

OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "정제-스키마-초안-선박.md"
GROUP = "선박"

DECISIONS = [
    "(앞 그룹에서 확정) 획득처 통합(종류·출처·상세, 레시피 생산 보완, 채집/조달 + 채집 구분), 수치 붙은 링크 [대상, 수치], "
    "'?'(툴팁 아이콘 자리) 제거, 아이템샵 가격은 원.",
    "선박 분류의 '?'는 원본 사이트의 툴팁 아이콘 자리라 버린다. 툴팁 내용(선박 크기 = 최대 조타 숙련도 구분: 소형1 40, "
    "소형2 80, 중형 120, 대형1 160, 대형2 200)은 '최대 조타 숙련도' 칸으로 둔다(2026-11-14 사용자 제공).",
    "기본 성능·적재는 숫자 칸, 강화 상한·부품 슬롯·그레이드 누적 수치는 묶음 값({성능: 값}).",
    "선박재료 성능 'n ~ m'은 최소/최대값이고, 강화에 따른 기대값은 기본이 중간값 → {최소, 최대, 기대}(사용자 확인).",
    "주세로돛·부세로돛·주가로돛·부가로돛(너도밤나무 100% 기준): 대만 공식 공지에 주돛·부돛이 나온 6척은 공지 값, "
    "나머지는 부돛 0, 주돛은 기본 재질 값에서 역산한 합계(5의 배수 우선)(2026-12-15 사용자 결정, context-notes-ship-sail-parts.md).",
]
OPEN_QUESTIONS: list[str] = []

# ---------------------------------------------------------------------------
# 선박 그룹 고유 규칙
# ---------------------------------------------------------------------------


def ship_kind(item: Item):
    """'전투용 ( 대형2 ?, 범선 )' → {용도, 크기, 추진}. 크기 뒤 '?'는 모든 배에 붙는 아이콘 자리."""
    t = item.text("분류")
    if t is None:
        return None
    m = re.fullmatch(r"(\S+) \( (\S+) \?, (\S+) \)", t)
    if not m:
        raise ParseError(f"선박 분류 형식 아님: {t!r}")
    return {"용도": m.group(1), "크기": m.group(2), "추진": m.group(3)}


def upgrades(item: Item):
    """'7 (기본 강화 : 5, 재강화 : 2)' → {합계 7, 기본 5, 재강화 2}."""
    t = item.text("강화 횟수")
    if t is None:
        return None
    m = re.fullmatch(r"(\d+) \(기본 강화 : (\d+), 재강화 : (\d+)\)", t)
    if not m:
        raise ParseError(f"강화 횟수 형식 아님: {t!r}")
    return {"합계": int(m.group(1)), "기본": int(m.group(2)), "재강화": int(m.group(3))}


def build_info(item: Item):
    """'조선 랭크 : 1, 건조 일수 : 20 일 , 발전도 ?: 52,000, 투자 ?: 필요' → {조선 랭크, 건조 일수, 조건{발전도, 투자}}.
    발전도·투자는 건조 도시 조건(정수 또는 '필요'), '?'는 아이콘 자리."""
    t = item.text("선박 건조")
    if t is None:
        return None
    m = re.fullmatch(r"(?:조선 랭크 : (\d+), )?건조 일수 : (\d+) 일(?: , (.+))?", t)
    if not m:
        raise ParseError(f"선박 건조 형식 아님: {t!r}")
    cond = {}
    for cm in re.finditer(r"(발전도|투자) \?: (필요|[\d,]+)", m.group(3) or ""):
        cond[cm.group(1)] = amount(cm.group(2))
    if m.group(3) and not cond:
        raise ParseError(f"건조 조건 해석 불가: {m.group(3)!r}")
    return {"조선 랭크": int(m.group(1)) if m.group(1) else None, "건조 일수": int(m.group(2)), "조건": cond or None}


def levels(text: str | None):
    """'모험 Lv 15, 교역 Lv 15, 전투 Lv 30' → {모험: 15, 교역: 15, 전투: 30}."""
    if text is None:
        return None
    out = {}
    for part in [p.strip() for p in text.split(",") if p.strip()]:
        m = re.fullmatch(r"(\S+) Lv (\d+)", part)
        if not m:
            raise ParseError(f"'X Lv N' 형식 아님: {part!r}")
        out[m.group(1)] = int(m.group(2))
    return out


def one_row_table(item: Item, table: str) -> dict[str, str] | None:
    """한 줄짜리 표(기본 성능·적재·강화 상한 등) → {헤더: 원문}."""
    found = item.tables.get(table)
    if not found:
        return None
    headers, rows = found[0]
    if len(rows) != 1:
        raise ParseError(f"'{table}' 표가 한 줄이 아님: {len(rows)}줄")
    return {h: rows[0][k].get("text", "").strip() for k, h in enumerate(headers) if k < len(rows[0])}


def stat_int(text: str):
    """'20' / '+ 10' / '- 1' / '' → 정수(빈 값은 None)."""
    t = (text or "").strip()
    if not t:
        return None
    m = re.fullmatch(r"([+-])?\s*(\d[\d,]*)", t)
    if not m:
        raise ParseError(f"성능 수치 아님: {t!r}")
    n = int(m.group(2).replace(",", ""))
    return -n if m.group(1) == "-" else n


def table_stat(table: str, col: str):
    def fn(item: Item):
        row = one_row_table(item, table)
        return stat_int(row.get(col, "")) if row else None
    return fn


def table_stats(table: str):
    """한 줄 표 전체 → {헤더: 정수} (빈 칸 제외)."""
    def fn(item: Item):
        row = one_row_table(item, table)
        if row is None:
            return None
        return {h: v for h, v in ((h, stat_int(t)) for h, t in row.items()) if v is not None}
    return fn


def signed(label: str):
    """속성 '+ 10' / '- 7' → 부호 있는 정수."""
    return lambda i: stat_int(i.text(label)) if i.text(label) is not None else None


def ship_skills(item: Item):
    """'선박 스킬' 표(스킬, 돛, 포문, 선박 재료 1·2) → [{스킬, 필요 재료[]}]. 재료 칸이 비면 기본 보유 스킬."""
    out = []
    for headers, rows in item.tables.get("선박 스킬", []):
        for r in rows:
            cells = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            skill = cells.get("스킬", {}).get("links", [])
            mats = [ref(l) for h, c in cells.items() if h != "스킬" for l in c.get("links", [])]
            out.append({"스킬": ref(skill[0]) if skill else cells.get("스킬", {}).get("text"), "필요 재료": mats})
    return out or None


def build_cities(item: Item):
    """'일반 건조 도시' 표 → 도시 참조 목록(지역 칸은 도시에서 알 수 있어 버림)."""
    found = [ref(l) for _, rows in item.tables.get("일반 건조 도시", []) for r in rows for c in r[1:] for l in c.get("links", [])]
    return found or None


def special_builds(item: Item):
    """'특수 건조 도시' 표 → [{선체, 조선 랭크, 기본 재질, 도시[]}]."""
    out = []
    for headers, rows in item.tables.get("특수 건조 도시", []):
        for r in rows:
            cells = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            hull = cells.get("선체", {}).get("links", [])
            mat = cells.get("기본 재질", {}).get("links", [])
            out.append({"선체": ref(hull[0]) if hull else cells.get("선체", {}).get("text"),
                        "조선 랭크": stat_int(cells.get("조선 랭크", {}).get("text", "")),
                        "기본 재질": ref(mat[0]) if mat else None,
                        "도시": [ref(l) for l in cells.get("도시", {}).get("links", [])]})
    return out or None


def decor_slots(item: Item, table: str, attr_prefix: str | None = None):
    """데코 표('Y' 표시 칸) + '장비 부분 X' 속성 → 장착 부위 목록."""
    slots = []
    for headers, rows in item.tables.get(table, []):
        for r in rows:
            slots += [h for k, h in enumerate(headers) if k < len(r) and r[k].get("text") == "Y" and h not in slots]
    if attr_prefix:
        slots += [label[len(attr_prefix):] for label in item.attrs if label.startswith(attr_prefix)
                  and item.text(label) == "Y" and label[len(attr_prefix):] not in slots]
    return slots or None


def action_cost(item: Item):
    """행동력: '자동효과' → None(자동), 숫자 → 소모 행동력."""
    t = item.text("행동력")
    if t is None or t == "자동효과":
        return None
    return plain_int(item, "행동력")


def exclusive_ship(item: Item):
    """전용함 스킬 '불가능' 또는 재료 목록 → {가능, 재료[]} (재료는 '목공도구 5, 기능성 돛줄' — 수량 없는 칸은 1)."""
    t = item.text("전용함 스킬")
    if t is None:
        return None
    if t == "불가능":
        return {"가능": False, "재료": []}
    links = item.links("전용함 스킬")
    rows = cell_amounts({"text": t, "links": links}, "아이템")
    return {"가능": True, "재료": [dict(r, 수량=r["수량"] or 1) for r in rows]}


def exclusive_cost(column: str):
    """'전용함 스킬' 표(조선 랭크, 전용함 건조증, 재료)의 숫자 칸 — '1' / '1 장' → 1. 표나 칸이 없으면 None."""
    def fn(item: Item):
        for headers, rows in item.tables.get("전용함 스킬", []):
            if column not in headers or not rows:
                continue
            t = rows[0][headers.index(column)].get("text", "").strip()
            m = re.fullmatch(r"(\d+)(?:\s*장)?", t)
            if t and not m:
                raise ParseError(f"전용함 스킬 {column} 형식 아님: {t!r}")
            return int(m[1]) if m else None
        return None
    return fn


def material_fit(item: Item):
    """'전체' / '선박 크기 : 대형, 추진 방식 : 범선' → {선박 크기, 추진 방식} (전체면 둘 다 None)."""
    t = item.text("가능")
    if t is None:
        return None
    if t == "전체":
        return {"선박 크기": None, "추진 방식": None}
    out = {"선박 크기": None, "추진 방식": None}
    for part in t.split(", "):
        m = re.fullmatch(r"(선박 크기|추진 방식) : (\S+)", part)
        if not m:
            raise ParseError(f"장착 가능 형식 아님: {t!r}")
        out[m.group(1)] = m.group(2)
    return out


MATERIAL_STATS = ["내구도", "세로돛", "가로돛", "조력", "선회", "내파", "장갑", "선실", "포실", "창고"]


def material_ranges(item: Item):
    """'0 ~ 20' / '-10 ~ 0' → {성능: {최소, 최대}}."""
    out = {}
    for stat in MATERIAL_STATS:
        t = item.text(stat)
        if t is None:
            continue
        m = re.fullmatch(r"(-?\d+) ~ (-?\d+)", t)
        if not m:
            raise ParseError(f"{stat} 범위 형식 아님: {t!r}")
        lo, hi = int(m.group(1)), int(m.group(2))
        mid = (lo + hi) / 2
        out[stat] = {"최소": lo, "최대": hi, "기대": int(mid) if mid == int(mid) else mid}  # 기대값 = 중간값(사용자 확인)
    return out or None


def percent(label: str):
    return lambda i: int(re.fullmatch(r"(\d+) %", i.text(label)).group(1)) if i.text(label) else None


def grade_totals(item: Item):
    """'누적 수치 ?' 표(칸 구성이 그레이드마다 다름) + '누적 수치 창고' 속성 → {성능: 값}."""
    out = dict(table_stats("누적 수치 ?")(item) or {})
    if item.text("누적 수치 창고"):
        out.setdefault("창고", plain_int(item, "누적 수치 창고"))
    return out or None


def grade_boosts(item: Item):
    """'성능 강화' 표(종류, 소형1…대형2) → {종류: {크기: 값}}."""
    out = {}
    for headers, rows in item.tables.get("성능 강화", []):
        for r in rows:
            cells = {h: r[k].get("text", "") for k, h in enumerate(headers) if k < len(r)}
            kind = cells.pop("종류")
            out[kind] = {h: stat_int(v) for h, v in cells.items() if v.strip()}
    return out or None


# 선박 크기 툴팁: 최대 조타 숙련도로 크기를 구분한다(사용자 제공 툴팁 내용)
SIZE_HELM = {"소형1": 40, "소형2": 80, "중형": 120, "대형1": 160, "대형2": 200}

SHIP_STATS = ["내구도", "세로돛", "가로돛", "조력", "선회", "내파", "장갑"]

# 주돛·부돛을 알 수 있는 선박의 너도밤나무(100%) 기준 [주, 부] — 대만 공식 상품 공지(2018~2019, 인벤 Meninblack 글이 인용)
SAIL_PARTS = {
    "특수 용선C3": {"세로돛": (170, 45), "가로돛": (195, 120)},
    "특수 나폴리탄 갤리스": {"세로돛": (125, 120), "가로돛": (110, 0)},
    "특수 용선C2": {"세로돛": (130, 0), "가로돛": (150, 110)},
    "로얄 나폴리탄 갤리스": {"세로돛": (130, 125), "가로돛": (115, 0)},
    "개량 개조 오스만 갤리온": {"세로돛": (165, 105), "가로돛": (200, 190)},
    "개량 어드벤처·갤리": {"세로돛": (145, 115), "가로돛": (120, 90)},
}
SAIL_SOURCE = "대만 공식 공지·기본 재질 배율 역산"  # 원본 속성·표와 짝이 없어 상세 화면 끝에 따로 보인다
BASE_SAIL_PCT: dict[int, dict[str, int]] = {}  # 기본 재질 item_id → {세로돛: %, 가로돛: %} (prepare_ship이 채움)


def prepare_ship(db) -> None:
    """파싱 전 참조표: 레시피 생산 획득처 + 기본 재질의 돛 배율(주돛 역산용)."""
    load_recipe_made(db)
    for b in load_items(db, ["shipBaseMaterial"])["shipBaseMaterial"].values():
        pcts = {k: int(m.group(1)) for k in ("세로돛", "가로돛") if (m := re.fullmatch(r"(\d+) %", b.text(k) or ""))}
        BASE_SAIL_PCT[b.item_id] = pcts


def sail_total(d: int, pct: int) -> int:
    """기본 재질 pct%에서 보이는 돛 d → 너도밤나무(100%) 기준 합계. 인게임은 주돛·부돛을 따로 내림해 더하므로
    둘 다 5의 배수인 나눔으로 d가 나오는 합계를 고르고(static/ship_sail.js 후보와 같은 가정), 그중 부돛 0으로도 d가 나오는 것을
    먼저 쓴다. 5의 배수 후보가 없으면 부돛 0으로 d가 나오는 정수, 그것도 없으면 반올림."""
    if pct == 100:
        return d
    show = lambda a: a * pct // 100  # noqa: E731
    lo, hi = d * 100 // pct - 5, -(-(d + 2) * 100 // pct) + 5
    totals = sorted({t for t in range(max(0, lo - lo % 5), hi + 1, 5) for a in range(0, t // 2 + 1, 5)
                     if show(t - a) + show(a) == d})
    exact = [t for t in totals if show(t) == d]
    if exact or totals:
        return (exact or totals)[0]
    near = sorted((t for t in range(max(0, lo), hi + 1) if show(t) == d), key=lambda t: abs(t - d * 100 / pct))
    return near[0] if near else (d * 200 // pct + 1) // 2


def sail_part(k: str, main: bool):
    """주돛(main) 또는 부돛 칸. 공지 6척은 공지 값, 나머지는 주돛 = 역산 합계, 부돛 = 0."""
    def fn(item: Item):
        if item.name in SAIL_PARTS:
            return SAIL_PARTS[item.name][k][0 if main else 1]
        d = table_stat("기본 성능", k)(item)
        base = one_link(item, "기본 재질", "shipBaseMaterial")
        pct = BASE_SAIL_PCT.get(base["item_id"], {}).get(k) if base else None
        if d is None or pct is None:
            return None
        return sail_total(d, pct) if main else 0
    return fn

SHIP_LOAD = ["선실", "필요 선원", "포실", "창고"]

SCHEMA: dict[str, tuple[list[Field], list[Relation]]] = {
    "ship": (
        [
            Field("용도", "enum", "분류", "'전투용 ( 대형2 ?, 범선 )' → 전투용", lambda i: (ship_kind(i) or {}).get("용도")),
            Field("선박 크기", "enum", "분류", "→ 대형2 ('?'는 툴팁 아이콘이라 버림)", lambda i: (ship_kind(i) or {}).get("크기")),
            Field("최대 조타 숙련도", "int", "분류 툴팁", "선박 크기별 고정값(소형1 40 … 대형2 200)",
                  lambda i: SIZE_HELM.get((ship_kind(i) or {}).get("크기")) if i.text("분류") else None),
            Field("추진 방식", "enum", "분류", "→ 범선/갤리 …", lambda i: (ship_kind(i) or {}).get("추진")),
            Field("필요 레벨", "레벨{}", "레벨", "'모험 Lv 15, 교역 Lv 15, 전투 Lv 30' → {모험: 15, …}", lambda i: levels(i.text("레벨"))),
            Field("기본 재질", "→shipBaseMaterial", "기본 재질", "링크 1개", lambda i: one_link(i, "기본 재질", "shipBaseMaterial")),
            Field("건조 일수", "int", "선박 건조", "'건조 일수 : 45 일' → 45", lambda i: (build_info(i) or {}).get("건조 일수")),
            Field("건조 조선 랭크", "int", "선박 건조", "'조선 랭크 : 1, …'이 있을 때만", lambda i: (build_info(i) or {}).get("조선 랭크")),
            Field("건조 조건", "조건{}", "선박 건조", "', 발전도 ?: 52,000, 투자 ?: 필요' → {발전도, 투자} (정수 또는 '필요')",
                  lambda i: (build_info(i) or {}).get("조건")),
            Field("강화 횟수", "int", "강화 횟수", "'7 (기본 강화 : 5, 재강화 : 2)' → 7", lambda i: (upgrades(i) or {}).get("합계")),
            Field("기본 강화", "int", "강화 횟수", "→ 5", lambda i: (upgrades(i) or {}).get("기본")),
            Field("재강화", "int", "강화 횟수", "→ 2", lambda i: (upgrades(i) or {}).get("재강화")),
            *[Field(s, "int", f"기본 성능 표 · {s}", "정수", table_stat("기본 성능", s)) for s in SHIP_STATS],
            *[Field(f"{p}{k}", "int", SAIL_SOURCE, "너도밤나무(100%) 기준. 공지 6척은 공지 값, 나머지는 부돛 0·주돛은 "
                    "기본 재질 값에서 역산한 합계(5의 배수 우선)", sail_part(k, p == "주"))
              for k in ("세로돛", "가로돛") for p in ("주", "부")],
            *[Field(s, "int", f"적재 표 · {s}", "정수", table_stat("적재", s)) for s in SHIP_LOAD],
            Field("강화 상한", "성능{}", "강화 상한 ? 표", "{성능: 상한}", table_stats("강화 상한 ?")),
            Field("부품 슬롯", "부품{}", "선박 부품 표", "{보조돛: 1, 선측포: 1, …}", table_stats("선박 부품")),
            Field("선박 스킬", "스킬×재료[]", "선박 스킬 표", "[스킬, 필요 재료(돛·포문·선박 재료 1·2)]", ship_skills),
            Field("일반 건조 도시", "→city[]", "일반 건조 도시 표", "도시 링크 목록", build_cities),
            Field("특수 건조", "선체×랭크×재질×도시[]", "특수 건조 도시 표", "[선체, 조선 랭크, 기본 재질, 도시[]]", special_builds),
            Field("데코 부위", "text[]", "선박 데코 표", "'Y' 표시된 부위 목록", lambda i: decor_slots(i, "선박 데코")),
            acq_field(),
        ],
        [],
    ),
    "shipSkill": (
        [
            Field("행동력", "int", "행동력", "숫자면 소모 행동력, '자동효과'면 비움", action_cost),
            Field("자동효과", "bool", "행동력", "'자동효과'면 참", lambda i: i.text("행동력") == "자동효과"),
            Field("범위", "enum", "범위", "자신/함대", lambda i: i.text("범위")),
            Field("필요 스킬", "→skill×레벨[]", "필요 스킬", "'관리기술 4, 병기기술 5' → [스킬, 레벨]",
                  lambda i: linked_amounts(i, "필요 스킬", "skill", "스킬", "레벨")),
            Field("전용함 스킬", "가능×재료[]", "전용함 스킬", "'불가능' 또는 재료 목록 → {가능, 재료[]}", exclusive_ship),
            Field("전용함 조선 랭크", "int", "전용함 스킬 표 · 조선 랭크", "정수", exclusive_cost("조선 랭크")),
            Field("전용함 건조증", "int", "전용함 스킬 표 · 전용함 건조증", "'1 장' → 1", exclusive_cost("전용함 건조증")),
        ],
        [Relation("습득 가능 선박", "선박", "선박", "ship", "선박 재료·선박 크기 칸 동반")],
    ),
    "shipMaterial": (
        [
            Field("재료 종류", "enum", "재료 종류", "일반/재질/선체/돛/포문", lambda i: i.text("재료 종류")),
            Field("장착 선박 크기", "enum", "가능", "'선박 크기 : 대형' → 대형 ('전체'면 비움)", lambda i: (material_fit(i) or {}).get("선박 크기")),
            Field("장착 추진 방식", "enum", "가능", "'추진 방식 : 갤리' → 갤리", lambda i: (material_fit(i) or {}).get("추진 방식")),
            Field("성능 범위", "성능×최소~최대{}", "내구도·세로돛 … 속성", "'0 ~ 20' → {최소, 최대, 기대(중간값)}", material_ranges),
            Field("선박 기본 재질", "→shipBaseMaterial", "선박 기본 재질", "링크 1개", lambda i: one_link(i, "선박 기본 재질", "shipBaseMaterial")),
            Field("선박 스킬 재료", "→shipSkill[]", "선박 스킬 재료", "이 재료로 붙일 수 있는 선박 스킬 링크 목록",
                  lambda i: many_links(i, "선박 스킬 재료", "shipSkill")),
            memorial(), no_trade(), acq_field(),
        ],
        [Relation("특수 건조 선박", "특수 건조 재료", "선박", "ship", "'랭크' 칸 동반")],
    ),
    "shipBaseMaterial": (
        [
            Field("내구도(%)", "int", "내구도", "'141 %' → 141", percent("내구도")),
            Field("세로돛(%)", "int", "세로돛", "'96 %' → 96", percent("세로돛")),
            Field("가로돛(%)", "int", "가로돛", "'96 %' → 96", percent("가로돛")),
            Field("일반 건조", "bool", "일반 건조", "'Y'면 참", lambda i: i.text("일반 건조") == "Y"),
            Field("선박 재료", "→shipMaterial[]", "선박 재료", "링크 목록", lambda i: many_links(i, "선박 재료", "shipMaterial")),
        ],
        [],
    ),
    "gradePerformance": (
        [
            Field("선박 크기", "enum", "선박 크기", "소형/중형/대형", lambda i: i.text("선박 크기")),
            Field("선박 형식", "enum", "선박 형식", "7종", lambda i: i.text("선박 형식")),
            Field("그레이드", "int", "그레이드", "1~8", lambda i: plain_int(i, "그레이드")),
            Field("누적 수치", "성능{}", "누적 수치 ? 표 + 누적 수치 창고", "{성능: 값}", grade_totals),
        ],
        [],
    ),
    "gradeBonus": (
        [
            Field("분류", "enum", "분류", "기본 성능/옵션 스킬/보조 성능/선박 부품", lambda i: i.text("분류")),
            Field("선박 스킬", "→shipSkill", "선박 스킬", "링크 1개", lambda i: one_link(i, "선박 스킬", "shipSkill")),
            Field("선박 스킬 증가", "int", "선박 스킬 증가", "정수", lambda i: plain_int(i, "선박 스킬 증가")),
            Field("성능 강화", "종류×크기{}", "성능 강화 표", "{종류: {소형1: 40, …}}", grade_boosts),
        ],
        [],
    ),
    "cannon": (
        [
            Field("포 위치", "enum", "분류", "선측포/선수포/선미포", lambda i: i.text("분류")),
            Field("포탄 종류", "enum", "포탄 종류", "8종", lambda i: i.text("포탄 종류")),
            *[Field(s, "int", s, "정수", (lambda s: lambda i: plain_int(i, s))(s))
              for s in ["내구도", "관통력", "사정거리", "포탄속도", "작렬범위", "장전속도"]],
            memorial(), acq_field(),
        ],
        [Relation("변성연금", "변성연금", "정책", "transmutation")],
    ),
    "studdingSail": (
        [
            Field("돛 종류", "enum", "분류", "복합돛/세로돛/가로돛", lambda i: i.text("분류")),
            Field("내구도", "int", "내구도", "정수", lambda i: plain_int(i, "내구도")),
            *[Field(s, "int", s, "'+ 10' / '- 1' → 부호 있는 정수", signed(s)) for s in ["세로돛", "가로돛", "선회"]],
            memorial(), no_trade(), acq_field(),
        ],
        [Relation("변성연금", "변성연금", "정책", "transmutation")],
    ),
    "figurehead": (
        [
            *[Field(s, "int", s, "정수", (lambda s: lambda i: plain_int(i, s))(s))
              for s in ["내구도", "포탄 회피", "피로 경감", "선원들 장악", "재해 수호"]],
            Field("사용효과", "→itemEffect[]", "사용효과", "링크 목록", lambda i: many_links(i, "사용효과")),
            memorial(), acq_field(),
        ],
        [Relation("변성연금", "변성연금", "정책", "transmutation")],
    ),
    "extraArmor": (
        [
            Field("내구도", "int", "내구도", "정수", lambda i: plain_int(i, "내구도")),
            Field("장갑", "int", "장갑", "'+ 11' → 11", signed("장갑")),
            Field("항해속도", "int", "항해속도", "'- 10' → -10", signed("항해속도")),
            memorial(), no_trade(), acq_field(),
        ],
        [Relation("변성연금", "변성연금", "정책", "transmutation")],
    ),
    "specialEquipment": (
        [
            Field("효과", "text", "효과", "원문(특수공격(화염)/장전 방해 …)", lambda i: i.text("효과")),
            *[Field(s, "int", s, "정수", (lambda s: lambda i: plain_int(i, s))(s))
              for s in ["내구도", "화력", "사정거리", "방열속도", "백병전지원", "접현 효과", "충돌공격", "내탄방어", "내화방어"]],
            Field("사정범위", "enum", "사정범위", "좁음/보통/넓음", lambda i: i.text("사정범위")),
            *[Field(s, "int", s, "'+ 3' → 3", signed(s)) for s in ["세로돛", "가로돛"]],
            acq_field(),
        ],
        [],
    ),
    "sailorEquipment": (
        [
            Field("내구도", "int", "내구도", "정수", lambda i: plain_int(i, "내구도")),
            *[Field(s, "int", s, "'+ 8' / '- 1' → 부호 있는 정수", signed(s)) for s in ["세로돛", "가로돛", "선회", "내파", "장갑"]],
            Field("장비효과", "→equippedEffect×수치[]", "장비효과", "'향초 지식 10' → [효과, 수치]",
                  lambda i: linked_amounts(i, "장비효과", "equippedEffect", "효과", "수치")),
            memorial(), acq_field(),
        ],
        [],
    ),
    "crest": (
        [memorial(), acq_field()],
        [],
    ),
    "shipDecor": (
        [
            Field("장착 부위", "text[]", "장비 부분 표 + '장비 부분 X' 속성", "'Y' 표시된 부위 목록",
                  lambda i: decor_slots(i, "장비 부분", "장비 부분 ")),
            memorial(), acq_field(),
        ],
        [],
    ),
}

ACQ_CATEGORIES = [s for s, (fields, _) in SCHEMA.items() if any(f.name == "획득처" for f in fields)]

# ---------------------------------------------------------------------------
# 교차 검증
# ---------------------------------------------------------------------------


def cross_checks(items) -> list[tuple[str, int, int, list[str]]]:
    results = []

    def check(title, pairs):
        bad = [m for ok, m in pairs if not ok]
        results.append((title, len(pairs), len(bad), bad[:5]))

    check("획득처 '판매NPC' = 판매NPC 판매 표", seller_pairs(items, ACQ_CATEGORIES))

    # 선박의 선박 스킬 ⇔ 선박 스킬의 습득 가능 선박
    skill_ships = {s.item_id: {l["item_id"] for l in table_links(s, "선박", "선박", "ship")} for s in items["shipSkill"].values()}
    pairs = []
    for sh in items["ship"].values():
        for row in safe(lambda: ship_skills(sh)) or []:
            if isinstance(row["스킬"], dict) and row["필요 재료"]:
                pairs.append((sh.item_id in skill_ships.get(row["스킬"]["item_id"], set()),
                              f"{sh.name}: 스킬 '{row['스킬']['name']}'의 선박 목록에 없음"))
    check("선박의 재료 스킬 → 선박 스킬의 습득 가능 선박", pairs)
    ship_skill_set = {sh.item_id: {r["스킬"]["item_id"] for r in safe(lambda: ship_skills(sh)) or [] if isinstance(r["스킬"], dict)}
                      for sh in items["ship"].values()}
    pairs = [(sid in ship_skill_set.get(ship_id, set()), f"{items['shipSkill'][sid].name}: 선박 '{items['ship'][ship_id].name if ship_id in items['ship'] else ship_id}'의 스킬 표에 없음")
             for sid, ships in skill_ships.items() for ship_id in ships]
    check("선박 스킬의 습득 가능 선박 → 선박의 스킬 표", pairs)

    # 기본 재질 ⇔ 선박재료의 선박 기본 재질
    mat_base = {m.item_id: (safe(lambda: one_link(m, "선박 기본 재질", "shipBaseMaterial")) or {}).get("item_id")
                for m in items["shipMaterial"].values()}
    pairs = [(mat_base.get(l["item_id"]) == b.item_id, f"{b.name}: 재료 '{l.get('text')}'의 기본 재질이 다름")
             for b in items["shipBaseMaterial"].values() for l in b.links("선박 재료", "shipMaterial")]
    check("기본 재질의 선박 재료 ⇔ 선박재료의 선박 기본 재질", pairs)

    # 장비효과: 장비품 ∪ 선원장비가 모든 장비효과를 덮는지 (아이템 그룹에서 29종이 장비품에 없었음)
    effects = {x["효과"]["item_id"] for cat in ("equipment", "sailorEquipment") for it in items[cat].values()
               for x in safe(lambda: linked_amounts(it, "장비효과", "equippedEffect", "효과", "수치")) or []}
    pairs = [(e.item_id in effects, f"장비효과 '{e.name}'을 가진 장비·선원장비 없음") for e in items["equippedEffect"].values()]
    check("장비효과마다 장비품 또는 선원장비가 있음", pairs)
    return results


def ship_sections(items) -> list[str]:
    out = ["", "## 교차 검증", "", "같은 사실이 두 곳에 기록된 경우 서로 맞는지 확인했다.", "",
           "| 검사 | 검사 건수 | 불일치 | 예시 |", "|---|---:|---:|---|"]
    for title, n, bad, ex in cross_checks(items):
        out.append(f"| {title} | {n:,} | {'**' + str(bad) + '**' if bad else 0} | {cell('<br>'.join(ex), 400) if ex else '–'} |")
    return out


def main() -> None:
    build_report(GROUP, SCHEMA, OUTPUT, "draft_ship_schema.py", DECISIONS, OPEN_QUESTIONS,
                 extra_slugs=("sellerNpc", "equipment", "equippedEffect"), extra_sections=ship_sections,
                 prepare=prepare_ship)


if __name__ == "__main__":
    main()
