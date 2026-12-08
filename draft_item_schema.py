#!/usr/bin/env python3
# 아이템 그룹 15개 카테고리의 정제 스키마 초안(기본 속성 + 파싱 규칙)을 원본 데이터에 적용해 검증 보고서를 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python draft_item_schema.py [출력파일]   # 기본: 정제-스키마-초안-아이템.md

DB는 읽기만 한다. 공통 헬퍼·확정 규칙(시대 eras, 두캇 가격 등)은 schema_draft.py에 있고, 여기에는 아이템 그룹 고유의
규칙(수치 붙은 링크, 필요 표 분해, 생산품, 획득처 통합)만 둔다.
"""
import re
import sys
from collections import Counter, defaultdict

from schema_draft import (
    Field, Item, ParseError, Relation, build_report, cell, eras, int_with_unit, load_items, many_links, one_link,
    no_tip, plain_int, ref, safe, show, table_links,
)

OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "정제-스키마-초안-아이템.md"
GROUP = "아이템"

DECISIONS = [
    "(앞 그룹에서 확정) 두캇 가격은 숫자만 저장하고 'N 두캇'으로 표시, 시대는 (세기, 기) 목록, '?'(툴팁 아이콘 자리)는 지운다.",
    "아이템샵은 유료 아이템이라 가격을 원(현금) 그대로 '가격(원)'에 둔다 — 두캇과 섞지 않는다.",
    "레시피 필요 조건의 '소비 공헌도?', '투자 ?: N' 등의 '?'는 툴팁 아이콘 자리라 지운다 → '소비 공헌도', '투자: N'(2026-11-14 사용자 확인).",
    "장비 장착 조건 '명성'은 어느 명성인지 표시가 없어 '필요 명성' 숫자로만 둔다.",
    "'지역/장소/랭크' 획득처는 종류 **채집/조달**로 표기하고, 채집인지 조달인지 나중에 고를 수 있게 '채집 구분' 칸을 비워 둔다.",
    "랭크 없이 필드·해역만 있는 '분류/지역/장소' 획득처(62건)도 채집/조달로 같이 정리한다(데이터가 없거나 다른 조건일 수 있음, "
    "'분류'(필드/해역)는 상세에 남김).",
    "무기 종류 '곤봉 지팡이'는 원본 그대로 하나의 분류(지팡이·곤봉·망치 61개).",
    "장비효과별 장비 목록은 장비 쪽 '장비효과' 속성에서 거꾸로 만든다(장비효과 페이지 표는 72건만 실림, 전부 일치).",
    "레시피 생산 획득처는 레시피 생산품에서도 가져와 합친다. 아이템 '획득 방법' 표에 없던 레시피는 **'원본 표에 없음'** 표시를 "
    "붙이고 생산 결과(성공/대성공/실패)를 상세에 남긴다.",
]
OPEN_QUESTIONS: list[str] = []

# ---------------------------------------------------------------------------
# 아이템 그룹 고유 규칙
# ---------------------------------------------------------------------------

NUM_AFTER = re.compile(r"\s*\+?\s*(-?[\d,]+)")


def linked_amounts(item: Item, label: str, category: str, key: str, value: str):
    """'사교 +3, 항해기술 +1' / '항해 속도 상승 8' / '물자 감소 억제 + 1 PT' → [{key: 참조, value: 수치}].
    링크 표시 텍스트 바로 뒤의 숫자를 그 링크의 수치로 본다. 원본에 수치가 없으면(보이저 재킷 (육지 이동속도)) 수치는 None."""
    t = item.text(label)
    if t is None:
        return None
    found = item.links(label, category)
    if not found:
        raise ParseError(f"{category} 링크 없음: {t!r}")
    out, pos = [], 0
    for l in found:
        idx = t.find(l.get("text") or "", pos)
        if idx < 0:
            raise ParseError(f"'{l.get('text')}' 위치 못 찾음: {t!r}")
        end = idx + len(l.get("text") or "")
        m = NUM_AFTER.match(t, end)
        out.append({key: ref(l), value: int(m.group(1).replace(",", "")) if m else None})
        pos = m.end() if m else end
    return out


def trade_blocked(item: Item):
    """'특징: 거래 불가'만 있다 → 거래 불가면 True, 속성이 없으면 False."""
    t = item.text("특징")
    if t is None:
        return False
    if t != "거래 불가":
        raise ParseError(f"'거래 불가' 외 값: {t!r}")
    return True


def split_category(item: Item, prefix: str):
    """'전투 육상 전투' → ('전투', '육상 전투'), '음식' → ('음식', None). prefix로 시작하면 뒤를 세부 분류로."""
    t = item.text("분류")
    if t is None:
        return None
    if t.startswith(prefix + " "):
        return {"분류": prefix, "세부": t[len(prefix) + 1:]}
    return {"분류": t, "세부": None}


TRADE_KINDS = {"식료품", "기호품", "공업품", "의약품", "향신료", "조미료", "직물", "보석", "향료", "광석", "공예품", "섬유",
               "염료", "주류", "가축", "무기류", "미술품", "총포류", "잡화", "귀금속"}


def trade_category(item: Item):
    """'카테고리 2 기호품' → {카테고리: 2, 품목: 기호품}."""
    t = item.text("분류")
    if t is None:
        return None
    m = re.fullmatch(r"카테고리 ([1-4]) (.+)", t)
    if not m or m.group(2) not in TRADE_KINDS:
        raise ParseError(f"교역품 분류 해석 불가: {t!r}")
    return {"카테고리": int(m.group(1)), "품목": m.group(2)}


def cell_amounts(c: dict, key: str, categories: set[str] | None = None, qty: str = "수량") -> list[dict]:
    """표 셀 '포탄 70, 강철 130, 예지의 대포 1'(링크 3개) → [{key: 참조, 수량}]. 쉼표 조각과 링크가 1:1이어야 한다."""
    text = c.get("text", "")
    segs = [s.strip() for s in text.split(",") if s.strip()]
    links = [l for l in c.get("links", []) if categories is None or l.get("category") in categories]
    if len(segs) != len(links):
        # 이름에 쉼표가 있거나('타한인 (지도,녹색허리띠)') 수량에 천 단위 쉼표('맥주 1,000')가 있으면 쉼표로 못 자른다 →
        # 링크 표시 텍스트 위치를 기준으로 바로 뒤 숫자를 수량으로 본다
        out, pos = [], 0
        for l in links:
            idx = text.find(l.get("text") or "", pos)
            if idx < 0:
                raise ParseError(f"링크 '{l.get('text')}' 위치를 못 찾음: {text!r}")
            end = idx + len(l.get("text") or "")
            m = re.match(r"\s+(\d[\d,]*)(?![\d가-힣])", text[end:])
            out.append({key: ref(l), qty: int(m.group(1).replace(",", "")) if m else None})
            pos = end + (m.end() if m else 0)
        return out
    out = []
    for seg, l in zip(segs, links):
        m = re.search(r"\s(\d[\d,]*)(?:\s*\*)?$", seg)  # '공예 13 *'처럼 뒤에 붙은 '*' 표시는 무시
        out.append({key: ref(l), qty: int(m.group(1).replace(",", "")) if m else None})
    return out


def need_rows(item: Item) -> dict[str, list[dict]]:
    """'필요' 표(종류, 내용) → {종류: [내용 셀]}."""
    rows: dict[str, list[dict]] = defaultdict(list)
    for headers, table_rows in item.tables.get("필요", []):
        if headers[:2] != ["종류", "내용"]:
            raise ParseError(f"필요 표 헤더가 다름: {headers}")
        for r in table_rows:
            rows[r[0].get("text", "")].append(r[1])
    return rows


def need_skills(item: Item):
    cells = need_rows(item).get("스킬")
    return [x for c in cells for x in cell_amounts(c, "스킬", {"skill"}, qty="레벨")] if cells else None


def need_materials(item: Item):
    cells = need_rows(item).get("재료")
    return [x for c in cells for x in cell_amounts(c, "아이템")] if cells else None


RECIPE_OTHER_NEEDS = {"소비 공헌도?", "기타", "소피아", "도시", "시대", "호칭"}


def need_others(item: Item, allowed: set[str]):
    """스킬·재료 외 필요 조건 → [{종류, 내용(원문), 대상(링크)}]. 시대는 eras()로."""
    rows = need_rows(item)
    out = []
    for kind, cells in rows.items():
        if kind in ("스킬", "재료"):
            continue
        if kind not in allowed:
            raise ParseError(f"정의되지 않은 필요 종류: {kind!r}")
        for c in cells:
            row = {"종류": no_tip(kind), "내용": no_tip(c.get("text", "")) or ""}
            if kind == "시대":
                row["시대"] = eras(c.get("text"))
            if c.get("links"):
                row["대상"] = ref(c["links"][0])
            out.append(row)
    return out or None


def products(item: Item):
    """'생산품' 표(결과, 생산품, 수량) → [{결과, 아이템, 최소, 최대}]. 수량 '1 ~ 2'는 범위."""
    out = []
    for headers, table_rows in item.tables.get("생산품", []):
        for r in table_rows:
            cells = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            q = cells.get("수량", {}).get("text", "").strip()
            m = re.fullmatch(r"(\d+)(?:\s*~\s*(\d+))?", q)
            if not m:
                raise ParseError(f"수량 형식 아님: {q!r}")
            links = cells.get("생산품", {}).get("links", [])
            out.append({"결과": cells.get("결과", {}).get("text"),
                        "아이템": ref(links[0]) if links else cells.get("생산품", {}).get("text"),
                        "최소": int(m.group(1)), "최대": int(m.group(2) or m.group(1))})
    return out or None


def production_npcs(item: Item, table: str):
    """레시피 'NPC' / 레시피책 '생산 NPC' 표 → [{장소, NPC, 시대}]. NPC 열은 링크 없는 이름(길드관리국원 등)."""
    out = []
    for headers, table_rows in item.tables.get(table, []):
        for r in table_rows:
            cells = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            place = cells.get("장소", {})
            out.append({"장소": [ref(l) for l in place.get("links", [])] or place.get("text"),
                        "NPC": cells.get("NPC", {}).get("text"),
                        "시대": eras(cells["시대"].get("text")) if "시대" in cells else None})
    return out or None


EQUIP_PARTS = {"몸", "머리", "장신구", "다리", "팔", "도구"}


def equip_part(item: Item):
    t = item.text("분류")
    if t is None:
        return None
    if t in EQUIP_PARTS:
        return {"부위": t, "무기 종류": None}
    if t.startswith("무기 "):
        return {"부위": "무기", "무기 종류": t[3:]}
    raise ParseError(f"장비 분류 해석 불가: {t!r}")


EQUIP_NEEDS = {"명성", "성별", "직업 계열", "작위", "호칭", "악명"}


def equip_need(item: Item, kind: str, as_int: bool = False, link: bool = False):
    rows = need_rows(item)
    if set(rows) - EQUIP_NEEDS:
        raise ParseError(f"정의되지 않은 장착 조건: {set(rows) - EQUIP_NEEDS}")
    cells = rows.get(kind)
    if not cells:
        return None
    c = cells[0]
    if as_int:
        return int(c["text"].replace(",", ""))
    if link:
        if not c.get("links"):
            raise ParseError(f"{kind} 링크 없음: {c.get('text')!r}")
        return ref(c["links"][0])
    return c.get("text")


def furniture_storage(item: Item):
    """'수납 교역품 + 2' → 수납 칸 2 (수납 종류는 분류와 같아야 한다)."""
    t = item.text("설치 효과")
    if t is None:
        return None
    m = re.fullmatch(r"수납 (.+) \+ (\d+)", t)
    if not m:
        raise ParseError(f"'수납 X + n' 형식 아님: {t!r}")
    if m.group(1) != item.text("분류"):
        raise ParseError(f"수납 종류 '{m.group(1)}' ≠ 분류 '{item.text('분류')}'")
    return int(m.group(2))


def job_rows(item: Item):
    """추천장 '직업' 표(직업, 필요, 우대 스킬) → [{직업, 필요 레벨{모험: 2, 합계: 2}, 우대 스킬[]}]."""
    out = []
    for headers, table_rows in item.tables.get("직업", []):
        for r in table_rows:
            cells = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            need = {}
            for part in [p.strip() for p in cells.get("필요", {}).get("text", "").split(",") if p.strip()]:
                m = re.fullmatch(r"(\S+) Lv (\d+)", part)
                if not m:
                    raise ParseError(f"'X Lv N' 형식 아님: {part!r}")
                need[m.group(1)] = int(m.group(2))
            jobs = cells.get("직업", {}).get("links", [])
            out.append({"직업": ref(jobs[0]) if jobs else cells.get("직업", {}).get("text"), "필요 레벨": need,
                        "우대 스킬": [ref(l) for l in cells.get("우대 스킬", {}).get("links", [])]})
    return out or None


def shop_sales(item: Item, table: str = "판매"):
    """'판매기간 / 수량 / 가격' 표 → [{시작, 종료, 수량, 가격(원)}]. 가격 단위 '원'은 현금(유료 아이템, 확정)."""
    out = []
    for headers, table_rows in item.tables.get(table, []):
        for r in table_rows:
            cells = {h: r[k].get("text", "").strip() for k, h in enumerate(headers) if k < len(r)}
            m = re.fullmatch(r"(\d{4}-\d\d-\d\d) ~ ?(\d{4}-\d\d-\d\d)?", cells.get("판매기간", ""))
            if not m:
                raise ParseError(f"판매기간 형식 아님: {cells.get('판매기간')!r}")
            won = None
            if cells.get("가격"):
                pm = re.fullmatch(r"([\d,]+) 원", cells["가격"])
                if not pm:
                    raise ParseError(f"'N 원' 형식 아님: {cells['가격']!r}")
                won = int(pm.group(1).replace(",", ""))
            out.append({"시작": m.group(1), "종료": m.group(2), "수량": int(cells["수량"]) if cells.get("수량") else None,
                        "가격(원)": won})
    return out or None


def contents(item: Item):
    """소비품 '아이템' 표(아이템, 수량[, 세트]) → [{아이템, 수량, 세트}] — 상자·교환권을 쓰면 나오는 것."""
    out = []
    for headers, table_rows in item.tables.get("아이템", []):
        for r in table_rows:
            cells = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            links = cells.get("아이템", {}).get("links", [])
            q = cells.get("수량", {}).get("text", "").replace(",", "").strip()
            out.append({"아이템": ref(links[0]) if links else cells.get("아이템", {}).get("text"),
                        "수량": int(q) if q.isdigit() else (q or None),
                        "세트": cells.get("세트", {}).get("text") == "세트"})
    return out or None


# '획득 방법' 표 헤더 모양 → (획득 종류, 출처 열). 헤더 순서는 무시한다.
ACQ_KINDS: dict[frozenset, tuple[str, str | None]] = {
    frozenset(h): v for h, v in [
        (("판매 NPC", "지역", "장소"), ("판매NPC", "장소")),
        (("판매 NPC", "장소"), ("판매NPC", "장소")),
        (("레시피 책", "레시피", "스킬", "재료"), ("레시피 생산", "레시피")),
        (("정책", "기본소재", "스킬", "재료"), ("변성연금", "정책")),
        (("아이템",), ("아이템 사용", "아이템")),
        (("퀘스트", "목적지"), ("퀘스트", "퀘스트")),
        (("퀘스트",), ("퀘스트", "퀘스트")),
        (("목적지", "침몰선"), ("침몰선", "침몰선")),
        (("목적지", "보물지도"), ("보물지도", "보물지도")),
        (("육상 NPC", "필드"), ("육상NPC", "육상 NPC")),
        (("육상 NPC", "특징", "필드"), ("육상NPC", "육상 NPC")),
        (("해상 NPC", "함대 수", "해역"), ("해상NPC", "해상 NPC")),
        (("해상 NPC", "함대 수"), ("해상NPC", "해상 NPC")),
        (("해상 NPC", "함대 수", "특징", "해역"), ("해상NPC", "해상 NPC")),
        (("분류", "난이도", "가나돌"), ("가나돌", "가나돌")),
        (("획득 방법", "유적 던전"), ("유적 던전", "유적 던전")),
        (("분류", "메모리얼 앨범", "보상 NPC"), ("메모리얼 앨범 보상", "메모리얼 앨범")),
        (("지역", "도시", "도시 인물"), ("도시 인물", "도시 인물")),
        (("지역", "도시", "투자"), ("투자 답례", "도시")),
        (("지역", "도시", "거래"), ("거래 답례", "도시")),
        (("지역", "장소", "랭크"), ("채집/조달", "장소")),
        (("분류", "지역", "장소"), ("채집/조달", "장소")),
        (("판매기간", "수량", "가격"), ("아이템샵", None)),
        (("판매기간", "수량"), ("아이템샵", None)),
        (("판매기간", "가격"), ("아이템샵", None)),
        (("테마", "위치", "레거시"), ("레거시", "레거시")),
        (("시설", "개인 농장"), ("개인 농장", "개인 농장")),
    ]
}


# 출처 열에 다른 링크(퀘스트 셀의 스킬·도시, 보물지도 셀의 스킬)가 섞이는 종류 → 출처로 인정할 카테고리
ACQ_SOURCE_ONLY = {"퀘스트": {"quest"}, "보물지도": {"treasureMap"}, "침몰선": {"shipwreck"}}


def acquisition(item: Item):
    """'획득 방법' 표들 → [{종류, 출처[], 상세{열: 원문}}]. 헤더 모양으로 종류를 정한다."""
    out = []
    for headers, table_rows in item.tables.get("획득 방법", []):
        kind = ACQ_KINDS.get(frozenset(headers))
        if kind is None:
            raise ParseError(f"모르는 획득 방법 표 모양: {headers}")
        name, key = kind
        for r in table_rows:
            cells = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            out.append({"종류": name,
                        "출처": [ref(l) for l in cells.get(key, {}).get("links", [])
                               if name not in ACQ_SOURCE_ONLY or l.get("category") in ACQ_SOURCE_ONLY[name]] if key else [],
                        "상세": {h: no_tip(c.get("text")) for h, c in cells.items() if h != key and no_tip(c.get("text"))}})
            if name == "채집/조달":
                out[-1]["채집 구분"] = None  # 채집인지 조달인지 사용자가 나중에 고른다(2026-11-14 결정)
    # 레시피 생산품에서 가져온 레시피 — 원본 획득 방법 표에 없던 것만 표시를 붙여 추가(2026-11-14 결정)
    listed = {s["item_id"] for r in out if r["종류"] == "레시피 생산" for s in r["출처"]}
    for made in RECIPE_MADE.get((item.category, item.item_id), []):
        if made["레시피"]["item_id"] not in listed:
            out.append({"종류": "레시피 생산", "출처": [made["레시피"]], "상세": {"결과": "·".join(made["결과"])},
                        "원본 표에 없음": True})
    return out or None


RECIPE_MADE: dict[tuple[str, int], list[dict]] = {}  # (카테고리, item_id) → [{레시피, 결과[]}] (prepare에서 채움)


def load_recipe_made(db) -> None:
    """레시피 생산품 → 생산품별로 그걸 만드는 레시피와 결과(성공/대성공/실패) 목록."""
    for rc in sorted(load_items(db, ["recipe"])["recipe"].values(), key=lambda r: r.item_id):
        for p in safe(lambda: products(rc)) or []:
            if not isinstance(p["아이템"], dict):
                continue
            rows = RECIPE_MADE.setdefault((p["아이템"]["category"], p["아이템"]["item_id"]), [])
            row = next((r for r in rows if r["레시피"]["item_id"] == rc.item_id), None)
            if row is None:
                rows.append({"레시피": {"category": "recipe", "item_id": rc.item_id, "name": rc.name}, "결과": [p["결과"]]})
            elif p["결과"] not in row["결과"]:
                row["결과"].append(p["결과"])


def acq_field():
    return Field("획득처", "획득처[]", "획득 방법 표", "헤더 모양으로 종류를 정하고 출처 링크 + 나머지 열 원문", acquisition,
                 "종류별 집계는 '획득처' 섹션")


def memorial():
    return Field("메모리얼 앨범", "→memorialAlbum[]", "메모리얼 앨범", "링크 목록",
                 lambda i: many_links(i, "메모리얼 앨범", "memorialAlbum"))


def no_trade():
    return Field("거래 불가", "bool", "특징", "'거래 불가'면 참, 없으면 거짓", trade_blocked)


SCHEMA: dict[str, tuple[list[Field], list[Relation]]] = {
    "equipment": (
        [
            Field("장비 부위", "enum", "분류", "'무기 X'는 부위 무기 + 무기 종류 X", lambda i: (equip_part(i) or {}).get("부위")),
            Field("무기 종류", "enum", "분류", "'무기 검' → 검", lambda i: (equip_part(i) or {}).get("무기 종류")),
            Field("내구도", "int", "내구도", "정수", lambda i: plain_int(i, "내구도")),
            Field("공격력", "int", "공격력", "정수", lambda i: plain_int(i, "공격력")),
            Field("방어력", "int", "방어력", "정수", lambda i: plain_int(i, "방어력")),
            Field("복장예절", "int", "복장예절", "정수", lambda i: plain_int(i, "복장예절")),
            Field("변장도", "int", "변장도", "정수", lambda i: plain_int(i, "변장도")),
            Field("스킬 보너스", "→skill×수치[]", "스킬", "'사교 +3, 항해기술 +1' → [스킬, +수치]",
                  lambda i: linked_amounts(i, "스킬", "skill", "스킬", "수치")),
            Field("장비효과", "→equippedEffect×수치[]", "장비효과", "'항해 속도 상승 8' → [효과, 수치]",
                  lambda i: linked_amounts(i, "장비효과", "equippedEffect", "효과", "수치")),
            Field("사용효과", "→itemEffect|skill[]", "사용효과", "링크 목록", lambda i: many_links(i, "사용효과")),
            Field("성별", "enum", "필요 표 · 성별", "남성/여성", lambda i: equip_need(i, "성별")),
            Field("필요 명성", "int", "필요 표 · 명성", "정수(어느 명성인지 표시 없음, 확정)", lambda i: equip_need(i, "명성", as_int=True)),
            Field("필요 악명", "int", "필요 표 · 악명", "정수", lambda i: equip_need(i, "악명", as_int=True)),
            Field("직업 계열", "enum", "필요 표 · 직업 계열", "전투/모험/교역", lambda i: equip_need(i, "직업 계열")),
            Field("필요 작위", "→courtRank", "필요 표 · 작위", "링크 1개", lambda i: equip_need(i, "작위", link=True)),
            Field("필요 호칭", "→title|courtRank", "필요 표 · 호칭", "링크 1개", lambda i: equip_need(i, "호칭", link=True)),
            memorial(), no_trade(), acq_field(),
        ],
        [Relation("변성연금", "변성연금", "정책", "transmutation", "이 장비를 기본소재로 쓰는 변성연금")],
    ),
    "consumable": (
        [
            Field("분류", "enum", "분류", "'전투 X'는 분류 전투 + 세부 X", lambda i: (split_category(i, "전투") or {}).get("분류")),
            Field("세부 분류", "enum", "분류", "'전투 육상 전투' → 육상 전투", lambda i: (split_category(i, "전투") or {}).get("세부")),
            Field("사용효과", "→itemEffect|skill[]", "사용효과", "링크 목록(대부분 아이템효과, 일부 스킬)", lambda i: many_links(i, "사용효과")),
            Field("사용효과 원문", "text", "사용효과", "수치('행동력 회복 35')가 붙어 있어 원문도 보관", lambda i: i.text("사용효과")),
            Field("내용물", "아이템×수량[]", "아이템 표", "상자·교환권을 쓰면 나오는 아이템", contents),
            Field("애완동물", "→pet[]", "애완동물", "링크 목록", lambda i: many_links(i, "애완동물", "pet")),
            memorial(), no_trade(), acq_field(),
        ],
        [],
    ),
    "tradeGoods": (
        [
            Field("교역품 카테고리", "int", "분류", "'카테고리 2 기호품' → 2", lambda i: (trade_category(i) or {}).get("카테고리")),
            Field("품목 종류", "enum", "분류", "'카테고리 2 기호품' → 기호품(20종)", lambda i: (trade_category(i) or {}).get("품목")),
            Field("문화권", "→culture", "문화권", "링크 1개(특산 교역품)", lambda i: one_link(i, "문화권", "culture")),
            memorial(), no_trade(), acq_field(),
        ],
        [],
    ),
    "recipe": (
        [
            Field("생산 분류", "enum", "분류", "봉제/주조/공예/조리/연금술/보관/언어학", lambda i: i.text("분류")),
            Field("레시피 책", "→recipeBook", "레시피 책", "링크 1개", lambda i: one_link(i, "레시피 책", "recipeBook")),
            Field("자택생산", "bool", "자택생산", "'Y'면 참", lambda i: i.text("자택생산") == "Y"),
            Field("필요 스킬", "→skill×레벨[]", "필요 표 · 스킬", "'봉제 13' → [스킬, 레벨]", need_skills),
            Field("재료", "아이템×수량[]", "필요 표 · 재료", "'포탄 70, 강철 130' → [아이템, 수량]", need_materials),
            Field("기타 조건", "조건[]", "필요 표 · 그 외", "소비 공헌도/기타/소피아/도시/시대/호칭 — 원문 + 링크(툴팁 '?' 제거)",
                  lambda i: need_others(i, RECIPE_OTHER_NEEDS)),
            Field("생산품", "결과×아이템×수량[]", "생산품 표", "[결과(성공/대성공/실패), 아이템, 최소~최대]", products),
            Field("생산 NPC", "장소×NPC[]", "NPC 표", "[장소 링크, NPC 이름, 시대]", lambda i: production_npcs(i, "NPC")),
        ],
        [],
    ),
    "recipeBook": (
        [
            Field("생산 분류", "enum", "분류", "봉제/공예/주조/조리/통합/보관/연금술/언어학", lambda i: i.text("분류")),
            Field("생산 NPC", "장소×NPC[]", "생산 NPC 표", "[장소 링크, NPC 이름, 시대]", lambda i: production_npcs(i, "생산 NPC")),
            acq_field(),
        ],
        [Relation("수록 레시피", "레시피", "레시피", "recipe")],
    ),
    "transmutation": (
        [
            Field("정책", "enum", "정책", "12종", lambda i: i.text("정책")),
            Field("기본소재", "→*", "기본소재", "링크 1개(링크 없으면 아래 '기본소재 분류')",
                  lambda i: ref(i.links("기본소재")[0]) if i.links("기본소재") else None),
            Field("기본소재 분류", "text", "기본소재", "'장비품'·'대포'처럼 특정 아이템이 아닌 분류(링크 없음)",
                  lambda i: i.text("기본소재") if i.text("기본소재") and not i.links("기본소재") else None),
            Field("필요 스킬", "→skill×레벨[]", "필요 표 · 스킬", "'연금술 11, 공예 11'", need_skills),
            Field("재료", "아이템×수량[]", "필요 표 · 재료", "[아이템, 수량]", need_materials),
            Field("소피아", "int", "필요 표 · 소피아", "정수",
                  lambda i: int(need_rows(i)["소피아"][0]["text"].replace(",", "")) if need_rows(i).get("소피아") else None),
            Field("생산품", "결과×아이템×수량[]", "생산품 표", "[결과, 아이템, 최소~최대]", products),
            acq_field(),
        ],
        [],
    ),
    "furniture": (
        [
            Field("수납 종류", "enum", "분류", "7종", lambda i: i.text("분류")),
            Field("수납 증가", "int", "설치 효과", "'수납 X + n' → n (X = 수납 종류 확인)", furniture_storage),
            memorial(), acq_field(),
        ],
        [],
    ),
    "ornament": (
        [
            Field("제작 의뢰", "bool", "획득", "'제작 의뢰'면 참", lambda i: i.text("획득") == "제작 의뢰"),
            Field("제작자", "enum", "제작자", "조각가/대장장이/꽃 파는 아가씨/꽃 파는 부인", lambda i: i.text("제작자")),
            Field("제작 비용", "두캇", "비용", "'n 두캇' → 숫자만", lambda i: int_with_unit(i, "비용", "두캇")),
            Field("제작 도시", "→city[]", "도시", "링크 목록", lambda i: many_links(i, "도시", "city")),
            Field("설치 효과", "→installationEffect×PT[]", "설치 효과", "'X + 1 PT' → [효과, PT]",
                  lambda i: linked_amounts(i, "설치 효과", "installationEffect", "효과", "PT")),
            memorial(), acq_field(),
        ],
        [Relation("필요 발견물", "발견물 카드", "발견물 카드", "discovery", "카드 포인트·발견 방법 열 동반")],
    ),
    "certificate": (
        [
            Field("분류", "enum", "분류", "교역/모험/전투", lambda i: i.text("분류")),
            Field("직업", "직업×필요 레벨[]", "직업 표", "[직업, {모험: 2, 합계: 2}, 우대 스킬]", job_rows),
            acq_field(),
        ],
        [],
    ),
    "tarotCard": (
        [
            Field("효과", "text", "효과", "원문", lambda i: i.text("효과")),
            Field("요약", "text", "요약", "원문", lambda i: i.text("요약")),
        ],
        [Relation("입수 NPC", "입수 NPC", "도시 인물", "cityNpc")],
    ),
    "itemEffect": (
        [
            Field("분류", "enum", "분류", "'전투 X'는 분류 전투 + 세부 X", lambda i: (split_category(i, "전투") or {}).get("분류")),
            Field("세부 분류", "enum", "분류", "'전투 해상 전투' → 해상 전투", lambda i: (split_category(i, "전투") or {}).get("세부")),
            Field("관련 스킬", "→skill[]", "스킬", "링크 목록", lambda i: many_links(i, "스킬", "skill")),
        ],
        [Relation("효과 아이템", "효과 아이템", "아이템", "*", "'종류' 열(소비품/장비품/선수상…) 동반")],
    ),
    "equippedEffect": (
        [
            Field("범위", "enum", "범위", "자신/함대", lambda i: i.text("범위")),
            Field("장비품", "→equipment×수치[]", "장비품의 '장비효과' 속성", "장비 쪽에서 거꾸로 모음(효과 페이지 표는 일부만 실림)",
                  lambda i: EFFECT_EQUIPS.get(i.item_id), "장비효과 수치 큰 순"),
        ],
        [Relation("선원 장비", "선원 장비", "선원 장비", "sailorEquipment", "선박 그룹에서 다시 확인")],
    ),
    "installationEffect": (
        [Field("범위", "enum", "범위", "자신/함대", lambda i: i.text("범위"))],
        [Relation("장식품", "장식품", "장식품", "ornament", "'효과 수치' 열(PT) 동반")],
    ),
    "protection": (
        [Field("효과", "text", "효과", "원문(자유 서술)", lambda i: i.text("효과"))],
        [],
    ),
    "itemShop": (
        [
            Field("분류", "enum", "분류", "기타/부가서비스/경험치·숙련도/항해", lambda i: i.text("분류")),
            Field("아이템", "→*", "아이템", "링크 1개(소비품/장비품/문장)", lambda i: ref(i.links("아이템")[0]) if i.links("아이템") else None),
            Field("판매 이력", "기간×수량×가격(원)[]", "판매 표", "[시작, 종료, 수량, 가격(원)]", shop_sales),
        ],
        [],
    ),
}

# ---------------------------------------------------------------------------
# 그룹 고유 섹션: 획득처 통합 + 교차 검증
# ---------------------------------------------------------------------------

ACQ_CATEGORIES = [s for s, (fields, _) in SCHEMA.items() if any(f.name == "획득처" for f in fields)]


def acquisition_section(items) -> list[str]:
    kinds, src_cats, cats = Counter(), defaultdict(Counter), defaultdict(Counter)
    samples: dict[str, tuple[str, dict]] = {}
    fails = 0
    for slug in ACQ_CATEGORIES:
        for it in items[slug].values():
            rows = safe(lambda: acquisition(it))
            if rows is None and it.tables.get("획득 방법"):
                fails += 1
            for r in rows or []:
                kinds[r["종류"]] += 1
                cats[r["종류"]][slug] += 1
                src_cats[r["종류"]].update(s["category"] for s in r["출처"])
                samples.setdefault(r["종류"], (it.name, r))
    out = [
        "", "## 획득처 (정제 후)", "",
        "아이템 상세의 '획득 방법' 표는 헤더 모양이 26가지인데, 같은 뜻끼리 묶으면 아래 종류가 된다. 각 행은 "
        "**종류 + 출처 링크(판매NPC·레시피·퀘스트 등) + 나머지 열 원문**으로 저장한다.", "",
        f"- 획득처 행 {sum(kinds.values()):,}건 · 모르는 표 모양 때문에 실패한 항목 {fails}건", "",
        "| 종류 | 행 수 | 아이템 카테고리 | 출처 링크 대상 | 예시 |", "|---|---:|---|---|---|",
    ]
    for kind, n in kinds.most_common():
        name, r = samples[kind]
        ex = f"{name} ← {show(r['출처']) if r['출처'] else '–'} · " + ", ".join(f"{k} {v}" for k, v in r["상세"].items())
        out.append(f"| {kind} | {n:,} | {', '.join(f'{c} {k}' for c, k in cats[kind].most_common(4))} | "
                   f"{', '.join(f'{c} {k}' for c, k in src_cats[kind].most_common(3)) or '–'} | {cell(ex, 90)} |")
    return out


def seller_pairs(items, categories: list[str]) -> list[tuple[bool, str]]:
    """획득처 '판매NPC' 출처 = 그 항목을 '판매 아이템' 표에 가진 판매NPC 집합인지(항목마다 한 쌍). 다른 그룹도 쓴다."""
    sold_by: dict[tuple, set] = defaultdict(set)
    for npc in items["sellerNpc"].values():
        for headers, rows in npc.tables.get("판매 아이템", []):
            if "아이템" in headers:
                col = headers.index("아이템")
                for r in rows:
                    for l in (r[col].get("links", []) if col < len(r) else []):
                        sold_by[(l["category"], l["item_id"])].add(npc.item_id)
    pairs = []
    for slug in categories:
        for it in items[slug].values():
            acq = {s["item_id"] for r in (safe(lambda: acquisition(it)) or []) if r["종류"] == "판매NPC"
                   for s in r["출처"] if s["category"] == "sellerNpc"}
            npc = sold_by.get((slug, it.item_id), set())
            if acq or npc:
                pairs.append((acq == npc, f"{it.name}: 획득처에만 {len(acq - npc)}명, 판매NPC 표에만 {len(npc - acq)}명"))
    return pairs


def cross_checks(items) -> list[tuple[str, int, int, list[str]]]:
    results = []

    def check(title, pairs):
        bad = [m for ok, m in pairs if not ok]
        results.append((title, len(pairs), len(bad), bad[:5]))

    # 1. 획득처 '판매NPC' ⇔ 판매NPC '판매 아이템' 표
    pairs = seller_pairs(items, ACQ_CATEGORIES)
    check("획득처 '판매NPC' = 판매NPC 판매 표", pairs)

    # 2. 획득처 '레시피 생산' ⇔ 레시피 생산품
    made_by: dict[tuple, set] = defaultdict(set)
    for rc in items["recipe"].values():
        for p in safe(lambda: products(rc)) or []:
            if isinstance(p["아이템"], dict):
                made_by[(p["아이템"]["category"], p["아이템"]["item_id"])].add(rc.item_id)
    pairs = []
    for slug in ACQ_CATEGORIES:
        for it in items[slug].values():
            acq = {s["item_id"] for r in (safe(lambda: acquisition(it)) or []) if r["종류"] == "레시피 생산"
                   and not r.get("원본 표에 없음") for s in r["출처"] if s["category"] == "recipe"}
            made = made_by.get((slug, it.item_id), set())
            if acq:
                pairs.append((acq <= made, f"{it.name}: 레시피 생산품에 없는 레시피 {len(acq - made)}개"))
    check("획득처 '레시피 생산' ⊂ 레시피 생산품", pairs)
    added = sum(1 for c in ACQ_CATEGORIES for it in items[c].values() for r in (safe(lambda: acquisition(it)) or [])
                if r.get("원본 표에 없음"))
    results.append(("(참고) 레시피 생산품에서 가져와 추가한 레시피 획득처('원본 표에 없음')", added, 0, ["원본 획득 방법 표 누락분 보완"]))

    # 3. 레시피의 레시피 책 ⇔ 레시피책의 수록 레시피
    book_of = {rc.item_id: (safe(lambda: one_link(rc, "레시피 책", "recipeBook")) or {}).get("item_id") for rc in items["recipe"].values()}
    pairs = []
    for bk in items["recipeBook"].values():
        for l in table_links(bk, "레시피", "레시피", "recipe"):
            pairs.append((book_of.get(l["item_id"]) == bk.item_id, f"{bk.name}: 수록 '{l.get('text')}'의 레시피 책이 다름"))
    check("레시피책 수록 레시피 ⇔ 레시피의 레시피 책", pairs)

    # 4. 장비 장비효과 ⇔ 장비효과의 장비품 표
    effects_of = {eq.item_id: {x["효과"]["item_id"] for x in safe(lambda: linked_amounts(eq, "장비효과", "equippedEffect", "효과", "수치")) or []}
                  for eq in items["equipment"].values()}
    pairs = [(e.item_id in effects_of.get(l["item_id"], set()), f"{e.name}: 표의 '{l.get('text')}'에 그 효과 없음")
             for e in items["equippedEffect"].values() for l in table_links(e, "장비품", "장비품", "equipment")]
    check("장비효과의 장비품 표 → 장비의 장비효과", pairs)
    listed = sum(len(table_links(e, "장비품", "장비품", "equipment")) for e in items["equippedEffect"].values())
    results.append(("(참고) 장비효과를 가진 장비 중 장비효과 쪽 표에 실린 수", sum(1 for v in effects_of.values() if v), 0,
                    [f"표에 실린 장비 {listed}건뿐 — 장비효과 → 장비 목록은 장비 쪽에서 역으로 만든다(확정)"]))

    # 5. 장식품 설치 효과 ⇔ 설치효과의 장식품 표
    pairs = []
    effect_orn = {e.item_id: {l["item_id"] for l in table_links(e, "장식품", "장식품", "ornament")} for e in items["installationEffect"].values()}
    for o in items["ornament"].values():
        for x in safe(lambda: linked_amounts(o, "설치 효과", "installationEffect", "효과", "PT")) or []:
            pairs.append((o.item_id in effect_orn.get(x["효과"]["item_id"], set()),
                          f"{o.name}: 설치 효과 '{x['효과']['name']}' 표에 없음"))
    check("장식품 설치 효과 → 설치효과의 장식품 표", pairs)
    return results


def item_sections(items) -> list[str]:
    out = ["", "## 교차 검증", "",
           "같은 사실이 두 곳에 기록된 경우 서로 맞는지 확인했다.", "",
           "| 검사 | 검사 건수 | 불일치 | 예시 |", "|---|---:|---:|---|"]
    for title, n, bad, ex in cross_checks(items):
        out.append(f"| {title} | {n:,} | {'**' + str(bad) + '**' if bad else 0} | {cell('<br>'.join(ex), 400) if ex else '–'} |")
    return out + acquisition_section(items)


EFFECT_EQUIPS: dict[int, list[dict]] = {}  # 장비효과 item_id → [{장비, 수치}] (prepare에서 채움)


def load_effect_equips(db) -> None:
    """장비효과별 장비 목록을 장비 쪽 '장비효과' 속성에서 거꾸로 만든다."""
    for eq in load_items(db, ["equipment"])["equipment"].values():
        for x in safe(lambda: linked_amounts(eq, "장비효과", "equippedEffect", "효과", "수치")) or []:
            EFFECT_EQUIPS.setdefault(x["효과"]["item_id"], []).append(
                {"장비": {"category": "equipment", "item_id": eq.item_id, "name": eq.name}, "수치": x["수치"]})
    for rows in EFFECT_EQUIPS.values():
        rows.sort(key=lambda r: (r["수치"] is None, -(r["수치"] or 0), r["장비"]["name"]))  # 수치 없는 장비는 뒤로


def main() -> None:
    build_report(GROUP, SCHEMA, OUTPUT, "draft_item_schema.py", DECISIONS, OPEN_QUESTIONS,
                 extra_slugs=("sellerNpc",), extra_sections=item_sections, prepare=prepare)


def prepare(db) -> None:
    load_effect_equips(db)
    load_recipe_made(db)


if __name__ == "__main__":
    main()
