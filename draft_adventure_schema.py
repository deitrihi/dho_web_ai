#!/usr/bin/env python3
# 모험 그룹 14개 카테고리의 정제 스키마 초안(기본 속성 + 파싱 규칙)을 원본 데이터에 적용해 검증 보고서를 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python draft_adventure_schema.py [출력파일]   # 기본: 정제-스키마-초안-모험.md

DB는 읽기만 한다. 획득처·재료 셀·내용물(아이템 그룹), 종류/내용 표(인물 그룹), 시대 eras()·NPC 위치 경로(공통) 규칙을
가져다 쓴다. 퀘스트 참조 표기 '[퀘스트] 모험 | 이름 ( 6 탐색 4, … ) - 도시'는 핵심 링크(퀘스트·보물지도 등)만 뽑는다
(스킬·도시는 그 퀘스트 자체에 있는 정보).
"""
import re
import sys
from collections import defaultdict

from draft_item_schema import ACQ_KINDS, acq_field, cell_amounts, contents, load_recipe_made, memorial
from schema_draft import (
    Field, Item, ParseError, Relation, build_report, cell, eras, int_with_unit, map_source, no_tip, npc_location,
    one_link, plain_int, ref, safe, table_links, xy,
)

OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "정제-스키마-초안-모험.md"
GROUP = "모험"

# 보물지도 '획득 방법' 표에만 있는 모양 — 아이템 그룹 획득처 분류에 추가('지역/필드'는 필드 탐색, 사용자 확인)
ACQ_KINDS.update({
    frozenset(("지역", "필드")): ("필드 탐색", "필드"),
    frozenset(("필드", "육상 NPC")): ("육상NPC", "육상 NPC"),
    frozenset(("필드", "특징", "육상 NPC")): ("육상NPC", "육상 NPC"),
})

DECISIONS = [
    "(앞 그룹에서 확정) 시대 eras(), 두캇 숫자만 저장, '?'(툴팁 아이콘 자리)는 구조화 값에서 지움(공략·진행 대사의 진짜 물음표는 그대로), "
    "트레져박스 가격은 원(유료), 획득처 통합.",
    "퀘스트·발견물 등의 '공략'·'진행'·'모험기'는 사람이 쓴 자유 서술이라 원문 그대로 둔다.",
    "퀘스트 '이미지', 발견물 '난이도'는 원본이 전부 빈 값(크롤링 때 아이콘이 빠짐) — 칸을 만들지 않는다.",
    "퀘스트 난이도(1~10)는 자기 페이지에서는 비어 있어, 다른 페이지의 퀘스트 참조 '[퀘스트] 모험 | 이름 ( 8 …)'의 첫 숫자로 채운다"
    "(사용자 확인). 참조가 없는 퀘스트는 비움.",
    "퀘스트 특징은 쉼표 목록(한 번만 가능/협회 스킬/희귀/에피소드). 발견물 분류는 대분류 + 소분류, 논전콤보 분류는 효과 종류 + 효과.",
    "보물지도 '지역/필드' 획득처는 '필드 탐색'으로 따로 둔다(채집/조달과 합치지 않음, 사용자 확인).",
    "연속 퀘스트는 앞 단계를 해야 다음 단계가 뜬다 — 자기 자신도 순서대로 두고, 바로 앞 단계를 필요 조건 '선행 퀘스트'로 넣는다"
    "(없어진 항해자 양성학교 모험·군인과정 체인은 제외, 사용자 확인).",
]
OPEN_QUESTIONS: list[str] = []

# ---------------------------------------------------------------------------
# 모험 그룹 고유 규칙
# ---------------------------------------------------------------------------


def refs_of(item: Item, label: str, categories: set[str]):
    """속성 링크 중 지정 카테고리만(퀘스트 참조 표기의 스킬·도시 링크 제외). 원문이 있는데 링크가 없으면 빈 목록."""
    if item.text(label) is None:
        return None
    return [ref(l) for l in item.links(label) if l.get("category") in categories]


def quest_kind(item: Item, part: int):
    """'[ 모험 ] 일반' → (모험, 일반)."""
    t = item.text("분류")
    if t is None:
        return None
    m = re.fullmatch(r"\[ (\S+) \] (.+)", t)
    if not m:
        raise ParseError(f"퀘스트 분류 형식 아님: {t!r}")
    return m.group(part)


def flags(item: Item):
    """'한 번만 가능 ?, 희귀?' → ['한 번만 가능', '희귀'] (툴팁 '?' 제거, '?' 단독 항목은 버림)."""
    t = item.text("특징")
    if t is None:
        return None
    return [x for x in (no_tip(p) for p in t.split(",")) if x] or None


def attr_amounts(item: Item, label: str, key: str = "아이템"):
    """속성 '밀가루 10, 목재 20' → [{아이템, 수량}] (재료 셀 규칙)."""
    t = item.text(label)
    if t is None:
        return None
    return cell_amounts({"text": t, "links": item.links(label)}, key)


def reward(item: Item):
    """퀘스트 '보상' 표 → {보상금, 경험치, 명성, 아이템[], 호칭, 테크닉, 이민자}."""
    out = {}
    for headers, rows in item.tables.get("보상", []):
        for r in rows:
            kind, c = r[0].get("text", ""), r[1]
            t = c.get("text", "")
            if kind == "두캇":
                # '보상금 : 365,000 두캇 , 선금 : 50,000 두캇' / '선금 : 400 두캇'만 / '7,560 두캇'(이름 없음 = 보상금)
                parts = re.findall(r"(?:(보상금|선금) : )?([\d,]+) 두캇", t)
                if not parts or re.sub(r"(?:(?:보상금|선금) : )?[\d,]+ 두캇|\s|,", "", t):
                    raise ParseError(f"보상금 형식 아님: {t!r}")
                for name, v in parts:
                    out[name or "보상금"] = int(v.replace(",", ""))
            elif kind == "경험치":
                for k, v in re.findall(r"(보고시 경험치|보고시 명성 \?|발견 경험치|카드 획득 경험치) ?: ([\d,]+)", t):
                    out[k.replace(" ?", "").replace("보고시 ", "보고 ")] = int(v.replace(",", ""))
            elif kind == "아이템":
                out["아이템"] = cell_amounts(c, "아이템")
            elif kind in ("호칭", "테크닉", "변성연금"):
                out[kind] = ref(c["links"][0]) if c.get("links") else t
            elif kind == "소피아":
                out["소피아"] = int(t.replace(",", ""))
            else:
                out[kind] = t
    return out or None


def reward_part(key: str):
    return lambda i: (reward(i) or {}).get(key)


def need_skills_table(item: Item):
    """'필요' 표의 스킬 행 → [{스킬, 레벨}] (레벨 없는 '고고학'은 레벨 None)."""
    out = []
    for headers, rows in item.tables.get("필요", []):
        for r in rows:
            if r[0].get("text") == "스킬":
                out += cell_amounts(r[1], "스킬", {"skill"}, qty="레벨")
    return out or None


def need_others(item: Item):
    """'필요' 표의 스킬 외 행 → [{종류, 내용(원문), 대상[]}] — 선행 발견/퀘스트는 발견물·퀘스트 링크를 대상으로."""
    out = []
    for headers, rows in item.tables.get("필요", []):
        for r in rows:
            kind = r[0].get("text", "")
            if kind == "스킬":
                continue
            row = {"종류": no_tip(kind), "내용": no_tip(r[1].get("text", "")) or "",
                   "대상": [ref(l) for l in r[1].get("links", []) if l.get("category") != "skill"]}
            if kind == "시대":
                row["시대"] = eras(row["내용"])
            out.append(row)
    return out or None


# 연속 퀘스트 바로 앞 단계를 필요 조건에 넣을 때의 종류(원본 '선행 발견/퀘스트'와 구분)
CHAIN_PREREQ_KIND = "선행 퀘스트"
# 선행 퀘스트를 만들지 않는 체인 — 이 이름이 체인 원문에 있으면 건너뛴다(없어진 항해자 양성학교 모험·군인과정, 사용자 확인)
CHAIN_PREREQ_SKIP = ("항해자 양성학교 모험과정졸업시험", "항해자 양성학교 해군과정 졸업시험")


def chain_slots(item: Item):
    """'연속 퀘스트' 원문 → 줄 순서대로 퀘스트 참조, 자기 자신 줄은 자기 참조. 원문이 없으면 None.
    자기 줄은 이름이 아니라 '퀘스트 링크가 없는 줄'로 찾는다(같은 이름의 퀘스트가 여럿 있어서)."""
    text = item.text("연속 퀘스트")
    if text is None:
        return None
    starts = [0] + [m.end() for m in re.finditer("\n", text)]
    slots: list[dict | None] = [None] * len(starts)
    pos = 0
    for l in item.links("연속 퀘스트", "quest"):
        i = text.find(l.get("text") or "", pos)
        if i < 0:
            raise ParseError(f"연속 퀘스트 링크 위치 못 찾음: {l!r}")
        pos = i + len(l["text"])
        slots[sum(1 for s in starts if s <= i) - 1] = ref(l)
    lines = text.split("\n")
    empty = [n for n, s in enumerate(slots) if s is None and lines[n].strip()]
    if len(empty) != 1:
        raise ParseError(f"연속 퀘스트 자기 줄이 {len(empty)}개: {text!r}")
    slots[empty[0]] = {"category": "quest", "item_id": item.item_id, "name": item.name}
    return [s for s in slots if s is not None]


def chain_prev(item: Item):
    """연속 퀘스트에서 바로 앞 단계 퀘스트 참조. 첫 단계·제외 체인·해석 실패면 None."""
    text = item.text("연속 퀘스트")
    if text is None or any(name in text for name in CHAIN_PREREQ_SKIP):
        return None
    try:
        slots = chain_slots(item)
    except ParseError:
        return None
    i = next(n for n, s in enumerate(slots) if s["item_id"] == item.item_id)
    return slots[i - 1] if i > 0 else None


def quest_needs(item: Item):
    """퀘스트 필요 조건 = '필요' 표의 스킬 외 행 + 연속 퀘스트 바로 앞 단계(이미 선행 발견/퀘스트에 있으면 빼고)."""
    out = need_others(item) or []
    prev = chain_prev(item)
    if prev and not any(t.get("item_id") == prev["item_id"] and t.get("category") == "quest"
                        for c in out if c["종류"] == "선행 발견/퀘스트" for t in c["대상"]):
        out.append({"종류": CHAIN_PREREQ_KIND, "내용": prev["name"] or "", "대상": [prev]})
    return out or None


def split_head(item: Item, part: int, heads: list[str] | None = None):
    """'유물 역사유물' → (유물, 역사유물). heads가 있으면 그 접두어로 자른다(여러 단어 접두어용)."""
    t = item.text("분류")
    if t is None:
        return None
    if heads:
        head = next((h for h in heads if t.startswith(h + " ")), None)
        if head is None:
            raise ParseError(f"분류 접두어 없음: {t!r}")
        return head if part == 1 else t[len(head) + 1:]
    head, _, rest = t.partition(" ")
    return head if part == 1 else (rest or None)


def method_kind(item: Item):
    """발견 방법 '[유적 던전] 룩소르 신전 심계층' → 유적 던전."""
    t = item.text("발견 방법")
    if t is None:
        return None
    m = re.match(r"\[([^\]]+)\]", t)
    return m.group(1).strip() if m else None


def coords_in(text: str | None):
    """'… (12983, 3729)' / '× 12983, 3729 + - 지도 출처 : 루아노' → {x, y}, 좌표 없으면 None."""
    if text is None or not re.search(r"\d+, \d+", text):
        return None
    return xy(text)


def map_src(label: str):
    return lambda i: map_source(i.text(label)) if i.text(label) and "지도 출처" in i.text(label) else None


def floors(item: Item):
    """'1 층 ~ 3 층' → {최소 1, 최대 3}."""
    t = item.text("층")
    if t is None:
        return None
    m = re.fullmatch(r"(\d+) 층 ~ (\d+) 층", t)
    if not m:
        raise ParseError(f"층 형식 아님: {t!r}")
    return {"최소": int(m.group(1)), "최대": int(m.group(2))}


def path_last(label: str):
    """링크 경로('카이로 건너편 기자지방 기자피라미드 유적 내부')의 마지막 링크 = 실제 위치."""
    return lambda i: (npc_location(i, label) or {}).get("위치")


def roman_sales(item: Item):
    """유적던전 '판매 아이템' 표(분류, 아이템, 수량, 로마 코인) → [{아이템, 수량, 로마 코인}]."""
    out = []
    for headers, rows in item.tables.get("판매 아이템", []):
        for r in rows:
            c = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            links = c.get("아이템", {}).get("links", [])
            coin = re.fullmatch(r"([\d,]+) 개", c.get("로마 코인", {}).get("text", "").strip())
            if not coin:
                raise ParseError(f"로마 코인 형식 아님: {c.get('로마 코인', {}).get('text')!r}")
            out.append({"아이템": ref(links[0]) if links else c.get("아이템", {}).get("text"),
                        "수량": int(c["수량"]["text"].replace(",", "")) if c.get("수량", {}).get("text") else None,
                        "로마 코인": int(coin.group(1).replace(",", ""))})
    return out or None


def sale_period(item: Item):
    t = item.text("판매기간")
    if t is None:
        return None
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d) ~ ?(\d{4}-\d\d-\d\d)?", t)
    if not m:
        raise ParseError(f"판매기간 형식 아님: {t!r}")
    return {"시작": m.group(1), "종료": m.group(2)}


def won(item: Item):
    t = item.text("가격")
    if t is None:
        return None
    m = re.fullmatch(r"([\d,]+) 원", t)
    if not m:
        raise ParseError(f"'N 원' 형식 아님: {t!r}")
    return int(m.group(1).replace(",", ""))


def combos(item: Item):
    """레거시 '추천 조합' 표 → [{레거시 피스, 획득 방법, 상세, 조합[번호]}] — 'Y'가 표시된 조합 번호 목록."""
    out = []
    for headers, rows in item.tables.get("추천 조합", []):
        for r in rows:
            c = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            piece = c.get("레거시 피스", {}).get("links", [])
            out.append({"레거시 피스": ref(piece[0]) if piece else c.get("레거시 피스", {}).get("text"),
                        "획득 방법": no_tip(c.get("획득 방법", {}).get("text")),
                        "상세": no_tip(c.get("획득 방법 상세", {}).get("text")),
                        "조합": [int(h) for h in headers if h.isdigit() and c.get(h, {}).get("text") == "Y"]})
    return out or None


def album_items(item: Item):
    """메모리얼 앨범 '항목' 표 → [{아이템, 부연 설명}]."""
    out = []
    for headers, rows in item.tables.get("항목", []):
        for r in rows:
            c = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            links = c.get("아이템", {}).get("links", [])
            out.append({"아이템": ref(links[0]) if links else c.get("아이템", {}).get("text"),
                        "부연 설명": c.get("부연 설명", {}).get("text") or None})
    return out or None


QUEST_REFS = {"quest", "treasureMap"}
DEBATE_KINDS = ["포인트 보너스", "특수 효과", "자신 강화", "상대 약화", "양쪽 강화", "양쪽 약화", "카드 공개"]

SCHEMA: dict[str, tuple[list[Field], list[Relation]]] = {
    "quest": (
        [
            Field("계열", "enum", "분류", "'[ 모험 ] 일반' → 모험", lambda i: quest_kind(i, 1)),
            Field("종류", "enum", "분류", "'[ 모험 ] 일반' → 일반(일반/추구/전직/칙명 …)", lambda i: quest_kind(i, 2)),
            Field("난이도", "int", "다른 페이지의 퀘스트 참조", "'[퀘스트] 모험 | 이름 ( 8 …'의 첫 숫자(1~10)",
                  lambda i: QUEST_DIFFICULTY.get(i.item_id), "참조 없는 퀘스트는 비움"),
            Field("기한(일)", "int", "기한", "'30 일' → 30", lambda i: int_with_unit(i, "기한", "일")),
            Field("의뢰 장소", "→city[]", "의뢰 장소", "도시 링크 목록", lambda i: refs_of(i, "의뢰 장소", {"city"})),
            Field("목적지", "→city|field|sea|dungeon", "목적지", "링크 1개(마지막)",
                  lambda i: ref(i.links("목적지")[-1]) if i.links("목적지") else None),
            Field("발견물", "→discovery", "발견물", "링크 1개", lambda i: one_link(i, "발견물", "discovery")),
            Field("크로노 퀘스트", "시대[]", "크로노 퀘스트", "eras()", lambda i: eras(i.text("크로노 퀘스트"))),
            Field("특징", "text[]", "특징", "쉼표 목록(툴팁 '?' 제거)", flags),
            Field("준비 아이템", "아이템×수량[]", "준비 아이템", "'밀가루 10' → [아이템, 수량]", lambda i: attr_amounts(i, "준비 아이템")),
            Field("필요 스킬", "→skill×레벨[]", "필요 표 · 스킬", "[스킬, 레벨]", need_skills_table),
            Field("필요 조건", "조건[]", "필요 표 · 그 외 + 연속 퀘스트",
                  "선행 발견/퀘스트·명성·입항허가·국적 … [종류, 내용, 대상[]] + 연속 퀘스트 바로 앞 단계(선행 퀘스트)", quest_needs),
            Field("보상금", "두캇", "보상 표 · 두캇", "'보상금 : 56,000 두캇' → 56000", reward_part("보상금")),
            Field("선금", "두캇", "보상 표 · 두캇", "', 선금 : 50,000 두캇' → 50000", reward_part("선금")),
            Field("보고 경험치", "int", "보상 표 · 경험치", "'보고시 경험치 : 60' → 60", reward_part("보고 경험치")),
            Field("보고 명성", "int", "보상 표 · 경험치", "'보고시 명성 ?: 48' → 48", reward_part("보고 명성")),
            Field("보상 아이템", "아이템×수량[]", "보상 표 · 아이템", "[아이템, 수량]", reward_part("아이템")),
            Field("보상 호칭", "→title", "보상 표 · 호칭", "링크 1개", reward_part("호칭")),
            Field("보상 테크닉", "→technic", "보상 표 · 테크닉", "링크 1개", reward_part("테크닉")),
            Field("이민자", "text", "보상 표 · 이민자", "원문('농산, 사회')", reward_part("이민자")),
            Field("연결 지도/퀘스트", "→quest|treasureMap[]", "연결 지도/퀘스트", "참조 표기에서 퀘스트·보물지도 링크만",
                  lambda i: refs_of(i, "연결 지도/퀘스트", QUEST_REFS)),
            Field("연속 퀘스트", "→quest[]", "연속 퀘스트", "순서대로 퀘스트 링크, 자기 자신도 제자리에", chain_slots),
            Field("공략", "text", "공략", "원문", lambda i: i.text("공략")),
            Field("진행", "text", "진행", "원문(대사·진행 서술)", lambda i: i.text("진행")),
        ],
        [Relation("렐릭 피스", "렐릭 피스", "렐릭 피스", "relicClue", "테마·렐릭 칸 동반")],
    ),
    "discovery": (
        [
            Field("대분류", "enum", "분류", "'유물 역사유물' → 유물", lambda i: split_head(i, 1)),
            Field("소분류", "enum", "분류", "→ 역사유물", lambda i: split_head(i, 2)),
            *[Field(n, "int", src, "정수", (lambda src: lambda i: plain_int(i, src))(src))
              for n, src in [("카드 포인트", "카드 포인트"), ("발견 경험치", "발견 경험치"), ("카드 획득 경험치", "카드 획득 경험치"),
                             ("보고 명성", "보고시 명성 ?")]],
            Field("발견 방법 종류", "enum", "발견 방법", "'[유적 던전] …' → 유적 던전", method_kind),
            Field("발견 방법 출처", "→quest|treasureMap[]", "발견 방법", "퀘스트·보물지도 링크만",
                  lambda i: refs_of(i, "발견 방법", QUEST_REFS)),
            Field("발견 방법 원문", "text", "발견 방법", "원문", lambda i: i.text("발견 방법")),
            Field("연결 지도/퀘스트", "→quest|treasureMap[]", "연결 지도/퀘스트", "퀘스트·보물지도 링크만",
                  lambda i: refs_of(i, "연결 지도/퀘스트", QUEST_REFS)),
            Field("좌표", "x,y", "공략", "'× x, y + - 지도 출처 : X'에서 좌표", lambda i: coords_in(i.text("공략"))),
            Field("지도 출처", "text", "공략", "'지도 출처 : X'", map_src("공략")),
        ],
        [Relation("논전 콤보", "논전 콤보", "논전 콤보", "debateCombo"), Relation("장식품", "장식품", "장식품", "ornament")],
    ),
    "shipwreck": (
        [
            Field("해역", "→sea", "목적지", "링크 1개", lambda i: one_link(i, "목적지", "sea")),
            Field("좌표", "x,y", "목적지 / 세계 지도", "'(12983, 3729)' 또는 '× x, y'",
                  lambda i: coords_in(i.text("목적지")) or coords_in(i.text("세계 지도"))),
            Field("지도 출처", "text", "세계 지도", "'지도 출처 : X'", map_src("세계 지도")),
            Field("발견물", "→discovery", "발견물", "링크 1개", lambda i: one_link(i, "발견물", "discovery")),
            Field("필요 스킬", "→skill×레벨[]", "필요 / 필요 표", "'인식 4' → [스킬, 레벨] ('고고학'처럼 레벨 없으면 None)",
                  lambda i: attr_amounts(i, "필요", "스킬") or need_skills_table(i)),
            Field("망망대해 가능", "bool", "특징", "'망망대해 가능'이면 참", lambda i: i.text("특징") == "망망대해 가능"),
        ],
        [Relation("획득 아이템", "획득 아이템", "아이템", "*", "'종류' 칸 동반")],
    ),
    "dungeon": (
        [
            Field("분류", "enum", "분류", "일반/대미궁", lambda i: i.text("분류")),
            Field("층", "최소~최대", "층", "'1 층 ~ 3 층' → {최소, 최대}", floors),
            *[Field(s, "int", s, "정수", (lambda s: lambda i: plain_int(i, s))(s)) for s in ["랭크", "유적 탐험도", "승선권"]],
            Field("입구", "→field|city", "입구", "링크 경로의 마지막", path_last("입구")),
            Field("입구 경로", "→*[]", "입구", "링크 경로 전체", lambda i: (npc_location(i, "입구") or {}).get("경로")),
            Field("필드 지도 출처", "text", "필드 지도", "'지도 출처 : X'", map_src("필드 지도")),
            Field("던전 지도 출처", "text", "유적 던전 지도", "'… 지도 출처 : X'", map_src("유적 던전 지도")),
            Field("입장 조건", "조건[]", "필요 표", "[종류, 내용, 대상[]]", need_others),
            Field("로마 코인 판매", "아이템×수량×로마 코인[]", "판매 아이템 표", "[아이템, 수량, 로마 코인]", roman_sales),
        ],
        [
            Relation("획득 아이템", "획득 아이템", "아이템", "*"),
            Relation("발견물", "발견물", "발견물", "discovery", "'발견 방법' 칸(보스층 완료 등) 동반"),
            Relation("관련 퀘스트", "목적지", "내용", "quest"),
        ],
    ),
    "treasureMap": (
        [
            Field("분류", "enum", "분류", "서고/NPC/육지 재조사/퀘스트/이벤트/기타", lambda i: i.text("분류")),
            Field("서고", "text[]", "서고", "' , ' 구분 도시 이름(원본에 링크 없음)",
                  lambda i: [p.strip() for p in i.text("서고").split(",") if p.strip()] if i.text("서고") else None),
            Field("학문 분야", "enum", "학문 분야", "7종", lambda i: i.text("학문 분야")),
            Field("목적지", "→field|city|sea", "목적지", "링크 1개(마지막)", lambda i: ref(i.links("목적지")[-1]) if i.links("목적지") else None),
            Field("좌표", "x,y", "목적지", "'리스본 앞바다 (15750, 3172)'의 좌표", lambda i: coords_in(i.text("목적지"))),
            Field("발견물", "→discovery", "발견물", "링크 1개", lambda i: one_link(i, "발견물", "discovery")),
            Field("필요 스킬", "→skill×레벨[]", "필요 표 · 스킬", "[스킬, 레벨]", need_skills_table),
            Field("필요 조건", "조건[]", "필요 표 · 그 외", "선행 발견/퀘스트·도시 [종류, 내용, 대상[]]", need_others),
            Field("발견 경험치", "int", "보상 표 · 경험치", "정수", reward_part("발견 경험치")),
            Field("카드 획득 경험치", "int", "보상 표 · 경험치", "정수", reward_part("카드 획득 경험치")),
            Field("보상금", "두캇", "보상 표 · 두캇", "'7,560 두캇' → 7560", reward_part("보상금")),
            Field("보상 아이템", "아이템×수량[]", "보상 표 · 아이템", "[아이템, 수량]", reward_part("아이템")),
            Field("연결 지도/퀘스트", "→quest|treasureMap[]", "연결 지도/퀘스트", "퀘스트·보물지도 링크만",
                  lambda i: refs_of(i, "연결 지도/퀘스트", QUEST_REFS)),
            Field("공략", "text", "공략", "원문", lambda i: i.text("공략")),
            memorial(), acq_field(),
        ],
        [],
    ),
    "treasureBox": (
        [
            Field("판매 기간", "date~date", "판매기간", "'YYYY-MM-DD ~ YYYY-MM-DD'", sale_period),
            Field("가격(원)", "int", "가격", "'2,500 원' → 2500 (유료)", won),
            Field("내용물", "아이템×수량[]", "아이템 표", "[아이템, 수량, 세트]", contents),
        ],
        [],
    ),
    "legacy": (
        [
            Field("위치", "enum", "위치", "7칸(가운데·왼쪽 위 …)", lambda i: i.text("위치")),
            Field("테마", "→legacyTheme", "테마", "링크 1개", lambda i: one_link(i, "테마", "legacyTheme")),
            Field("발견물", "→discovery", "발견물", "링크 1개", lambda i: one_link(i, "발견물", "discovery")),
            Field("목적지", "→field|city", "목적지", "링크 경로의 마지막", path_last("목적지")),
            Field("목적지 원문", "text", "목적지", "원문(툴팁 '?' 제거)", lambda i: no_tip(i.text("목적지"))),
            Field("선행 조건", "→*[]", "필요", "발견물·퀘스트·보물지도 링크", lambda i: refs_of(i, "필요", {"discovery", "quest", "treasureMap"})),
            Field("선행 조건 원문", "text", "필요 내용", "원문", lambda i: i.text("필요 내용")),
            Field("보상 소피아", "int", "보상 표 · 소피아", "정수", reward_part("소피아")),
            Field("보상 아이템", "아이템×수량[]", "보상 표 · 아이템", "[아이템, 수량]", reward_part("아이템")),
            Field("보상 변성연금", "→transmutation", "보상 표 · 변성연금", "링크 1개", reward_part("변성연금")),
            Field("추천 조합", "피스×조합[]", "추천 조합 표", "[레거시 피스, 획득 방법, 상세, 조합 번호[]]", combos),
        ],
        [],
    ),
    "legacyTheme": (
        [
            Field("선행 조건", "→*[]", "필요", "발견물·퀘스트 링크", lambda i: refs_of(i, "필요", {"discovery", "quest", "treasureMap"})),
            Field("선행 조건 원문", "text", "필요 내용", "원문", lambda i: i.text("필요 내용")),
        ],
        [Relation("레거시", "레거시", "레거시", "legacy", "위치·목적지·소피아·획득 아이템 칸 동반"),
         Relation("레거시 피스", "레거시 피스", "레거시 피스", "legacyClue")],
    ),
    "legacyClue": (
        [
            Field("획득 방법", "enum", "획득 방법", "'방문?' → '방문' (툴팁 '?' 제거)", lambda i: no_tip(i.text("획득 방법"))),
            Field("테마", "→legacyTheme", "테마", "링크 1개", lambda i: one_link(i, "테마", "legacyTheme")),
            Field("획득 방법 상세", "text", "획득 방법 상세", "원문", lambda i: i.text("획득 방법 상세")),
            Field("상세 링크", "→*[]", "획득 방법 상세", "링크 목록(퀘스트·필드·레시피 …)",
                  lambda i: [ref(l) for l in i.links("획득 방법 상세")] if i.text("획득 방법 상세") else None),
        ],
        [],
    ),
    "treasureHuntTheme": (
        [
            Field("랭크", "int", "랭크", "정수", lambda i: plain_int(i, "랭크")),
            Field("필요 조건", "조건[]", "필요 표", "시대(eras)·선행 발견/퀘스트·아이템·역사적 사건", need_others),
        ],
        [Relation("렐릭 피스", "렐릭", "렐릭 피스", "relicClue", "랭크·퀘스트 칸 동반")],
    ),
    "relic": (
        [
            Field("테마", "→treasureHuntTheme", "테마", "링크 1개", lambda i: one_link(i, "테마", "treasureHuntTheme")),
            Field("모험기", "text", "모험기", "원문", lambda i: i.text("모험기")),
        ],
        [Relation("렐릭 피스", "렐릭 피스", "렐릭 피스", "relicClue", "랭크·퀘스트 칸 동반")],
    ),
    "relicClue": (
        [
            Field("랭크", "int", "랭크", "정수", lambda i: plain_int(i, "랭크")),
            Field("렐릭", "→relic", "렐릭", "링크 1개", lambda i: one_link(i, "렐릭", "relic")),
            Field("테마", "→treasureHuntTheme", "테마", "링크 1개", lambda i: one_link(i, "테마", "treasureHuntTheme")),
            Field("퀘스트", "→quest", "퀘스트", "퀘스트 링크만", lambda i: one_link(i, "퀘스트", "quest")),
        ],
        [],
    ),
    "debateCombo": (
        [
            Field("효과 종류", "enum", "분류", "포인트 보너스/특수 효과/자신 강화/상대 약화/양쪽 강화·약화/카드 공개",
                  lambda i: split_head(i, 1, DEBATE_KINDS)),
            Field("효과", "text", "분류", "효과 종류 뒤 원문('포인트 +18 & 다음 세트 2배')", lambda i: split_head(i, 2, DEBATE_KINDS)),
            Field("포인트 합계", "int", "포인트 합계", "정수", lambda i: plain_int(i, "포인트 합계")),
        ],
        [Relation("발견물 카드", "발견물 카드", "발견물 카드", "discovery", "카드 포인트·발견 방법 칸 동반")],
    ),
    "memorialAlbum": (
        [
            Field("분류", "enum", "분류", "10종", lambda i: i.text("분류")),
            Field("보상 NPC", "→cityNpc", "보상 NPC", "도시인물 링크", lambda i: one_link(i, "보상 NPC", "cityNpc")),
            Field("보상 도시", "→city", "보상 NPC", "'( 리스본 )' 도시 링크", lambda i: one_link(i, "보상 NPC", "city")),
            Field("보상품", "→*", "보상품", "링크 1개", lambda i: ref(i.links("보상품")[0]) if i.links("보상품") else None),
            Field("항목", "아이템×설명[]", "항목 표", "[아이템, 부연 설명]", album_items),
        ],
        [],
    ),
}

# ---------------------------------------------------------------------------
# 교차 검증
# ---------------------------------------------------------------------------

ALBUM_HOLDERS = ("equipment", "consumable", "tradeGoods", "furniture", "ornament", "cannon", "figurehead", "extraArmor",
                 "studdingSail", "shipMaterial", "sailorEquipment", "crest", "shipDecor")


def cross_checks(items) -> list[tuple[str, int, int, list[str]]]:
    results = []

    def check(title, pairs):
        bad = [m for ok, m in pairs if not ok]
        results.append((title, len(pairs), len(bad), bad[:5]))

    disc_src = {d.item_id: {l["item_id"] for l in d.links("발견 방법")} for d in items["discovery"].values()}
    for cat, title in [("quest", "퀘스트의 발견물 → 발견물의 발견 방법"), ("treasureMap", "보물지도의 발견물 → 발견물의 발견 방법")]:
        pairs = []
        for it in items[cat].values():
            d = safe(lambda: one_link(it, "발견물", "discovery"))
            if d:
                pairs.append((it.item_id in disc_src.get(d["item_id"], set()), f"{it.name}: 발견물 '{d['name']}'의 발견 방법에 없음"))
        check(title, pairs)

    relic_pieces = {r.item_id: {l["item_id"] for l in table_links(r, "렐릭 피스", "렐릭 피스", "relicClue")} for r in items["relic"].values()}
    pairs = []
    for c in items["relicClue"].values():
        r = safe(lambda: one_link(c, "렐릭", "relic"))
        if r:
            pairs.append((c.item_id in relic_pieces.get(r["item_id"], set()), f"{c.name}: 렐릭 '{r['name']}'의 피스 표에 없음"))
    check("렐릭피스의 렐릭 → 렐릭의 피스 표", pairs)

    for cat, table, title in [("legacyClue", "레거시 피스", "레거시피스의 테마 → 테마의 피스 표"),
                              ("legacy", "레거시", "레거시의 테마 → 테마의 레거시 표")]:
        theme_rows = {t.item_id: {l["item_id"] for l in table_links(t, table, table, cat)} for t in items["legacyTheme"].values()}
        pairs = []
        for it in items[cat].values():
            th = safe(lambda: one_link(it, "테마", "legacyTheme"))
            if th:
                pairs.append((it.item_id in theme_rows.get(th["item_id"], set()), f"{it.name}: 테마 '{th['name']}' 표에 없음"))
        check(title, pairs)

    combo_cards = {c.item_id: {l["item_id"] for l in table_links(c, "발견물 카드", "발견물 카드", "discovery")} for c in items["debateCombo"].values()}
    pairs = [(d.item_id in combo_cards.get(l["item_id"], set()), f"{d.name}: 논전콤보 '{l.get('text')}'의 카드 표에 없음")
             for d in items["discovery"].values() for l in table_links(d, "논전 콤보", "논전 콤보", "debateCombo")]
    check("발견물의 논전 콤보 → 논전콤보의 카드 표", pairs)

    holder_album = {(c, i): {l["item_id"] for l in it.links("메모리얼 앨범", "memorialAlbum")}
                    for c in ALBUM_HOLDERS for i, it in items.get(c, {}).items()}
    pairs = []
    for a in items["memorialAlbum"].values():
        for row in safe(lambda: album_items(a)) or []:
            if isinstance(row["아이템"], dict) and row["아이템"]["category"] in ALBUM_HOLDERS:
                key = (row["아이템"]["category"], row["아이템"]["item_id"])
                pairs.append((a.item_id in holder_album.get(key, set()), f"{a.name}: 항목 '{row['아이템']['name']}'의 메모리얼 앨범 속성에 없음"))
    check("메모리얼 앨범 항목 → 아이템의 메모리얼 앨범", pairs)
    return results


def adventure_sections(items) -> list[str]:
    out = ["", "## 교차 검증", "", "같은 사실이 두 곳에 기록된 경우 서로 맞는지 확인했다.", "",
           "| 검사 | 검사 건수 | 불일치 | 예시 |", "|---|---:|---:|---|"]
    for title, n, bad, ex in cross_checks(items):
        out.append(f"| {title} | {n:,} | {'**' + str(bad) + '**' if bad else 0} | {cell('<br>'.join(ex), 400) if ex else '–'} |")
    return out


QUEST_DIFFICULTY: dict[int, int] = {}  # 퀘스트 item_id → 난이도 (prepare에서 채움)


def load_quest_difficulty(db) -> None:
    """모든 원본 속성·표 셀에서 퀘스트 링크 바로 뒤 '( N'을 찾아 그 퀘스트의 난이도로 쓴다(자기 페이지 난이도는 비어 있음).
    한 퀘스트에 다른 값이 나오면 쓰지 않는다(2026-11-14 확인 때 충돌 0건)."""
    import json
    seen: dict[int, set[int]] = defaultdict(set)

    def scan(text: str, links: list[dict]) -> None:
        pos = 0
        for l in links:
            if l.get("category") != "quest":
                continue
            idx = text.find(l.get("text") or "", pos)
            if idx < 0:
                continue
            end = idx + len(l.get("text") or "")
            m = re.match(r"\s*\(\s*(\d+)\b", text[end:])
            if m:
                seen[l["item_id"]].add(int(m.group(1)))
            pos = end

    for text, links in db.execute("SELECT text, links_json FROM raw_attrs WHERE links_json LIKE '%%quest%%'"):
        scan(text or "", json.loads(links or "[]"))
    for (rows,) in db.execute("SELECT rows_json FROM raw_tables WHERE rows_json LIKE '%%quest%%'"):
        for r in json.loads(rows):
            for c in r:
                scan(c.get("text", ""), c.get("links", []))
    QUEST_DIFFICULTY.update({q: next(iter(v)) for q, v in seen.items() if len(v) == 1 and 1 <= next(iter(v)) <= 10})


def prepare(db) -> None:
    load_recipe_made(db)
    load_quest_difficulty(db)


def main() -> None:
    build_report(GROUP, SCHEMA, OUTPUT, "draft_adventure_schema.py", DECISIONS, OPEN_QUESTIONS,
                 extra_slugs=ALBUM_HOLDERS, extra_sections=adventure_sections, prepare=prepare)


if __name__ == "__main__":
    main()
