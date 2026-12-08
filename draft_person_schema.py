#!/usr/bin/env python3
# 인물·스킬 그룹 11개 카테고리의 정제 스키마 초안(기본 속성 + 파싱 규칙)을 원본 데이터에 적용해 검증 보고서를 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python draft_person_schema.py [출력파일]   # 기본: 정제-스키마-초안-인물.md

DB는 읽기만 한다. 수치 붙은 링크(linked_amounts)는 아이템 그룹, 레벨 표기(levels)는 선박 그룹 규칙을 가져다 쓴다.
"""
import re
import sys

from draft_item_schema import linked_amounts
from draft_ship_schema import action_cost, levels
from schema_draft import (
    Field, Item, ParseError, Relation, build_report, cell, int_with_unit, many_links, no_tip, one_link, plain_int, ref,
    safe, table_links,
)

OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "정제-스키마-초안-인물.md"
GROUP = "인물 · 스킬"

DECISIONS = [
    "(앞 그룹에서 확정) 두캇은 숫자만 저장해 'N 두캇'으로 표시, 수치 붙은 링크 [대상, 수치], '?'(툴팁 아이콘 자리) 제거.",
    "스킬별 보너스 장비 목록은 장비 쪽 '스킬 보너스'에서 거꾸로 만든다 — 스킬 페이지 장비품 표는 일부만 실림(장비효과와 같은 결정).",
    "'*' 표시는 **전문 스킬** — 기본 +1 보정치를 갖고 최대 랭크를 16까지 올릴 수 있는 경우가 있다(사용자 확인). 직업의 우대 스킬, "
    "스킬의 우대 직업(그 직업에서 이 스킬이 전문)에 '전문' 참/거짓으로 남긴다.",
    "분류 '협회 교역'·'대학 모험'은 기관(협회/대학) + 계열로 나눈다(연구·전공도 같음).",
    "호칭 효과(최대 6줄 자유 서술)는 줄 단위 목록.",
    "부관 스킬 표의 모험/교역/전투 숫자는 그 스킬을 배우고 활성화하는 데 필요한 부관 레벨, 특성(감시 40)은 필요 능력치다"
    "(사용자 확인). 부관은 플레이어처럼 모험·교역·전투 레벨과 별도로 항해장·감시·회계사·창고당번·부함장·선의 능력치를 가지며, "
    "능력치는 해당 레벨이 8~10이 되면 초기값을 받고 100까지(특정 퀘스트 후 120까지) 오른다.",
]
OPEN_QUESTIONS: list[str] = []

# ---------------------------------------------------------------------------
# 인물·스킬 그룹 고유 규칙
# ---------------------------------------------------------------------------

ORGS = {"협회", "대학"}


def split_org(item: Item, part: str):
    """'협회 교역' → 기관 협회 / 계열 교역, '부관선장' → 기관 없음 / 계열 부관선장."""
    t = item.text("분류")
    if t is None:
        return None
    head, _, rest = t.partition(" ")
    org, line = (head, rest) if head in ORGS and rest else (None, t)
    return org if part == "기관" else line


def starred_links(item: Item, label: str, category: str):
    """'고고학자 * , 대모험가 , …' → [{대상, 표시}] — 링크 뒤에 '*'가 붙었으면 표시 참."""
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
            raise ParseError(f"링크 '{l.get('text')}' 위치를 못 찾음: {t!r}")
        end = idx + len(l.get("text") or "")
        nxt = t.find(",", end)
        tail = t[end:nxt if nxt >= 0 else len(t)]
        out.append({"대상": ref(l), "전문": "*" in tail})  # '*' = 전문 스킬(사용자 확인)
        pos = end
    return out


def kind_rows(item: Item, table: str):
    """'종류 / 내용' 표 → [{종류, 내용(원문), 대상(첫 링크)}]."""
    out = []
    for headers, rows in item.tables.get(table, []):
        if headers[:2] != ["종류", "내용"]:
            raise ParseError(f"'{table}' 표 헤더가 다름: {headers}")
        for r in rows:
            row = {"종류": no_tip(r[0].get("text", "")), "내용": no_tip(r[1].get("text", "")) or ""}  # '스킬?' → '스킬' 
            if r[1].get("links"):
                row["대상"] = ref(r[1]["links"][0])
            out.append(row)
    return out or None


def ref_qty_rows(item: Item, table: str, ref_col: str, qty_col: str, qty_key: str):
    """표의 (참조 칸, 수치 칸) → [{참조 칸 이름: 참조, qty_key: 정수}]."""
    out = []
    for headers, rows in item.tables.get(table, []):
        cells_by = [{h: r[k] for k, h in enumerate(headers) if k < len(r)} for r in rows]
        for c in cells_by:
            links = c.get(ref_col, {}).get("links", [])
            q = c.get(qty_col, {}).get("text", "").replace(",", "").strip()
            out.append({ref_col: ref(links[0]) if links else c.get(ref_col, {}).get("text"),
                        qty_key: int(q) if q.lstrip("-").isdigit() else (q or None)})
    return out or None


def job_levels(item: Item):
    """직업 필요 레벨: '필요' 표(레벨 / 모험 Lv 1, 합계 Lv 1) 또는 '필요 종류'·'필요 내용' 속성 → {모험: 1, 합계: 1}."""
    rows = kind_rows(item, "필요") or []
    if not rows and item.text("필요 종류"):
        rows = [{"종류": item.text("필요 종류"), "내용": item.text("필요 내용")}]
    if not rows:
        return None
    if any(r["종류"] != "레벨" for r in rows):
        raise ParseError(f"레벨 외 필요 조건: {rows}")
    out = {}
    for r in rows:
        out.update(levels(r["내용"]))
    return out


def traits(text: str | None):
    """'항해장 : 65, 감시 : 55, …' → {항해장: 65, 감시: 55, …}."""
    if text is None:
        return None
    out = {}
    for part in [p.strip() for p in text.split(",") if p.strip()]:
        m = re.fullmatch(r"(\S+) : (\d+)", part)
        if not m:
            raise ParseError(f"'특성 : 수치' 형식 아님: {part!r}")
        out[m.group(1)] = int(m.group(2))
    return out


def aide_skills(item: Item):
    """부관 '스킬' 표 → [{분류, 스킬, 필요 레벨{모험, 교역, 전투}, 필요 능력치{감시: 40}}] — 스킬을 배우고 활성화하는 조건(사용자 확인)."""
    out = []
    for headers, rows in item.tables.get("스킬", []):
        for r in rows:
            c = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            skill = c.get("스킬", {}).get("links", [])
            trait = c.get("특성", {}).get("text", "").strip().strip("-").strip()  # '-'는 값 없음
            tm = re.fullmatch(r"(\S+) (\d+)", trait)
            if trait and not tm:
                raise ParseError(f"특성 형식 아님: {trait!r}")
            need = {}
            for k in ("모험", "교역", "전투"):
                v = c.get(k, {}).get("text", "").strip()
                if v.isdigit():
                    need[k] = int(v)
            out.append({"분류": c.get("분류", {}).get("text"),
                        "스킬": ref(skill[0]) if skill else c.get("스킬", {}).get("text"),
                        "필요 레벨": need or None,
                        "필요 능력치": {tm.group(1): int(tm.group(2))} if tm else None})
    return out or None


def pet_skills(item: Item):
    """애완동물 '스킬' 표(스킬, 랭크, 친밀도) → [{스킬, 랭크, 친밀도}]."""
    out = []
    for headers, rows in item.tables.get("스킬", []):
        for r in rows:
            c = {h: r[k] for k, h in enumerate(headers) if k < len(r)}
            skill = c.get("스킬", {}).get("links", [])
            out.append({"스킬": ref(skill[0]) if skill else c.get("스킬", {}).get("text"),
                        "랭크": int(c["랭크"]["text"]) if c.get("랭크", {}).get("text", "").isdigit() else None,
                        "친밀도": int(c["친밀도"]["text"]) if c.get("친밀도", {}).get("text", "").isdigit() else None})
    return out or None


def research_actions(item: Item):
    return ref_qty_rows(item, "연구 행동", "연구 행동", "페이지", "페이지")


SCHEMA: dict[str, tuple[list[Field], list[Relation]]] = {
    "skill": (
        [
            Field("계열", "enum", "분류", "'협회 교역' → 교역, '부관' → 부관", lambda i: split_org(i, "계열")),
            Field("기관", "enum", "분류", "'협회 교역' → 협회 (협회/대학만)", lambda i: split_org(i, "기관")),
            Field("부관담당", "enum", "부관담당", "6종", lambda i: i.text("부관담당")),
            Field("행동력", "int", "행동력", "숫자면 소모 행동력, '자동효과'면 비움", action_cost),
            Field("자동효과", "bool", "행동력", "'자동효과'면 참", lambda i: i.text("행동력") == "자동효과"),
            Field("범위", "enum", "범위", "자신/함대", lambda i: i.text("범위")),
            Field("습득 비용", "두캇", "습득 비용", "'n 두캇' → 숫자만", lambda i: int_with_unit(i, "습득 비용", "두캇")),
            Field("장착 비용(학점)", "int", "장착 비용", "'1,500 학점' → 1500", lambda i: int_with_unit(i, "장착 비용", "학점")),
            Field("연성 효과", "→skillRefinementEffect", "연성 효과", "링크 1개", lambda i: one_link(i, "연성 효과", "skillRefinementEffect")),
            Field("우대 직업", "→job×전문[]", "우대 직업", "링크 목록, '*' 붙은 직업은 전문 참(그 직업의 전문 스킬)",
                  lambda i: starred_links(i, "우대 직업", "job")),
            Field("연구", "→research", "연구", "링크 1개(이 스킬을 주는 연구)", lambda i: one_link(i, "연구", "research")),
            Field("최대 랭크 조정", "→skill×랭크[]", "최대 랭크 조정", "'지리학 17, 인식 17' → [스킬, 랭크]",
                  lambda i: linked_amounts(i, "최대 랭크 조정", "skill", "스킬", "랭크")),
            Field("습득 조건", "조건[]", "습득 조건 표", "[종류(레벨/스킬), 내용, 대상]", lambda i: kind_rows(i, "습득 조건")),
            Field("보너스 장비", "→equipment×수치[]", "장비품의 '스킬' 속성", "장비 쪽에서 거꾸로 모음(스킬 페이지 표는 일부만 실림)",
                  lambda i: SKILL_EQUIPS.get(i.item_id), "보너스 수치 큰 순"),
        ],
        [
            Relation("습득 NPC", "스킬 습득", "도시 인물", "cityNpc", "지역·도시 칸 동반"),
            Relation("사용 도시", "사용 도시", "도시", "city", "언어 스킬이 통하는 도시"),
            Relation("효과 아이템", "효과 아이템", "아이템", "*"),
            Relation("보유 부관", "부관", "부관", "aide"),
            Relation("보유 애완동물", "애완동물", "애완동물", "pet"),
        ],
    ),
    "skillRefinementEffect": (
        [
            Field("행동력", "int", "행동력", "숫자면 소모 행동력, '자동효과'면 비움", action_cost),
            Field("자동효과", "bool", "행동력", "'자동효과'면 참", lambda i: i.text("행동력") == "자동효과"),
            Field("스킬", "→skill[]", "스킬", "링크 목록", lambda i: many_links(i, "스킬", "skill")),
        ],
        [],
    ),
    "research": (
        [
            Field("계열", "enum", "분류", "'협회 교역' → 교역", lambda i: split_org(i, "계열")),
            Field("기관", "enum", "분류", "'협회 교역' → 협회", lambda i: split_org(i, "기관")),
            Field("연구동 Lv", "int", "연구동 Lv", "정수", lambda i: plain_int(i, "연구동 Lv")),
            Field("필요 페이지", "int", "필요 페이지", "정수", lambda i: plain_int(i, "필요 페이지")),
            Field("전공", "→major", "전공", "링크 1개", lambda i: one_link(i, "전공", "major")),
            Field("직업", "→job", "직업", "링크 1개(직업 연구)", lambda i: one_link(i, "직업", "job")),
            Field("연구 행동", "→researchAction×페이지[]", "연구 행동 표", "[연구 행동, 페이지]", research_actions),
            Field("보상", "조건[]", "보상 표", "[종류(스킬/학점), 내용, 대상]", lambda i: kind_rows(i, "보상")),
        ],
        [],
    ),
    "major": (
        [
            Field("계열", "enum", "분류", "'협회 교역' → 교역", lambda i: split_org(i, "계열")),
            Field("기관", "enum", "분류", "'협회 교역' → 협회", lambda i: split_org(i, "기관")),
            Field("습득 조건", "조건[]", "습득 조건 표", "[종류(연구동 Lv/스킬/논문 제출/직업/기타), 내용, 대상]",
                  lambda i: kind_rows(i, "습득 조건")),
        ],
        [Relation("연구", "연구", "연구", "research", "전공·획득 스킬 칸 동반")],
    ),
    "researchAction": (
        [Field("계열", "enum", "분류", "모험/교역/전투", lambda i: i.text("분류"))],
        [],
    ),
    "technic": (
        [
            Field("테크닉 종류", "enum", "테크닉 종류", "6종", lambda i: i.text("테크닉 종류")),
            Field("무기 종류", "enum", "무기 종류", "9종(장비 무기 종류와 같은 이름)", lambda i: i.text("무기 종류")),
            *[Field(s, "int", s, "정수", (lambda s: lambda i: plain_int(i, s))(s))
              for s in ["랭크", "소비 게이지", "사정거리", "범위"]],
            Field("효과", "text", "효과", "원문", lambda i: i.text("효과")),
            Field("습득 조건", "조건[]", "습득 조건 표", "[종류(스킬/테크닉/테크닉 랭크), 내용, 대상]", lambda i: kind_rows(i, "습득 조건")),
        ],
        [
            Relation("사용 육상 NPC", "육상 NPC", "육상 NPC", "landNpc", "레벨·특징 칸 동반"),
            Relation("습득 퀘스트", "퀘스트", "내용", "quest"),
        ],
    ),
    "job": (
        [
            Field("계열", "enum", "분류", "교역/모험/전투", lambda i: i.text("분류")),
            Field("전직 비용", "두캇", "비용", "'n 두캇' → 숫자만", lambda i: int_with_unit(i, "비용", "두캇")),
            Field("우대 스킬", "→skill×전문[]", "우대 스킬", "링크 목록, '*' 붙은 스킬은 전문 참(+1 보정, 최대 랭크 16 가능)",
                  lambda i: starred_links(i, "우대 스킬", "skill")),
            Field("추천장", "→certificate", "추천장", "링크 1개", lambda i: one_link(i, "추천장", "certificate")),
            Field("필요 레벨", "레벨{}", "필요 표 / 필요 종류·필요 내용", "'모험 Lv 1, 합계 Lv 1' → {모험: 1, 합계: 1}", job_levels),
        ],
        [Relation("직업 연구", "연구", "연구", "research", "전공·획득 스킬 칸 동반")],
    ),
    "title": (
        [
            Field("획득 조건", "text", "필요", "원문(퀘스트 완료·생산 15랭 등 자유 서술)", lambda i: i.text("필요")),
            Field("효과", "text[]", "효과", "줄 단위 목록",
                  lambda i: [l.strip() for l in i.text("효과").split("\n") if l.strip()] if i.text("효과") else None),
        ],
        [
            Relation("관련 퀘스트", "퀘스트", "내용", "quest", "발견물 칸 동반"),
            Relation("관련 발견물", "퀘스트", "발견물", "discovery"),
            Relation("보상 장비", "장비품", "장비품", "equipment"),
        ],
    ),
    "courtRank": (
        [
            Field("레벨", "int", "레벨", "정수", lambda i: plain_int(i, "레벨")),
            Field("오스만 작위", "text", "오스만", "오스만 투르크 쪽 이름", lambda i: i.text("오스만")),
            Field("왕립 함대 작위", "text", "왕립 함대", "왕립 함대 쪽 이름", lambda i: i.text("왕립 함대")),
            Field("필요 명성", "int", "명성", "정수", lambda i: plain_int(i, "명성")),
        ],
        [],
    ),
    "aide": (
        [
            Field("계열", "enum", "분류", "전투/모험/교역", lambda i: i.text("분류")),
            Field("성별", "enum", "성별", "남성/여성", lambda i: i.text("성별")),
            Field("직업", "→job", "직업", "링크 1개", lambda i: one_link(i, "직업", "job")),
            Field("국적", "→nation", "국적", "링크 1개", lambda i: one_link(i, "국적", "nation")),
            Field("고용 도시", "→city[]", "고용 도시", "링크 목록", lambda i: many_links(i, "고용 도시", "city")),
            Field("최고 필요 레벨", "레벨{}", "최고 필요 레벨", "'모험 Lv 20, …' → {모험: 20, …}", lambda i: levels(i.text("최고 필요 레벨"))),
            Field("최고 필요 능력치", "능력치{}", "최고 필요 특성", "'항해장 : 65, …' → {항해장: 65, …} (모든 스킬 활성화에 필요한 최고값)",
                  lambda i: traits(i.text("최고 필요 특성"))),
            Field("구조", "bool", "구조", "'Y'면 참(구조 해역에서 만날 수 있음)", lambda i: i.text("구조") == "Y"),
            Field("스킬", "스킬×필요 레벨×능력치[]", "스킬 표", "[분류, 스킬, 필요 레벨{모험·교역·전투}, 필요 능력치{감시: 40}]", aide_skills),
        ],
        [Relation("구조 해역", "구조 해역", "해역", "sea")],
    ),
    "pet": (
        [
            Field("아팔타멘토 랭크", "int", "아팔타멘토 랭크", "정수", lambda i: plain_int(i, "아팔타멘토 랭크")),
            Field("권리서", "→consumable[]", "권리서", "링크 목록(색상별 권리서)", lambda i: many_links(i, "권리서", "consumable")),
            Field("먹이", "→consumable×친밀도[]", "먹이 표", "[먹이, 친밀도]", lambda i: ref_qty_rows(i, "먹이", "먹이", "친밀도", "친밀도")),
            Field("스킬", "→skill×랭크×친밀도[]", "스킬 표", "[스킬, 랭크, 필요 친밀도]", pet_skills),
        ],
        [],
    ),
}

# ---------------------------------------------------------------------------
# 교차 검증
# ---------------------------------------------------------------------------


def cross_checks(items) -> list[tuple[str, int, int, list[str]]]:
    results = []

    def check(title, pairs):
        bad = [m for ok, m in pairs if not ok]
        results.append((title, len(pairs), len(bad), bad[:5]))

    major_res = {m.item_id: {l["item_id"] for l in table_links(m, "연구", "연구", "research")} for m in items["major"].values()}
    pairs = []
    for r in items["research"].values():
        mj = safe(lambda: one_link(r, "전공", "major"))
        if mj:
            pairs.append((r.item_id in major_res.get(mj["item_id"], set()), f"{r.name}: 전공 '{mj['name']}'의 연구 표에 없음"))
    check("연구의 전공 → 전공의 연구 표", pairs)

    cert_jobs = {c.item_id: {l["item_id"] for l in table_links(c, "직업", "직업", "job")} for c in items["certificate"].values()}
    pairs = []
    for j in items["job"].values():
        c = safe(lambda: one_link(j, "추천장", "certificate"))
        if c:
            pairs.append((j.item_id in cert_jobs.get(c["item_id"], set()), f"{j.name}: 추천장 '{c['name']}'의 직업 표에 없음"))
    check("직업의 추천장 → 추천장의 직업 표", pairs)

    res_skills = {r.item_id: {x["대상"]["item_id"] for x in safe(lambda: kind_rows(r, "보상")) or [] if x.get("대상")}
                  for r in items["research"].values()}
    pairs = []
    for s in items["skill"].values():
        r = safe(lambda: one_link(s, "연구", "research"))
        if r:
            pairs.append((s.item_id in res_skills.get(r["item_id"], set()), f"{s.name}: 연구 '{r['name']}'의 보상에 없음"))
    check("스킬의 연구 → 연구의 보상 스킬", pairs)

    bonus = {eq.item_id: {x["스킬"]["item_id"] for x in safe(lambda: linked_amounts(eq, "스킬", "skill", "스킬", "수치")) or []}
             for eq in items["equipment"].values()}
    pairs = [(s.item_id in bonus.get(l["item_id"], set()), f"{s.name}: 표의 '{l.get('text')}'에 그 스킬 보너스 없음")
             for s in items["skill"].values() for l in table_links(s, "장비품", "장비품", "equipment")]
    check("스킬의 장비품 표 → 장비의 스킬 보너스", pairs)
    listed = sum(1 for p in pairs)
    total = sum(len(v) for v in bonus.values())
    results.append(("(참고) 장비 스킬 보너스 중 스킬 쪽 장비품 표에 실린 수", total, 0,
                    [f"스킬 페이지 표에 실린 건 {listed}건뿐 — 스킬별 보너스 장비 목록은 장비 쪽에서 역으로 만든다(확정)"]))

    npc_tech = {n.item_id: {l["item_id"] for l in table_links(n, "테크닉", "테크닉", "technic")} for n in items["landNpc"].values()}
    pairs = [(t.item_id in npc_tech.get(l["item_id"], set()), f"{t.name}: 육상NPC '{l.get('text')}'의 테크닉 표에 없음")
             for t in items["technic"].values() for l in table_links(t, "육상 NPC", "육상 NPC", "landNpc")]
    check("테크닉의 육상 NPC → 육상NPC의 사용 테크닉", pairs)

    skill_aides = {s.item_id: {l["item_id"] for l in table_links(s, "부관", "부관", "aide")} for s in items["skill"].values()}
    pairs = []
    for a in items["aide"].values():
        for row in safe(lambda: aide_skills(a)) or []:
            if isinstance(row["스킬"], dict):
                pairs.append((a.item_id in skill_aides.get(row["스킬"]["item_id"], set()),
                              f"{a.name}: 스킬 '{row['스킬']['name']}'의 부관 표에 없음"))
    check("부관의 스킬 → 스킬의 부관 표", pairs)
    return results


def person_sections(items) -> list[str]:
    out = ["", "## 교차 검증", "", "같은 사실이 두 곳에 기록된 경우 서로 맞는지 확인했다.", "",
           "| 검사 | 검사 건수 | 불일치 | 예시 |", "|---|---:|---:|---|"]
    for title, n, bad, ex in cross_checks(items):
        out.append(f"| {title} | {n:,} | {'**' + str(bad) + '**' if bad else 0} | {cell('<br>'.join(ex), 400) if ex else '–'} |")
    return out


SKILL_EQUIPS: dict[int, list[dict]] = {}  # 스킬 item_id → [{장비, 수치}] (prepare에서 채움)


def load_skill_equips(db) -> None:
    """스킬별 보너스 장비 목록을 장비 쪽 '스킬' 속성('사교 +3, …')에서 거꾸로 만든다."""
    from schema_draft import load_items
    for eq in load_items(db, ["equipment"])["equipment"].values():
        for x in safe(lambda: linked_amounts(eq, "스킬", "skill", "스킬", "수치")) or []:
            SKILL_EQUIPS.setdefault(x["스킬"]["item_id"], []).append(
                {"장비": {"category": "equipment", "item_id": eq.item_id, "name": eq.name}, "수치": x["수치"]})
    for rows in SKILL_EQUIPS.values():
        rows.sort(key=lambda r: (r["수치"] is None, -(r["수치"] or 0), r["장비"]["name"]))  # 수치 없는 장비는 뒤로


def main() -> None:
    build_report(GROUP, SCHEMA, OUTPUT, "draft_person_schema.py", DECISIONS, OPEN_QUESTIONS,
                 extra_slugs=("certificate", "equipment", "landNpc"), extra_sections=person_sections, prepare=load_skill_equips)


if __name__ == "__main__":
    main()
