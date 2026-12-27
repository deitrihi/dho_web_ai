# 선박·직업 외 목록의 상단 필터(카테고리별 칸 목록 → 요청 인자 해석, SQL 조건, 주소 인자, 선택지 쿼리)를 만드는 모듈
import re

from psycopg import sql as pgsql

# 카테고리별 필터 칸(정제 칸 이름, 화면 순서). 칸 종류는 정제 칸 타입으로 정한다(kind). 목록별 조건은 여기서 고친다.
# 튜플로 묶은 칸은 화면에서 한 줄에 나란히 놓는다.
FILTERS = {
    # 세계
    "city": ["도시 종류", "소속 국가", "문화권", "지역", "해역", "시설"],
    "field": ["필드 종류", "지역", "해역"],
    "sea": ["해역 그룹", "최대 속도 증가(%)", "파도", "조류"],
    "nation": ["플레이어 국가", "NPC 국가"],
    "culture": ["문화권 그룹"],
    "event": ["이벤트 분류"],
    "historicalEvent": ["연도"],
    "privateFarm": ["지역", "해역"],
    "liner": ["정기선 종류", "출발 도시", "도착 도시", "항해시간(분)", "비용"],
    # NPC
    "landNpc": ["레벨"],
    "marineNpc": ["국적", "함대 수", "패널티 레벨"],
    "ganador": ["분류", "내구도", "공격력", "방어력"],
    "cityNpc": ["우대 보고", "도시"],
    "sellerNpc": ["거래 수단", "소속 도시"],
    # 아이템
    "equipment": ["장비 부위", "무기 종류", ("성별", "직업 계열"), ("공격력", "방어력"), "스킬 보너스"],
    "consumable": ["분류", "세부 분류", "거래 불가"],
    "tradeGoods": ["품목 종류", "교역품 카테고리", "문화권", "거래 불가"],
    "recipe": ["생산 분류", "자택생산"],
    "recipeBook": ["생산 분류"],
    "transmutation": ["정책", "기본소재 분류", "소피아"],
    "furniture": ["수납 종류", "수납 증가"],
    "ornament": ["제작자", "제작 의뢰", "제작 비용"],
    "certificate": ["분류"],
    "itemEffect": ["분류", "세부 분류"],
    "equippedEffect": ["범위"],
    "installationEffect": ["범위"],
    "itemShop": ["분류"],
    # 선박
    "shipSkill": ["범위", "자동효과", "행동력"],
    "shipMaterial": ["재료 종류", "장착 선박 크기", "장착 추진 방식", "거래 불가"],
    "shipBaseMaterial": ["일반 건조"],
    "gradePerformance": ["선박 크기", "선박 형식", "그레이드"],
    "gradeBonus": ["분류"],
    "cannon": ["포 위치", "포탄 종류", "관통력", "사정거리"],
    "studdingSail": ["돛 종류", "세로돛", "가로돛", "거래 불가"],
    "figurehead": ["내구도", "포탄 회피"],
    "extraArmor": ["장갑", "항해속도", "거래 불가"],
    "specialEquipment": ["사정범위", "화력"],
    "sailorEquipment": ["세로돛", "가로돛", "선회"],
    "shipDecor": ["장착 부위"],
    # 인물·스킬
    "skill": ["계열", "기관", "부관담당", "범위", "자동효과"],
    "skillRefinementEffect": ["자동효과"],
    "research": ["계열", "기관", "직업", "연구동 Lv"],
    "major": ["계열", "기관"],
    "researchAction": ["계열"],
    "technic": ["테크닉 종류", "무기 종류", "랭크"],
    "courtRank": ["레벨", "필요 명성"],
    "aide": ["계열", "성별", "국적", "직업", "구조"],
    "pet": ["아팔타멘토 랭크"],
    # 모험
    "quest": ["계열", "종류", "특징", "의뢰 장소", "액션 스킬", "패시브 스킬"],
    "discovery": ["대분류", "소분류", "발견 방법 종류", "카드 포인트"],
    "shipwreck": ["해역", "망망대해 가능"],
    "dungeon": ["분류", "랭크"],
    "treasureMap": ["분류", "학문 분야", "서고"],
    "treasureBox": ["가격(원)"],
    "legacy": ["위치", "테마"],
    "legacyClue": ["획득 방법", "테마"],
    "treasureHuntTheme": ["랭크"],
    "relic": ["테마"],
    "relicClue": ["테마", "랭크"],
    "debateCombo": ["효과 종류", "포인트 합계"],
    "memorialAlbum": ["분류", "보상 도시"],
}
# 퀘스트 '필요 스킬'을 스킬 종류로 나눈 칸(목록 열·필터) — 언어 계열이 먼저, 그다음 행동력이 있으면 액션, 자동효과면 패시브
SKILL_COL = "필요 스킬"
SKILL_PARTS = ["액션 스킬", "패시브 스킬", "언어"]
SKILL_PART_SQL = """CASE WHEN s."계열" = '언어' THEN '언어' WHEN s."행동력" IS NOT NULL THEN '액션 스킬' WHEN s."자동효과" THEN '패시브 스킬' END"""
CHECKBOX_MAX = 30  # 값 고르기 선택지가 이보다 많으면 체크박스 대신 드롭다운(하나만)
REF_RE = re.compile(r"→(\w+)")  # 단일 참조(→region, item_id 정수)
REFS_RE = re.compile(r"→(\w+)\[\]")  # 참조 목록(→city[], jsonb [{category, item_id, name}])
AMOUNTS_RE = re.compile(r"→(\w+)×\w+\[\]")  # 참조×수치 목록(→skill×수치[], jsonb [{<키>: 참조, <수치>: n}])
AND_ARG = "and"  # 이 인자가 1이면 refs·amounts 칸에서 고른 대상을 모두 가진 항목만(기본은 하나라도)
MULTI_KINDS = ("refs", "amounts")  # 여러 개 고를 때 OR/AND를 고를 수 있는 종류
LINE_ORDER = ["모험", "교역", "전투"]  # 스킬 계열별 묶음 순서(그 밖의 계열은 뒤에)


def kind(field: dict) -> str | None:
    """정제 칸 → 필터 종류. choice: 값 고르기(텍스트), ref: 참조 고르기(item_id), range: n ~ N, bool: 예/아니오,
    tags: 텍스트 목록에서 고른 값을 모두 가진 항목, refs: 참조 목록에 고른 대상이 하나라도 있는 항목,
    amounts: 참조×수치 목록에 고른 대상이 하나라도 있는 항목. 그 밖(묶음 값 등)은 None."""
    t, col = field["type"], field["column_type"]
    if REFS_RE.fullmatch(t):
        return "refs"
    if AMOUNTS_RE.fullmatch(t):
        return "amounts"
    if col == "integer":
        return "ref" if REF_RE.fullmatch(t) else "range"
    return {"text": "choice", "boolean": "bool", "text[]": "tags"}.get(col)


def specs(category: str, fields: list[dict]) -> list[dict]:
    """카테고리의 필터 칸 [{name, kind, target, row}] — FILTERS 순서, 정제 칸에 없거나 종류를 못 정하는 칸은 뺀다.
    row는 화면 줄 번호(튜플로 묶은 칸은 같은 줄). 스킬 종류로 나눈 칸(SKILL_PARTS)은 col에 실제 정제 칸 이름."""
    by_name = {f["name"]: f for f in fields}
    out = []
    for row, entry in enumerate(FILTERS.get(category, [])):
        for name in entry if isinstance(entry, tuple) else (entry,):
            col = SKILL_COL if name in SKILL_PARTS else name
            f = by_name.get(col)
            if f and (k := kind(f)):
                m = REF_RE.fullmatch(f["type"]) or REFS_RE.fullmatch(f["type"]) or AMOUNTS_RE.fullmatch(f["type"])
                out.append({"name": name, "kind": k, "target": m[1] if m else None, "row": row,
                            **({"col": col} if col != name else {})})
    return out


def _int(v) -> int | None:
    v = (v or "").strip()
    return int(v) if re.fullmatch(r"-?\d+", v) else None


def parse(args, spec: list[dict]) -> dict:
    """요청 인자(MultiDict) → {칸 이름: 값}. choice·tags는 [텍스트], ref·refs·amounts는 [item_id], range는 (이상, 이하), bool은 True/False.
    고르지 않은 칸은 넣지 않는다. 인자 이름은 칸 이름, 범위는 <칸>_min·<칸>_max. and=1이면 {AND_ARG: True}도."""
    f = {AND_ARG: True} if args.get(AND_ARG) == "1" else {}
    for s in spec:
        name = s["name"]
        if s["kind"] in ("choice", "tags"):
            v = [x for x in args.getlist(name) if x]
        elif s["kind"] in ("ref", "refs", "amounts"):
            v = [n for x in args.getlist(name) if (n := _int(x)) is not None]
        elif s["kind"] == "bool":
            v = {"1": True, "0": False}.get(args.get(name))
        else:
            low, high = _int(args.get(f"{name}_min")), _int(args.get(f"{name}_max"))
            v = (low, high) if low is not None or high is not None else None
        if v or v is False:
            f[name] = v
    return f


def where(f: dict, spec: list[dict]) -> tuple[pgsql.Composed, list]:
    """필터 → (' AND …' 조건, 인자). 정제 표 별칭은 r. 범위는 값이 없는 항목을 뺀다, 참/거짓은 값이 없으면 거짓.
    refs·amounts는 고른 대상 중 하나라도, f[AND_ARG]면 고른 대상마다 조건을 하나씩(모두 가진 항목)."""
    parts, params = [], []
    groups = lambda v: [[x] for x in v] if f.get(AND_ARG) else [v]
    for s in spec:
        if (v := f.get(s["name"])) is None:
            continue
        col = pgsql.Identifier("r", s.get("col", s["name"]).replace("%", "%%"))
        if s["kind"] in ("choice", "ref"):
            parts.append(pgsql.SQL(" AND {} = ANY(%s)").format(col))
            params.append(v)
        elif s["kind"] == "tags":
            parts.append(pgsql.SQL(" AND {} @> %s::text[]").format(col))
            params.append(v)
        elif s["kind"] == "refs":
            for g in groups(v):
                parts.append(pgsql.SQL(" AND EXISTS (SELECT 1 FROM jsonb_array_elements({}) e "
                                       "WHERE (e->>'item_id')::int = ANY(%s))").format(col))
                params.append(g)
        elif s["kind"] == "amounts":
            # 키 이름과 상관없이 각 원소 안의 참조 item_id
            for g in groups(v):
                parts.append(pgsql.SQL(" AND EXISTS (SELECT 1 FROM jsonb_array_elements({}) e CROSS JOIN jsonb_each(e) kv "
                                       "WHERE jsonb_typeof(kv.value) = 'object' AND (kv.value->>'item_id')::int = ANY(%s))"
                                       ).format(col))
                params.append(g)
        elif s["kind"] == "bool":
            parts.append(pgsql.SQL(" AND COALESCE({}, false) = %s").format(col))
            params.append(v)
        else:
            for bound, op in zip(v, (">=", "<=")):
                if bound is not None:
                    parts.append(pgsql.SQL(" AND {} {} %s").format(col, pgsql.SQL(op)))
                    params.append(bound)
    return pgsql.Composed(parts), params


def amounts_order(name: str, ids: list[int]) -> pgsql.Composed:
    """참조×수치 칸(스킬 보너스)의 정렬 식 — 필터로 고른 대상들의 수치 합계."""
    return pgsql.SQL("(SELECT SUM((e->>'수치')::int) FROM jsonb_array_elements({}) e CROSS JOIN jsonb_each(e) kv "
                     "WHERE jsonb_typeof(kv.value) = 'object' AND (kv.value->>'item_id')::int = ANY({}))"
                     ).format(pgsql.Identifier("r", name), pgsql.Literal(ids))


def query_pairs(f: dict, spec: list[dict]) -> list[tuple[str, str]]:
    """정렬·페이지 이동 링크에 그대로 실어 보낼 (인자, 값) 목록."""
    pairs = []
    for s in spec:
        if (v := f.get(s["name"])) is None:
            continue
        name = s["name"]
        if s["kind"] == "bool":
            pairs.append((name, "1" if v else "0"))
        elif s["kind"] == "range":
            pairs += [(f"{name}_{end}", str(b)) for end, b in zip(("min", "max"), v) if b is not None]
        else:
            pairs += [(name, str(x)) for x in v]
    if f.get(AND_ARG):
        pairs.append((AND_ARG, "1"))
    return pairs


def options_query(category: str, s: dict) -> pgsql.Composed | None:
    """선택지 쿼리(행: v 값, label 보여줄 이름) — 정제 표에 있는 값만. choice·tags는 값 이름순, ref·refs·amounts는 대상 이름순.
    amounts는 grp(묶음 이름) 칸도 — 대상이 스킬이면 스킬 계열, 아니면 NULL."""
    table, col = pgsql.Identifier("refined", category), pgsql.Identifier(s.get("col", s["name"]).replace("%", "%%"))
    if s["kind"] == "choice":
        return pgsql.SQL("SELECT DISTINCT {c} AS v, {c} AS label FROM {t} WHERE {c} IS NOT NULL ORDER BY 1").format(c=col, t=table)
    if s["kind"] == "tags":
        return pgsql.SQL("SELECT DISTINCT x AS v, x AS label FROM {t} CROSS JOIN unnest({c}) x WHERE x <> '' ORDER BY 1"
                         ).format(c=col, t=table)
    if s["kind"] == "ref":
        return pgsql.SQL("SELECT DISTINCT r.{c} AS v, COALESCE(ic.name, ic.title, r.{c}::text) AS label FROM {t} r "
                         "LEFT JOIN items_core ic ON ic.category = {target} AND ic.item_id = r.{c} "
                         "WHERE r.{c} IS NOT NULL ORDER BY 2").format(c=col, t=table, target=pgsql.Literal(s["target"]))
    if s["kind"] == "refs":
        return pgsql.SQL("SELECT DISTINCT (e->>'item_id')::int AS v, e->>'name' AS label FROM {t} "
                         "CROSS JOIN jsonb_array_elements({c}) e WHERE e->>'category' = {target} AND e->>'item_id' IS NOT NULL "
                         "ORDER BY 2").format(c=col, t=table, target=pgsql.Literal(s["target"]))
    if s["kind"] == "amounts":
        skill = s["target"] == "skill"
        return pgsql.SQL("SELECT DISTINCT (kv.value->>'item_id')::int AS v, kv.value->>'name' AS label, {grp} AS grp FROM {t} "
                         "CROSS JOIN jsonb_array_elements({c}) e CROSS JOIN jsonb_each(e) kv {join}"
                         "WHERE jsonb_typeof(kv.value) = 'object' AND kv.value->>'category' = {target} "
                         "AND kv.value->>'item_id' IS NOT NULL{part} ORDER BY 2").format(
            c=col, t=table, target=pgsql.Literal(s["target"]),
            part=pgsql.SQL(" AND {} = {}").format(pgsql.SQL(SKILL_PART_SQL), pgsql.Literal(s["name"])) if "col" in s else pgsql.SQL(""),
            grp=pgsql.SQL('s."계열"' if skill else "NULL::text"),
            join=pgsql.SQL("LEFT JOIN refined.skill s ON s.item_id = (kv.value->>'item_id')::int " if skill else ""))
    return None
