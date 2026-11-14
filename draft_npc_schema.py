#!/usr/bin/env python3
# NPC 그룹 5개 카테고리의 정제 스키마 초안(기본 속성 + 파싱 규칙)을 원본 데이터에 적용해 검증 보고서를 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python draft_npc_schema.py [출력파일]   # 기본: 정제-스키마-초안-NPC.md

DB는 읽기만 한다. 공통 헬퍼·확정 규칙(시대 eras, 두캇 가격, NPC 위치 경로)은 schema_draft.py에 있다.
"""
import json
import re
import sys
from collections import Counter

from schema_draft import (
    Field, Item, ParseError, Relation, amount, build_report, cell, ducat, enum, eras, many_links, npc_location,
    no_tip, num, one_link, plain_int, price, ref, safe, show, show_eras, table_links,
)

OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "정제-스키마-초안-NPC.md"
GROUP = "NPC"

TRADE_SELLER_ROLE = "교역품 상인"  # 세계 그룹에서 확정: 교역품을 파는 판매NPC는 이름과 상관없이 같은 역할
CURRENCIES = {"두캇", "로마 코인", "산업 공헌도", "문화 공헌도", "대형 금괴"}
# 교환 화폐 열의 단위 — 원본 표기 그대로('100 개', '40,000 점', '3,000 g')
EXCHANGE_UNITS = {"로마 코인": "개", "산업 공헌도": "점", "문화 공헌도": "점", "대형 금괴": "g"}
REPORT_TYPES = {"보물", "항구-마을", "종교유물", "해양생물", "지리", "대형생물", "역사유물", "미술품", "중형생물",
                "소형생물", "화석", "조류", "식물", "곤충", "기상 현상", "천문"}

DECISIONS = [
    "(세계 그룹에서 확정) 교역품을 파는 판매NPC는 역할 '교역품 상인', 가격은 숫자만 저장하고 'N 두캇'으로 표시, "
    "시대는 (세기, 기) 목록, 가격 없는 품목은 원본 그대로 비움.",
    "NPC 위치는 링크 경로이고 마지막 링크가 실제 위치(도시·필드·던전). 위치가 도시면 그 도시가 소속 도시.",
    "두캇이 아닌 로마 코인·산업 공헌도·문화 공헌도·대형 금괴는 가격이 아니라 **교환 대가**(종류 + 수치)로 저장.",
    "'희귀?'·'기습?' 등의 '?'는 원본 사이트 툴팁 아이콘 자리라 지운다(2026-11-14 사용자 확인) → '희귀', '기습'.",
    "해상NPC 갑판전은 '불가능'만 기록하고, 가능은 기본값이라 표기하지 않는다.",
    "같은 이름의 가나돌은 난이도가 다른 경우라 이름 옆에 단계로 구분('구스타프 2세 아돌프 (1단계)'). 단계 순서는 "
    "같은 이름 안의 선행 조건 연결로 정하고, 연결이 없으면 공격력 순으로 매겨 '추정'을 붙인다.",
    "가나돌 '이미지'는 사용자가 나중에 직접 채울 속성이라 빈 값 그대로 유지.",
]
OPEN_QUESTIONS: list[str] = []


# ---------------------------------------------------------------------------
# NPC 그룹 고유 규칙
# ---------------------------------------------------------------------------


def deck_battle(item: Item):
    """갑판전은 '불가능'만 기록한다(가능은 기본값이라 표기 없음, 2026-11-14 사용자 확인)."""
    t = item.text("갑판전")
    if t is not None and t != "불가능":
        raise ParseError(f"'불가능' 외 값: {t!r}")
    return t


GANADOR_DISPLAY: dict[int, str] = {}  # item_id → '이름 (N단계)' (prepare에서 채움)


def load_ganador_stages(db) -> None:
    """같은 이름의 가나돌을 단계로 구분한다. 같은 이름 안에서 A의 '필요' 링크가 B를 가리키면 B가 앞 단계.
    선행 조건 연결이 없는 이름은 공격력 오름차순으로 매기고 '(추정)'을 붙인다."""
    names = {i: n for i, n in db.execute("SELECT item_id, name FROM items_core WHERE category = 'ganador'")}
    attack = {i: int(t.replace(",", "")) for i, t in db.execute(
        "SELECT item_id, text FROM raw_attrs WHERE category = 'ganador' AND label = '공격력' AND text ~ '^[0-9,]+$'")}
    requires = {i: {l["item_id"] for l in json.loads(lk or "[]") if l.get("category") == "ganador"}
                for i, lk in db.execute("SELECT item_id, links_json FROM raw_attrs WHERE category = 'ganador' AND label = '필요'")}
    groups: dict[str, list[int]] = {}
    for i, n in names.items():
        groups.setdefault(n, []).append(i)
    for n, ids in groups.items():
        if len(ids) < 2:
            continue
        inside = {i: requires.get(i, set()) & set(ids) for i in ids}
        if any(inside.values()):
            order, left = [], set(ids)
            while left:  # 같은 이름 안에서 선행 조건이 모두 앞에 있는 것부터
                ready = sorted((i for i in left if inside[i] <= set(order)), key=lambda i: attack.get(i, 0)) or sorted(left)
                order.append(ready[0])
                left.discard(ready[0])
            suffix = ""
        else:
            order, suffix = sorted(ids, key=lambda i: attack.get(i, 0)), " 추정"
        for k, i in enumerate(order, 1):
            GANADOR_DISPLAY[i] = f"{n} ({k}단계{suffix})"


def link_with_qty(item: Item, label: str, category: str):
    """'국가공헌 훈장증서 2' → {아이템 참조, 수량 2}."""
    t = item.text(label)
    if t is None:
        return None
    found = item.links(label, category)
    m = re.fullmatch(r"(.+?)\s+(\d+)", t)
    if not found or not m:
        raise ParseError(f"'아이템 수량' 형식 아님: {t!r}")
    return {"아이템": ref(found[0]), "수량": int(m.group(2))}


def ganador_requirements(item: Item):
    """선행 조건을 3가지 원본(필요 표 / 필요 종류·필요 내용 속성 / 필요 속성의 링크)에서 하나로 합친다.
    결과: [{종류, 내용, 대상[], 택일}] — 대상은 필요 속성의 가나돌/역사적사건 링크."""
    rows = []
    for headers, table_rows in item.tables.get("필요", []):
        for r in table_rows:
            cells = {h: r[k].get("text", "") for k, h in enumerate(headers) if k < len(r)}
            rows.append({"종류": cells.get("종류"), "내용": no_tip(cells.get("내용"))})  # "( ?3 )" → "( 3 )"
    if not rows and (item.text("필요 종류") or item.text("필요 내용")):
        rows.append({"종류": item.text("필요 종류"), "내용": no_tip(item.text("필요 내용"))})
    if not rows and item.text("필요") is None:
        return None
    targets = [ref(l) for l in item.links("필요")]
    if not rows:
        rows.append({"종류": None, "내용": item.text("필요")})
    for r in rows:
        if r["종류"] not in {"가나돌", "역사적 사건", "기타"}:
            raise ParseError(f"선행 조건 종류 해석 불가: {r!r}")
        r["대상"] = [t for t in targets if t["name"] and t["name"] in (r["내용"] or "")] or (targets if len(rows) == 1 else [])
        r["택일"] = "중 하나" in (r["내용"] or "")
    return rows


def seller_role(item: Item):
    """교역품을 파는 판매NPC면 '교역품 상인', 아니면 원래 이름이 곧 역할."""
    sells_goods = bool(table_links(item, "판매 아이템", "아이템", "tradeGoods"))
    return TRADE_SELLER_ROLE if sells_goods else item.name


def currency(item: Item):
    t = item.text("화폐")
    if t is None:
        return None
    if t not in CURRENCIES:
        raise ParseError(f"정의되지 않은 거래 수단: {t!r}")
    return t


SCHEMA = {
    "landNpc": (
        [
            Field("레벨", "int", "레벨", "정수", lambda i: plain_int(i, "레벨")),
            Field("특징", "text", "특징", "'희귀?' → '희귀' (툴팁 '?' 제거)", lambda i: no_tip(i.text("특징"))),
        ],
        [
            Relation("출현 필드", "필드", "필드", "*", "'지역' 열은 필드의 지역과 같은 값"),
            Relation("사용 테크닉", "테크닉", "테크닉", "technic", "무기 종류·테크닉 종류·랭크 열 동반"),
            Relation("획득 아이템", "획득 아이템", "아이템", "*", "'종류' 열: 교역품/소비품/장비품/보물지도/레시피 책"),
        ],
    ),
    "marineNpc": (
        [
            Field("함대 수", "int", "함대 수", "정수", lambda i: plain_int(i, "함대 수")),
            Field("국적", "→nation", "국적", "링크 1개(해적 등은 없음)", lambda i: one_link(i, "국적", "nation")),
            Field("특징", "text", "특징", "'기습?' → '기습' (툴팁 '?' 제거)", lambda i: no_tip(i.text("특징"))),
            Field("갑판전", "text", "갑판전", "'불가능'만 기록, 가능은 기본값이라 비움", deck_battle),
            Field("패널티 레벨", "int", "패널티 레벨", "정수", lambda i: plain_int(i, "패널티 레벨")),
        ],
        [
            Relation("출현 해역", "해역", "해역", "sea"),
            Relation("획득 아이템", "획득 아이템 ?", "아이템", "*", "획득 방법(수탈/감사장/갑판전)·유형(1~4, 원문 그대로) 동반"),
        ],
    ),
    "ganador": (
        [
            Field("표시 이름", "text", "이름 + 필요", "같은 이름이 여러 명이면 이름 옆에 단계(선행 조건 순서)",
                  lambda i: GANADOR_DISPLAY.get(i.item_id, i.name), "같은 이름 19쌍(38명)"),
            Field("분류", "enum", "분류", "일반/고대", lambda i: enum(i, "분류", {"일반", "고대"})),
            Field("선원", "int", "선원", "정수(천 단위 쉼표 제거)", lambda i: plain_int(i, "선원")),
            Field("내구도", "int", "내구도", "정수", lambda i: plain_int(i, "내구도")),
            Field("공격력", "int", "공격력", "정수", lambda i: plain_int(i, "공격력")),
            Field("방어력", "int", "방어력", "정수", lambda i: plain_int(i, "방어력")),
            Field("준비 아이템", "→consumable×수량", "준비 아이템", "'아이템 이름 N' → 아이템 + 수량",
                  lambda i: link_with_qty(i, "준비 아이템", "consumable")),
            Field("시대", "시대[]", "시대", "eras() (확정 규칙)", lambda i: eras(i.text("시대"))),
            Field("특징·공략 메모", "text", "특징", "원문 그대로(대부분 사람이 쓴 공략 메모라 분해하지 않음)",
                  lambda i: i.text("특징"), "70명 중 50명이 30자 이상 자유 서술"),
            Field("이미지", "text", "이미지", "원문 그대로", lambda i: i.text("이미지"), "지금은 전부 빈 값 — 나중에 직접 채움"),
            Field("선행 조건", "조건[]", "필요 표 + 필요/필요 종류/필요 내용", "3가지 원본을 [{종류, 내용, 대상, 택일}]로 통합",
                  ganador_requirements),
        ],
        [Relation("획득 아이템", "획득 아이템", "아이템", "*")],
    ),
    "cityNpc": (
        [
            Field("도시", "→city", "도시", "링크 1개", lambda i: one_link(i, "도시", "city")),
            Field("스킬", "→skill[]", "스킬", "링크 목록", lambda i: many_links(i, "스킬", "skill")),
            Field("우대 보고", "enum", "우대 보고", "발견물 종류 16가지", lambda i: enum(i, "우대 보고", REPORT_TYPES)),
            Field("타로 카드", "→tarotCard[]", "타로 카드", "링크 목록", lambda i: many_links(i, "타로 카드", "tarotCard")),
        ],
        [
            Relation("보상품", "보상품", "보상품", "*", "메모리얼 앨범 링크 동반"),
            Relation("답례품", "답례품", "아이템", "*", "'경옥고 5, 나전 가야금 3' 처럼 아이템+수량이 한 셀에 여러 개"),
        ],
    ),
    "sellerNpc": (
        [
            Field("역할", "text", "이름 + 판매 품목", "교역품을 팔면 '교역품 상인', 아니면 원래 이름", seller_role),
            Field("거래 수단", "enum", "화폐", "두캇/로마 코인/산업 공헌도/문화 공헌도/대형 금괴", currency, "두캇이 아니면 교환 대가"),
            Field("위치", "→city|field|dungeon", "장소", "링크 경로의 마지막", lambda i: (npc_location(i) or {}).get("위치")),
            Field("소속 도시", "→city", "장소", "위치가 도시면 그 도시", lambda i: (npc_location(i) or {}).get("도시")),
            Field("위치 경로", "→*[]", "장소", "링크 경로 전체", lambda i: (npc_location(i) or {}).get("경로")),
        ],
        [Relation("판매 품목", "판매 아이템", "아이템", "*", "가격/교환 대가/조건은 아래 '판매 품목' 섹션")],
    ),
}


# ---------------------------------------------------------------------------
# 그룹 고유 섹션: 교차 검증 + 판매 품목(전체 품목, 거래 수단별)
# ---------------------------------------------------------------------------


def two_way(title: str, left: dict[int, Item], left_links, right: dict[int, Item], right_links) -> tuple:
    """A의 링크 목록과 B의 역방향 링크 목록이 서로 맞는지(양방향) 검사한다."""
    lr = {a.item_id: {l["item_id"] for l in left_links(a)} for a in left.values()}
    rl = {b.item_id: {l["item_id"] for l in right_links(b)} for b in right.values()}
    pairs = []
    for a_id, bs in lr.items():
        for b_id in bs:
            pairs.append((a_id in rl.get(b_id, set()), f"{left[a_id].name} → {right[b_id].name if b_id in right else b_id} (역방향 없음)"))
    for b_id, as_ in rl.items():
        for a_id in as_:
            pairs.append((b_id in lr.get(a_id, set()), f"{right[b_id].name} → {left[a_id].name if a_id in left else a_id} (역방향 없음)"))
    bad = [m for ok, m in pairs if not ok]
    return title, len(pairs), len(bad), bad[:5]


def cross_checks(items) -> list[tuple]:
    return [
        two_way("도시인물 도시 ⇔ 도시의 도시 인물 표", items["cityNpc"],
                lambda n: [l for l in n.links("도시", "city")], items["city"],
                lambda c: table_links(c, "도시 인물", "도시 인물", "cityNpc")),
        two_way("해상NPC 출현 해역 ⇔ 해역의 해상 NPC 표", items["marineNpc"],
                lambda n: table_links(n, "해역", "해역", "sea"), items["sea"],
                lambda s: table_links(s, "해상 NPC", "해상 NPC", "marineNpc")),
        two_way("육상NPC 출현 필드 ⇔ 필드의 육상 NPC 표", items["landNpc"],
                lambda n: table_links(n, "필드", "필드", "field"), items["field"],
                lambda f: table_links(f, "육상 NPC", "육상 NPC", "landNpc")),
    ]


def exchange_cost(cols: dict, kind: str):
    """'100 개' / '40,000 점' / '3,000 g' → 정수. 단위가 거래 수단과 안 맞으면 실패."""
    t = (cols.get(kind) or "").strip()
    if not t:
        return None
    m = re.fullmatch(rf"([\d,]+) {EXCHANGE_UNITS[kind]}", t)
    if not m:
        raise ParseError(f"{kind} '숫자 {EXCHANGE_UNITS[kind]}' 형식 아님: {t!r}")
    return int(m.group(1).replace(",", ""))


def sale_items(items) -> tuple[list[dict], list[str]]:
    """판매NPC '판매 아이템' 표 전체를 거래 수단별로 정리한 행과 파싱 실패 목록."""
    rows, fails = [], []
    for npc in items["sellerNpc"].values():
        kind = safe(lambda: currency(npc)) or "두캇"
        loc = npc_location(npc) or {}
        for headers, table_rows in npc.tables.get("판매 아이템", []):
            for r in table_rows:
                cells = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
                cols = {h: c.get("text", "") for h, c in cells.items()}
                good = next(iter(cells.get("아이템", {}).get("links", [])), None)
                row = {"판매자 id": npc.item_id, "판매자": npc.name, "소속 도시": loc.get("도시"), "역할": seller_role(npc), "거래 수단": kind, "위치": loc.get("위치"),
                       "분류": cols.get("분류"), "품목": good, "품목 원문": cols.get("아이템")}
                try:
                    row["가격"] = price(cols.get("가격"))
                    row["교환 대가"] = exchange_cost(cols, kind) if kind in EXCHANGE_UNITS else None
                    row["수량"] = int(cols["수량"].replace(",", "")) if (cols.get("수량") or "").strip() else None
                    row["그룹"] = int(cols["그룹"]) if (cols.get("그룹") or "").strip() else None
                    row["발전도"], row["투자"], row["공헌도"] = (amount(cols.get(c)) for c in ("발전도", "투자", "공헌도"))
                    row["시대"] = eras(cols.get("시대"))
                    row["중심 도시"] = (cols.get("중심 도시") or "").strip() == "중심 도시"
                except (ParseError, ValueError) as e:
                    fails.append(f"{npc.name}@{loc.get('위치', {}).get('name') if loc.get('위치') else '?'} {cols.get('아이템')}: {e}")
                    continue
                rows.append(row)
    return rows, fails


def sales_section(items) -> list[str]:
    rows, fails = sale_items(items)
    by_kind = Counter(r["거래 수단"] for r in rows)
    no_link = sum(1 for r in rows if r["품목"] is None)
    target = Counter((r["품목"] or {}).get("category", "(링크 없음)") for r in rows)
    out = [
        "", "## 판매 품목 (판매NPC 관계 — 정제 후)", "",
        "판매NPC '판매 아이템' 표 전체(교역품 외 모든 품목). 두캇 가격은 '가격'에, 로마 코인·공헌도·대형 금괴는 "
        "'교환 대가'에 숫자만 저장한다. 발전도/투자/공헌도/시대/중심 도시는 구매 조건, 그룹·수량은 묶음 정보.", "",
        f"- 판매 행: {len(rows):,}건 · 파싱 실패: {len(fails)}건 · 품목 링크 없음: {no_link}건",
        "- 거래 수단별: " + ", ".join(f"{k} {v:,}" for k, v in by_kind.most_common()),
        "- 품목 카테고리: " + ", ".join(f"{k} {v:,}" for k, v in target.most_common(10)),
        f"- 두캇 거래인데 가격 없음: {sum(1 for r in rows if r['거래 수단'] == '두캇' and r['가격'] is None):,}건 "
        "(세계 그룹 결정대로 비워 둠)",
        "",
    ]
    for kind in ["두캇", "로마 코인", "산업 공헌도", "문화 공헌도", "대형 금괴"]:
        sample = [r for r in rows if r["거래 수단"] == kind][:6]
        if not sample:
            continue
        out += [f"**{kind}** 예시", "", "| 판매자 (역할) | 위치 | 분류 | 품목 | 가격/교환 대가 | 수량 | 조건 |", "|---|---|---|---|---:|---:|---|"]
        for r in sample:
            cost = ducat(r["가격"]) if kind == "두캇" else (f"{r['교환 대가']:,} {EXCHANGE_UNITS[kind]} ({kind})" if r["교환 대가"] is not None else "–")
            cond = ", ".join(x for x in [
                f"발전도 {num(r['발전도'])}" if r["발전도"] is not None else "",
                f"투자 {num(r['투자'])}" if r["투자"] is not None else "",
                f"공헌도 {num(r['공헌도'])}" if r["공헌도"] is not None else "",
                show_eras(r["시대"]) if r["시대"] else "", "중심 도시" if r["중심 도시"] else "",
                f"그룹 {r['그룹']}" if r["그룹"] is not None else "",
            ] if x) or "–"
            role = r["역할"] if r["역할"] == r["판매자"] else f"{r['역할']} ({r['판매자']})"
            out.append(f"| {role} | {show(r['위치'])} | {r['분류']} | {cell(r['품목 원문'] or '', 30)} | {cost} | "
                       f"{r['수량'] if r['수량'] is not None else '–'} | {cell(cond, 50)} |")
        out.append("")
    if fails:
        out += ["**파싱 실패 예시**", ""] + [f"- {cell(f, 140)}" for f in fails[:8]] + [""]
    return out


def npc_sections(items) -> list[str]:
    out = ["", "## 교차 검증", "",
           "NPC 쪽 링크와 세계 그룹(도시·해역·필드) 쪽 역방향 표가 서로 맞는지 확인했다.", "",
           "| 검사 | 검사 건수 | 불일치 | 예시 |", "|---|---:|---:|---|"]
    for title, n, bad, ex in cross_checks(items):
        out.append(f"| {title} | {n:,} | {'**' + str(bad) + '**' if bad else 0} | {cell('<br>'.join(ex), 400) if ex else '–'} |")
    return out + sales_section(items)


def main() -> None:
    build_report(GROUP, SCHEMA, OUTPUT, "draft_npc_schema.py", DECISIONS, OPEN_QUESTIONS,
                 extra_slugs=("city", "sea", "field"), extra_sections=npc_sections, prepare=load_ganador_stages)


if __name__ == "__main__":
    main()
