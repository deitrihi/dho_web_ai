#!/usr/bin/env python3
# 세계 그룹 11개 카테고리의 정제 스키마 초안(기본 속성 + 파싱 규칙)을 원본 데이터에 적용해 검증 보고서를 만드는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python draft_world_schema.py [출력파일]   # 기본: 정제-스키마-초안-세계.md

DB는 읽기만 한다. 카테고리마다 FIELDS(기본 속성)와 RELATIONS(관계 = 표에서 뽑는 링크 목록)를
정의하고, 원본(raw_attrs/raw_tables)에 규칙을 적용해서 필드별 파싱 성공률·실패 예시·샘플 행을
보고서로 만든다. 규칙이 확정되면 이 정의를 그대로 정제 테이블 생성 스크립트로 옮긴다.
"""
import json
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Callable

from pg_conn import connect

OUTPUT = sys.argv[1] if len(sys.argv) > 1 else "정제-스키마-초안-세계.md"
GROUP = "세계"
SAMPLES_PER_CATEGORY = 5
FAIL_EXAMPLES = 3

# ---------------------------------------------------------------------------
# 원본 접근 헬퍼
# ---------------------------------------------------------------------------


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


def map_source(text: str | None):
    if text is None:
        return None
    m = re.search(r"지도 출처\s*:\s*(.+)$", text)
    if not m:
        raise ParseError(f"'지도 출처 :' 없음: {text!r}")
    return m.group(1).strip()


# ---------------------------------------------------------------------------
# 카테고리별 규칙
# ---------------------------------------------------------------------------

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
    "판매NPC '장소'는 '도시 + 건물'(런던 런던 상인조합 → 런던) 또는 '입구 도시 + 내륙 도시'"
    "(운대산 서안 → 서안, 런던 옥스포드 → 옥스포드)로 해석.",
    "도시 교역품 판매 = 판매NPC 목록 + 도시 판매 표 합집합. 교역품을 파는 판매NPC는 이름과 상관없이 역할 '교역품 상인'.",
    "게임 화폐는 두캇 하나 — 가격은 숫자만 저장하고 보여줄 때 'N 두캇'으로 표시.",
    "입항허가는 도시별 값을 그대로 사용(해역 그룹과 달라도 정답).",
    "문화권 그룹은 지역(region)과 연결하지 않고 별도 분류로 둔다.",
    "가격 없는 교역품(410행)은 물물교환 등으로 사는 품목일 수 있어 원본 그대로 비워 둔다.",
    "시대는 (세기, 기)로 이루어지고 한 대상이 여러 시대를 가질 수 있다 — '17세기 : 1, 2' = 17세기 1기·2기, "
    "'15세기 : 4, 5 16세기 : 1' = 15세기 4·5기 + 16세기 1기. '신화시대'·'기원전'은 특수 시대.",
]
OPEN_QUESTIONS = [
    "**기 없이 세기만 있는 시대** — 기가 없는 값은 '14세기'(17건)와 '19세기'(21건) 두 가지뿐이다(판매·레시피·가나돌). "
    "15~18세기는 항상 기(1~5)가 붙으므로, 이 둘은 '세기 전체'라기보다 게임 시대 범위(15~18세기) 앞뒤의 특수 시대로 보인다. "
    "'신화시대'·'기원전'처럼 특수 시대로 다룰지? 지금은 '기 미지정'으로 둔다.",
]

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


SPECIAL_ERAS = {"신화시대", "기원전"}
ERA_SEGMENT = re.compile(r"(\d+)세기(?:\s*:\s*([\d,\s]+?)(?=\s*\d+세기|$)|\s+(\d)기)?")


def eras(text: str | None):
    """시대 문자열 → [{세기, 기}] 목록. 하나의 대상이 여러 시대를 가질 수 있다(2026-11-14 사용자 확인).
    '16세기 5기' → [(16,5)], '17세기 : 1, 2' → [(17,1),(17,2)], '15세기 : 4, 5 16세기 : 1' → [(15,4),(15,5),(16,1)],
    '19세기'처럼 기가 없으면 기 None(세기 전체로 추정, 확인 필요), '신화시대'/'기원전'은 특수 시대."""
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
        k if isinstance(k, str) else (f"{k}세기 (기 미지정)" if v == [None] else f"{k}세기 {'·'.join(str(x) for x in v)}기")
        for k, v in parts.items()
    )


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


def place_city(place: str, city_by_name: list[tuple[str, int]]) -> int | None:
    """판매NPC '장소' → 도시 item_id. 앞부분이 도시 이름이고, 그 뒤가 또 도시 이름이면 뒤쪽 도시
    (입구 도시 + 내륙 도시: '운대산 서안' → 서안, '런던 옥스포드' → 옥스포드). 뒤가 건물 이름이면
    앞쪽 도시('런던 런던 상인조합' → 런던). city_by_name은 이름 긴 순 정렬."""
    for cname, cid in city_by_name:
        if place == cname:
            return cid
        if place.startswith(cname + " "):
            rest = place[len(cname) + 1:]
            inner = next((i for n, i in city_by_name if rest == n or rest.startswith(n + " ")), None)
            return inner or cid
    return None


# 교역품을 파는 판매NPC는 도시마다 이름만 다를 뿐 전부 같은 역할(2026-11-14 사용자 확인)
TRADE_SELLER_ROLE = "교역품 상인"
SALES_SAMPLE_CITIES = ["런던", "도버", "르아브르", "서안", "나가사키"]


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


def trade_sales_section(items: dict[str, dict[int, Item]]) -> list[str]:
    """도시 관계 '교역품 판매'를 판매NPC 목록 + 도시 판매 표 합집합으로 만들고 결과를 보여준다."""
    city_by_name = sorted(((c.name, c.item_id) for c in items["city"].values()), key=lambda x: -len(x[0]))
    merged: dict[tuple[int, int], dict] = {}
    fails: list[str] = []

    def add(city_id: int, good: dict, cols: dict, source: str, seller: str | None):
        key = (city_id, good["item_id"])
        row = merged.setdefault(key, {"도시": city_id, "품목": good.get("text"), "판매자": None, "가격": None,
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
        city_id = place_city(npc.text("장소") or "", city_by_name)
        if city_id:
            for good, cols in sale_rows(npc.tables.get("판매 아이템", [])):
                add(city_id, good, cols, "판매NPC", npc.name)
    for c in items["city"].values():
        for good, cols in sale_rows(c.tables.get("판매 아이템", [])):
            add(c.item_id, good, cols, "도시 표", None)

    rows = list(merged.values())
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
        f"- 시대 조건 있는 행: {sum(1 for r in rows if r['시대']):,} (기 미지정 {sum(1 for r in rows if r['시대'] and any(e.get('기') is None and '특수' not in e for e in r['시대'])):,}, "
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
        city_id = place_city(npc.text("장소") or "", city_by_name)
        if city_id:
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


def main() -> None:
    db = connect()
    categories = [
        (slug, label)
        for slug, label in db.execute(
            "SELECT slug, label_ko FROM category_localization WHERE group_title_ko = %s ORDER BY order_in_group", (GROUP,)
        )
    ]
    slugs = [s for s, _ in categories] + ["sellerNpc"]  # sellerNpc는 교차 검증용으로만 적재
    NATIONS.update({n: i for i, n in db.execute("SELECT item_id, name FROM items_core WHERE category = 'nation'")})
    known = {(c, i) for c, i in db.execute("SELECT category, item_id FROM items_core")}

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

    out = [
        f"# 정제 스키마 초안 — {GROUP} 그룹",
        "",
        "`draft_world_schema.py`가 원본 데이터에 초안 규칙을 적용해서 만든 검증 보고서다. 카테고리마다",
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
        fields, relations = SCHEMA.get(slug, ([], []))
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
                found = []
                for headers, rows in it.tables.get(rel.table, []):
                    if rel.column not in headers:
                        continue
                    col = headers.index(rel.column)
                    for r in rows:
                        if col < len(r):
                            found += [l for l in r[col].get("links", []) if rel.target == "*" or l.get("category") == rel.target]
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

    out += ["", "## 결정 사항", ""] + [f"- {d}" for d in DECISIONS]
    out += ["", "## 확인 필요", ""] + [f"{n}. {q}" for n, q in enumerate(OPEN_QUESTIONS, 1)]
    checks = ["", "## 교차 검증", "",
              "같은 사실이 두 곳에 기록된 경우 서로 맞는지 확인했다(파싱은 성공해도 내용이 어긋나는 경우).", "",
              "| 검사 | 검사 건수 | 불일치 | 예시 |", "|---|---:|---:|---|"]
    for title, n, bad, ex in cross_checks(items):
        checks.append(f"| {title} | {n:,} | {'**' + str(bad) + '**' if bad else 0} | {cell('<br>'.join(ex), 400) if ex else '–'} |")

    checks += trade_sales_section(items)

    with open(OUTPUT, "w", encoding="utf-8") as fp:
        fp.write("\n".join(out + checks + body) + "\n")
    print(f"{OUTPUT} 작성 완료 — {GROUP} 그룹 {len(categories)}개 카테고리")


if __name__ == "__main__":
    main()
