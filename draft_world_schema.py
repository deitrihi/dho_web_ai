#!/usr/bin/env python3
# 세계 그룹 11개 카테고리의 정제 스키마 초안(기본 속성 + 파싱 규칙)을 원본 데이터에 적용해 검증 보고서를 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python draft_world_schema.py [출력파일]   # 기본: 정제-스키마-초안-세계.md

DB는 읽기만 한다. 공통 헬퍼·파싱 규칙·보고서 엔진은 schema_draft.py에 있고, 여기에는 세계 그룹 고유의
규칙(도시 분류 분리, 해역 경계, 교역품 판매 합집합, 교차 검증)만 둔다.
"""
import re
import sys
from collections import Counter, defaultdict

from schema_draft import (
    Field, Item, ParseError, Relation, amount, build_report, cell, ducat, enum, eras, int_with_unit, list_split,
    many_links, map_source, npc_location, num, one_link, plain_int, price, ref, safe, sale_rows, show_eras, table_links,
    xy,
)

OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "정제-스키마-초안-세계.md"
GROUP = "세계"


def yes_flag(item: Item, label: str):
    """'Y'면 True, 속성 자체가 없으면 False(원본이 Y인 경우만 표기하는 방식). NATION_FLAG_OVERRIDES가 우선."""
    override = NATION_FLAG_OVERRIDES.get(item.name, {}).get(label)
    if override is not None:
        return override
    t = item.text(label)
    if t is None:
        return False
    if t != "Y":
        raise ParseError(f"Y가 아님: {t!r}")
    return True


NATIONS: dict[str, int] = {}  # 국가 이름 → item_id (main에서 채움)
# 원본 분류가 'NPC 국가 본거지'라 어느 나라인지 데이터로 알 수 없는 도시 → 수동 보정표(2026-11-14 사용자 확인)
NPC_CAPITALS = {"스톡홀름": "스웨덴", "제노바": "제노바", "프랑크 프루트": "신성 로마 제국", "상트 페테르부르크": "러시아"}
# 국가 플래그 수동 보정 — 오스만 투르크는 플레이어 국가이면서 NPC 국가(원본엔 둘 다 없음, 2026-11-14 사용자 확인)
NATION_FLAG_OVERRIDES = {"오스만 투르크": {"기본": True, "NPC 국가": True}}

# 보고서 맨 앞에 싣는 결정 사항 / 미정 사항
DECISIONS = [
    "NPC 국가 본거지 4곳의 소속 국가는 수동 보정표로 지정 — 스톡홀름→스웨덴, 제노바→제노바, "
    "프랑크 프루트→신성 로마 제국, 상트 페테르부르크→러시아.",
    "오스만 투르크는 플레이어 국가이면서 NPC 국가 — 원본에 표시가 없어 수동 보정.",
    "해역 경계에서 서쪽 값이 동쪽보다 크면 x축 순환(지도 오른쪽 끝 → 왼쪽 끝)으로 해석.",
    "도시 시설은 특별한 시설만 기록하는 속성 — 교역소 등 없는 내용은 채우지 않는다(원본 그대로).",
    "판매NPC '장소'는 링크 경로이고 마지막 링크가 실제 위치(리마 리마 북동쪽 마추픽추 → 마추픽추, 운대산 서안 → 서안). "
    "위치가 도시면 그 도시의 판매로 본다.",
    "도시 교역품 판매 = 판매NPC 목록 + 도시 판매 표 합집합. 교역품을 파는 판매NPC는 이름과 상관없이 역할 '교역품 상인'.",
    "게임 화폐는 두캇 하나 — 가격은 숫자만 저장하고 보여줄 때 'N 두캇'으로 표시.",
    "입항허가는 도시별 값을 그대로 사용(해역 그룹과 달라도 정답).",
    "문화권 그룹은 지역(region)과 연결하지 않고 별도 분류로 둔다.",
    "가격 없는 교역품(410행)은 물물교환 등으로 사는 품목일 수 있어 원본 그대로 비워 둔다.",
    "시대는 (세기, 기)로 이루어지고 한 대상이 여러 시대를 가질 수 있다 — '17세기 : 1, 2' = 17세기 1기·2기, "
    "'15세기 : 4, 5 16세기 : 1' = 15세기 4·5기 + 16세기 1기. '14세기'·'19세기'처럼 기 없이 세기만 있는 시대도 있고, "
    "'신화시대'·'기원전'은 특수 시대.",
]
OPEN_QUESTIONS: list[str] = []

CITY_KINDS = {"동맹항", "내륙 도시", "가상 도시", "보급항", "해적섬", "중립항", "개척지형 동맹항"}


def city_kind(item: Item):
    """도시 '분류'를 (도시 종류, 소속 국가)로 분리한다. '에스파니아 영지' → 영지 + 에스파니아."""
    t = item.text("분류")
    if t is None:
        return None
    if t in CITY_KINDS:
        return {"종류": t, "국가": None}
    if t == "NPC 국가 본거지":
        nation = NPC_CAPITALS.get(item.name)
        if nation not in NATIONS:
            raise ParseError(f"NPC 국가 본거지인데 수동 보정표에 없음: {item.name!r}")
        return {"종류": "본거지", "국가": {"category": "nation", "item_id": NATIONS[nation], "name": nation + " (수동 보정)"}}
    m = re.fullmatch(r"(.+) (영지|본거지|개척지)", t)
    if not m or m.group(1) not in NATIONS:
        raise ParseError(f"도시 분류 해석 불가: {t!r}")
    return {"종류": m.group(2), "국가": {"category": "nation", "item_id": NATIONS[m.group(1)], "name": m.group(1)}}


def sea_bounds(item: Item):
    t = item.text("경계")
    if t is None:
        return None
    m = re.fullmatch(r"북 : (\d+), 서 : (\d+), 남 : (\d+), 동 : (\d+)", t)
    if not m:
        raise ParseError(f"경계 형식 아님: {t!r}")
    n, w, s, e = map(int, m.groups())
    return {"북": n, "서": w, "남": s, "동": e}


def period(item: Item):
    t = item.text("이벤트 기간")
    if t is None:
        return None
    m = re.fullmatch(r"(\d{4}-\d\d-\d\d) ~ (\d{4}-\d\d-\d\d)", t)
    if not m:
        raise ParseError(f"기간 형식 아님: {t!r}")
    return {"시작": m.group(1), "종료": m.group(2)}








def era(item: Item):
    return eras(item.text("시대"))


def liner_route(item: Item):
    t = item.text("도시")
    if t is None:
        return None
    found = item.links("도시", "city")
    if t.count(" - ") != 1 or len(found) != 2:
        raise ParseError(f"'출발 - 도착' 2개 도시 링크 아님: {t!r} (링크 {len(found)}개)")
    return {"출발": ref(found[0]), "도착": ref(found[1])}


def farm_sea(item: Item):
    """'황금해안 앞바다 (16171, 5076)' — 링크는 해역, 괄호 안은 좌표라 해역 링크만 쓴다."""
    return one_link(item, "해역", "sea")






SCHEMA: dict[str, tuple[list[Field], list[Relation]]] = {
    "city": (
        [
            Field("도시 종류", "enum", "분류", "'X 영지/본거지/개척지'는 종류+국가로 분리, 나머지는 값 그대로",
                  lambda i: (city_kind(i) or {}).get("종류") if i.text("분류") else None),
            Field("소속 국가", "→nation", "분류", "'에스파니아 영지' → 국가 '에스파니아' (국가 이름과 일치할 때만)",
                  lambda i: (city_kind(i) or {}).get("국가") if i.text("분류") else None,
                  "동맹항·내륙 도시 등은 소속 없음(None)"),
            Field("지역", "→region", "지역", "링크 1개", lambda i: one_link(i, "지역", "region")),
            Field("해역", "→sea", "해역", "링크 1개", lambda i: one_link(i, "해역", "sea")),
            Field("문화권", "→culture", "문화", "링크 1개", lambda i: one_link(i, "문화", "culture")),
            Field("언어", "→skill[]", "언어", "링크 목록(' , ' 구분, 최대 2개)", lambda i: many_links(i, "언어", "skill")),
            Field("좌표", "x,y", "좌표", "'숫자, 숫자'", lambda i: xy(i.text("좌표"))),
            Field("입항허가", "→portPermit", "입항허가", "링크 1개", lambda i: one_link(i, "입항허가", "portPermit")),
            Field("시설", "text[]", "시설", "', ' 구분 목록", lambda i: list_split(i.text("시설")),
                  "특별한 시설만 기록(없으면 비움)"),
            Field("입구", "→field|city", "입구", "링크 1개(내륙 도시의 진입 필드)", lambda i: many_links(i, "입구")),
        ],
        [
            Relation("판매 품목", "판매 아이템", "아이템", "*", "헤더 구성 9가지, 수도 교역품 누락 → 판매NPC 기준 별도 설계"),
            Relation("연결된 장소", "연결된 장소", "내용", "*"),
            Relation("도시 인물", "도시 인물", "도시 인물", "cityNpc"),
        ],
    ),
    "region": (
        [],
        [Relation("소속 해역", "해역", "해역", "sea", "'해역 그룹' 열은 sea의 '해역 그룹'과 같은 값")],
    ),
    "field": (
        [
            Field("필드 종류", "enum", "필드 종류", "6종 고정",
                  lambda i: enum(i, "필드 종류", {"도시 내 건물", "상륙지", "도시 외곽", "2차 필드", "유적 내부", "레거시"})),
            Field("해역", "→sea", "해역", "링크 1개", lambda i: one_link(i, "해역", "sea")),
            Field("지역", "→region", "지역", "링크 1개", lambda i: one_link(i, "지역", "region")),
            Field("입구", "→city|field", "입구", "링크 1개(어느 도시/필드에서 들어가는지)",
                  lambda i: (many_links(i, "입구") or [None])[0] if i.text("입구") else None),
            Field("좌표", "x,y", "좌표", "'숫자, 숫자'", lambda i: xy(i.text("좌표")), "상륙지만 있음(13%)"),
            Field("지도 출처", "text", "필드 지도", "'지도 출처 : X'에서 X", lambda i: map_source(i.text("필드 지도"))),
        ],
        [
            Relation("등장 육상 NPC", "육상 NPC", "육상 NPC", "landNpc"),
            Relation("연결된 장소", "연결된 장소", "내용", "*"),
        ],
    ),
    "sea": (
        [
            Field("해역 그룹", "enum", "분류", "값 그대로(24종)", lambda i: i.text("분류"),
                  "region의 '해역 그룹'·입항허가 이름과 같은 체계"),
            Field("경계", "북/서/남/동", "경계", "'북 : n, 서 : n, 남 : n, 동 : n'", sea_bounds),
            Field("지역", "→region[]", "지역", "링크 목록(경계 해역은 2개)", lambda i: many_links(i, "지역", "region")),
            Field("최대 속도 증가(%)", "int", "최대 속도 증가", "'n %'", lambda i: int_with_unit(i, "최대 속도 증가", "%")),
            Field("파도", "int", "파도", "정수", lambda i: plain_int(i, "파도")),
            Field("조류", "int", "조류", "정수", lambda i: plain_int(i, "조류")),
        ],
        [
            Relation("해역 내 장소", "해역 내 장소", "내용", "*", "'종류' 열(도시/상륙지)로 구분"),
            Relation("등장 해상 NPC", "해상 NPC", "해상 NPC", "marineNpc"),
            Relation("수집 교역품", "수집 아이템", "아이템", "tradeGoods"),
        ],
    ),
    "nation": (
        [
            Field("플레이어 국가", "bool", "기본", "'Y'면 참, 속성 없으면 거짓", lambda i: yes_flag(i, "기본"),
                  "오스만 투르크 수동 보정"),
            Field("NPC 국가", "bool", "NPC 국가", "'Y'면 참, 속성 없으면 거짓", lambda i: yes_flag(i, "NPC 국가"),
                  "오스만 투르크 수동 보정"),
        ],
        [],
    ),
    "culture": (
        [
            Field("문화권 그룹", "text", "분류", "값 그대로", lambda i: i.text("분류"),
                  "region 이름과 표기가 다름: '아프리카 동부/인도' vs region '아프리카 동부-인도'"),
        ],
        [
            Relation("소속 도시", "도시", "도시", "city"),
            Relation("특산 교역품", "교역품", "교역품", "tradeGoods"),
        ],
    ),
    "event": (
        [
            Field("이벤트 분류", "enum", "분류", "3종 고정", lambda i: enum(i, "분류", {"일반", "시나리오 일반", "시나리오 국가"})),
            Field("기간", "date~date", "이벤트 기간", "'YYYY-MM-DD ~ YYYY-MM-DD'", period),
            Field("공략", "text", "공략", "원문 그대로(자유 서술 + 링크)", lambda i: i.text("공략")),
        ],
        [Relation("획득 아이템", "획득 아이템", "아이템", "*")],
    ),
    "historicalEvent": (
        [
            Field("시대", "시대[]", "시대", "eras(): 'N세기 M기' / 'N세기 : a, b' / 여러 세기 이어붙임 → (세기, 기) 목록", era),
            Field("연도", "int", "연도", "'n 년'", lambda i: int_with_unit(i, "연도", "년")),
            Field("사건 영향", "text[]", "사건 영향", "줄바꿈 구분 목록", lambda i: list_split(i.text("사건 영향"), r"\n+")),
            Field("개입 방법", "text", "개입", "원문 그대로(자유 서술 + 링크)", lambda i: i.text("개입")),
            Field("호칭", "→title", "호칭", "링크 1개", lambda i: one_link(i, "호칭", "title")),
        ],
        [Relation("결말 영향 문화권", "결말", "문화권", "culture", "국가/해역 그룹 열은 링크 없는 텍스트")],
    ),
    "privateFarm": (
        [
            Field("좌표", "x,y", "세계 지도", "'× x, y + - 지도 출처 : X'에서 좌표", lambda i: xy(i.text("세계 지도"))),
            Field("지도 출처", "text", "세계 지도", "'지도 출처 : X'에서 X", lambda i: map_source(i.text("세계 지도"))),
            Field("지역", "→region", "지역", "링크 1개", lambda i: one_link(i, "지역", "region")),
            Field("해역", "→sea", "해역", "링크 1개(괄호 안 좌표는 무시)", farm_sea),
        ],
        [
            Relation("고정 레시피 책", "고정 레시피 책", "레시피 책", "recipeBook"),
            Relation("산출품", "산출품", "산출품", "*", "'메귀리 60' 처럼 품목+수치가 한 셀에 여러 개"),
        ],
    ),
    "portPermit": (
        [
            Field("선행 입항허가", "→portPermit[]", "필요", "링크 목록(없으면 빈 목록)",
                  lambda i: [ref(l) for l in i.links("필요", "portPermit")] if i.text("필요") else None),
            Field("기타 필요 조건", "text[]", "필요", "', '/줄바꿈 구분 중 '입항허가'가 아닌 항목",
                  lambda i: [p for p in list_split(i.text("필요")) if not p.endswith("입항허가")] if i.text("필요") else None,
                  "'월드 아틀라스 : X 조사 완료' 형태가 대부분"),
        ],
        [Relation("택일 퀘스트", "퀘스트 (택일)", "퀘스트", "quest")],
    ),
    "liner": (
        [
            Field("정기선 종류", "enum", "정기선 종류", "3종 고정", lambda i: enum(i, "정기선 종류", {"임시", "학교", "일반"})),
            Field("항해시간(분)", "int", "항해시간", "'n 분'", lambda i: int_with_unit(i, "항해시간", "분")),
            Field("출발 도시", "→city", "도시", "'출발 - 도착'의 첫 링크", lambda i: (liner_route(i) or {}).get("출발")),
            Field("도착 도시", "→city", "도시", "'출발 - 도착'의 둘째 링크", lambda i: (liner_route(i) or {}).get("도착")),
            Field("비용", "두캇", "비용", "'n 두캇' → 숫자만 저장", lambda i: int_with_unit(i, "비용", "두캇")),
        ],
        [],
    ),
}

# ---------------------------------------------------------------------------
# 실행 + 보고서
# ---------------------------------------------------------------------------
















# 교역품을 파는 판매NPC는 도시마다 이름만 다를 뿐 전부 같은 역할(2026-11-14 사용자 확인)
TRADE_SELLER_ROLE = "교역품 상인"
SALES_SAMPLE_CITIES = ["런던", "도버", "르아브르", "서안", "나가사키"]








def merge_trade_sales(items: dict[str, dict[int, Item]]) -> tuple[list[dict], list[str]]:
    """도시 관계 '교역품 판매' = 판매NPC 목록 + 도시 판매 표를 (도시, 교역품) 기준으로 합친 행과 파싱 실패 목록.
    행: 도시(item_id), 품목 id/이름, 판매자(원래 이름), 가격, 발전도/투자/공헌도, 시대, 출처(set), 가격 충돌."""
    merged: dict[tuple[int, int], dict] = {}
    fails: list[str] = []

    def add(city_id: int, good: dict, cols: dict, source: str, seller: str | None):
        key = (city_id, good["item_id"])
        row = merged.setdefault(key, {"도시": city_id, "품목 id": good["item_id"], "품목": good.get("text"), "판매자": None, "가격": None,
                                      "발전도": None, "투자": None, "공헌도": None, "시대": None, "출처": set(), "가격 충돌": False})
        row["출처"].add(source)
        if seller:
            row["판매자"] = seller
        try:
            p = price(cols.get("가격"))
            if p is not None and row["가격"] is not None and p != row["가격"]:
                row["가격 충돌"] = True
            row["가격"] = row["가격"] if row["가격"] is not None else p
            for col in ("발전도", "투자", "공헌도"):
                v = amount(cols.get(col))
                row[col] = row[col] if row[col] is not None else v
        except ParseError as e:
            fails.append(f"{items['city'][city_id].name} {good.get('text')}: {e}")
        if cols.get("시대") and row["시대"] is None:
            try:
                row["시대"] = eras(cols["시대"])
            except ParseError as e:
                fails.append(f"{items['city'][city_id].name} {good.get('text')}: {e}")

    for npc in items.get("sellerNpc", {}).values():
        loc = npc_location(npc)
        if loc and loc["도시"]:
            city_id = loc["도시"]["item_id"]
            for good, cols in sale_rows(npc.tables.get("판매 아이템", [])):
                add(city_id, good, cols, "판매NPC", npc.name)
    for c in items["city"].values():
        for good, cols in sale_rows(c.tables.get("판매 아이템", [])):
            add(c.item_id, good, cols, "도시 표", None)
    return list(merged.values()), fails


def trade_sales_section(items: dict[str, dict[int, Item]]) -> list[str]:
    """도시 관계 '교역품 판매'(판매NPC 목록 + 도시 판매 표 합집합) 결과를 보고서 섹션으로."""
    city_by_name = sorted(((c.name, c.item_id) for c in items["city"].values()), key=lambda x: -len(x[0]))
    rows, fails = merge_trade_sales(items)
    by_source = Counter(" + ".join(sorted(r["출처"])) for r in rows)
    no_price = Counter(r["판매자"] or "(판매자 미상)" for r in rows if r["가격"] is None)
    out = [
        "", "## 교역품 판매 (도시 관계 — 정제 후)", "",
        "판매NPC 목록과 도시 '판매 아이템' 표를 (도시, 교역품) 기준으로 합쳤다. 교역품을 파는 판매NPC는 원래 이름"
        f"(교역소주인·무역 상인·암상인 등)과 상관없이 역할 **{TRADE_SELLER_ROLE}**으로 통일하고, 가격은 숫자만 저장해 "
        "'N 두캇'으로 보여준다. 발전도/투자/공헌도는 구매 조건이고, '필요'는 수치 없이 조건만 있다는 뜻으로 그대로 둔다.", "",
        f"- 판매 행: {len(rows):,}건 (도시 {len({r['도시'] for r in rows})}곳)",
        "- 출처: " + ", ".join(f"{k} {v:,}" for k, v in by_source.most_common()),
        f"- 가격 있음 {sum(1 for r in rows if r['가격'] is not None):,} / 가격 없음 {sum(no_price.values()):,} "
        f"(원래 판매자 이름별: {', '.join(f'{k} {v}' for k, v in no_price.most_common())})",
        f"- 시대 조건 있는 행: {sum(1 for r in rows if r['시대']):,} (세기만 있는 시대 {sum(1 for r in rows if r['시대'] and any(e.get('기') is None and '특수' not in e for e in r['시대'])):,}, "
        f"특수 시대 {sum(1 for r in rows if r['시대'] and any('특수' in e for e in r['시대'])):,})",
        f"- 가격 없는 행은 물물교환 등 두캇이 아닌 방식으로 사는 품목일 수 있어 원본 그대로 비워 둔다.",
        f"- 두 출처의 가격이 다른 행: {sum(1 for r in rows if r['가격 충돌'])}건 · 파싱 실패: {len(fails)}건",
        "",
    ]
    for name in SALES_SAMPLE_CITIES:
        cid = next((i for n, i in city_by_name if n == name), None)
        city_rows = sorted((r for r in rows if r["도시"] == cid), key=lambda r: r["품목"] or "")
        out += [f"**{name}** — {len(city_rows)}종", "",
                "| 품목 | 판매자 역할 (원래 이름) | 가격 | 발전도 | 투자 | 공헌도 | 시대 | 출처 |", "|---|---|---:|---:|---:|---:|---|---|"]
        for r in city_rows[:12]:
            out.append(
                f"| {r['품목']} | {TRADE_SELLER_ROLE} ({r['판매자'] or '–'}) | {ducat(r['가격'])} | "
                f"{num(r['발전도'])} | {num(r['투자'])} | {num(r['공헌도'])} | {cell(show_eras(r['시대']), 40)} | "
                f"{' + '.join(sorted(r['출처']))} |"
            )
        if len(city_rows) > 12:
            out.append(f"| … 외 {len(city_rows) - 12}종 | | | | | | | |")
        out.append("")
    if fails:
        out += ["**파싱 실패 예시**", ""] + [f"- {cell(f, 120)}" for f in fails[:5]] + [""]
    return out


def cross_checks(items: dict[str, dict[int, Item]]) -> list[tuple[str, int, int, list[str]]]:
    """같은 사실이 두 곳에 기록된 경우(양방향 링크 등)가 서로 맞는지 확인한다.
    반환: (검사 이름, 검사 건수, 불일치 건수, 불일치 예시)"""
    name = {(c, i): it.name for c, d in items.items() for i, it in d.items()}
    sea_regions = {
        s.item_id: {r["item_id"] for r in (safe(lambda s=s: many_links(s, "지역", "region")) or [])}
        for s in items["sea"].values()
    }
    results = []

    def check(title: str, pairs: list[tuple[bool, str]]):
        bad = [msg for ok, msg in pairs if not ok]
        results.append((title, len(pairs), len(bad), bad[:5]))

    # 1. 도시의 지역 ∈ 그 도시 해역의 지역 목록
    pairs = []
    for c in items["city"].values():
        sea, region = safe(lambda: one_link(c, "해역", "sea")), safe(lambda: one_link(c, "지역", "region"))
        if sea and region and sea["item_id"] in sea_regions:
            pairs.append((region["item_id"] in sea_regions[sea["item_id"]],
                          f"{c.name}: 지역 '{region['name']}' ∉ 해역 '{sea['name']}'의 지역"))
    check("도시 지역 ⊂ 해역의 지역", pairs)

    # 2. 도시의 문화권 ⇔ 문화권 표의 소속 도시
    culture_cities = {cu.item_id: {l["item_id"] for l in table_links(cu, "도시", "도시", "city")} for cu in items["culture"].values()}
    pairs = []
    for c in items["city"].values():
        cu = safe(lambda: one_link(c, "문화", "culture"))
        if cu and cu["item_id"] in culture_cities:
            pairs.append((c.item_id in culture_cities[cu["item_id"]], f"{c.name}: 문화 '{cu['name']}' 표에 없음"))
    for cu_id, cities in culture_cities.items():
        for city_id in cities:
            c = items["city"].get(city_id)
            cu = safe(lambda: one_link(c, "문화", "culture")) if c else None
            pairs.append((bool(cu) and cu["item_id"] == cu_id,
                          f"{name.get(('city', city_id))}: '{name[('culture', cu_id)]}' 표에 있으나 도시 문화는 '{cu['name'] if cu else '없음'}'"))
    check("도시 문화 ⇔ 문화권 소속 도시 표", pairs)

    # 3. 지역 표의 소속 해역 ⇔ 해역의 지역 목록
    pairs = []
    region_seas = {r.item_id: {l["item_id"] for l in table_links(r, "해역", "해역", "sea")} for r in items["region"].values()}
    for r_id, seas in region_seas.items():
        for s_id in seas:
            pairs.append((r_id in sea_regions.get(s_id, set()),
                          f"지역 '{name[('region', r_id)]}' 표에 '{name.get(('sea', s_id))}' 있으나 해역 쪽 지역 목록엔 없음"))
    for s_id, regions in sea_regions.items():
        for r_id in regions:
            pairs.append((s_id in region_seas.get(r_id, set()),
                          f"해역 '{name[('sea', s_id)]}'의 지역 '{name.get(('region', r_id))}' 표에 그 해역 없음"))
    check("지역 소속 해역 ⇔ 해역의 지역", pairs)

    # 4. 해역 내 장소(도시) ⇔ 도시의 해역
    pairs = []
    for s in items["sea"].values():
        for l in table_links(s, "해역 내 장소", "내용", "city"):
            c = items["city"].get(l["item_id"])
            cs = safe(lambda: one_link(c, "해역", "sea")) if c else None
            pairs.append((bool(cs) and cs["item_id"] == s.item_id,
                          f"{l.get('text')}: 해역 '{s.name}' 장소 목록에 있으나 도시 해역은 '{cs['name'] if cs else '없음'}'"))
    check("해역 내 장소 ⇔ 도시 해역", pairs)

    # 5. 필드의 지역 ∈ 그 필드 해역의 지역 목록
    pairs = []
    for f in items["field"].values():
        sea, region = safe(lambda: one_link(f, "해역", "sea")), safe(lambda: one_link(f, "지역", "region"))
        if sea and region and sea["item_id"] in sea_regions:
            pairs.append((region["item_id"] in sea_regions[sea["item_id"]],
                          f"{f.name}: 지역 '{region['name']}' ∉ 해역 '{sea['name']}'의 지역"))
    check("필드 지역 ⊂ 해역의 지역", pairs)

    # 6. 도시 입항허가 이름 = 도시 해역의 해역 그룹
    pairs = []
    sea_group = {s.item_id: s.text("분류") for s in items["sea"].values()}
    for c in items["city"].values():
        sea, permit = safe(lambda: one_link(c, "해역", "sea")), safe(lambda: one_link(c, "입항허가", "portPermit"))
        if sea and permit:
            pairs.append((permit["name"] == sea_group.get(sea["item_id"]),
                          f"{c.name}: 입항허가 '{permit['name']}' ≠ 해역 '{sea['name']}'의 그룹 '{sea_group.get(sea['item_id'])}'"))
    check("도시 입항허가 = 해역 그룹", pairs)

    # 7. 도시 '판매 아이템' 표의 교역품 = 그 도시 판매 NPC들의 교역품 (sellerNpc는 세계 그룹 밖이라 별도 적재)
    city_by_name = sorted(((c.name, c.item_id) for c in items["city"].values()), key=lambda x: -len(x[0]))
    npc_goods: dict[int, set[int]] = defaultdict(set)
    for npc in items.get("sellerNpc", {}).values():
        loc = npc_location(npc)
        if loc and loc["도시"]:
            city_id = loc["도시"]["item_id"]
            npc_goods[city_id] |= {l["item_id"] for l in table_links(npc, "판매 아이템", "아이템", "tradeGoods")}
    pairs = []
    for c in items["city"].values():
        city_goods = {l["item_id"] for l in table_links(c, "판매 아이템", "아이템", "tradeGoods")}
        if city_goods or npc_goods.get(c.item_id):
            only_npc = npc_goods.get(c.item_id, set()) - city_goods
            only_city = city_goods - npc_goods.get(c.item_id, set())
            pairs.append((not only_npc and not only_city,
                          f"{c.name}: 판매NPC에만 {len(only_npc)}종, 도시 표에만 {len(only_city)}종"))
    check("도시 판매 교역품 = 판매NPC 교역품", pairs)
    return results


def world_sections(items: dict[str, dict[int, Item]]) -> list[str]:
    out = ["", "## 교차 검증", "",
           "같은 사실이 두 곳에 기록된 경우 서로 맞는지 확인했다(파싱은 성공해도 내용이 어긋나는 경우).", "",
           "| 검사 | 검사 건수 | 불일치 | 예시 |", "|---|---:|---:|---|"]
    for title, n, bad, ex in cross_checks(items):
        out.append(f"| {title} | {n:,} | {'**' + str(bad) + '**' if bad else 0} | {cell('<br>'.join(ex), 400) if ex else '–'} |")
    return out + trade_sales_section(items)


def load_nations(db) -> None:
    NATIONS.update({n: i for i, n in db.execute("SELECT item_id, name FROM items_core WHERE category = 'nation'")})


def main() -> None:
    build_report(GROUP, SCHEMA, OUTPUT, "draft_world_schema.py", DECISIONS, OPEN_QUESTIONS,
                 extra_slugs=("sellerNpc",), extra_sections=world_sections, prepare=load_nations)


if __name__ == "__main__":
    main()
