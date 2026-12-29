# 선박 목록 필터(용도·크기·추진 방식, 필요 레벨, 선박 스킬, 너도밤나무 기본성능)를 SQL 조건과 주소 인자로 바꾸는 모듈
from psycopg import sql as pgsql

CHOICES = {"use": "용도", "size": "선박 크기", "drive": "추진 방식"}  # 주소 인자 → 정제 칸
LEVELS = {"adv": "모험", "trade": "교역", "battle": "전투"}
SKILL_GROUPS = ["항해기술", "병기기술", "관리기술"]  # 선박 스킬을 나누는 줄 — 선박 스킬의 '필요 스킬' 이름
BEECH_STATS = ["내구도", "세로돛", "가로돛"]  # 기본 재질 %가 있는 성능(refined."shipBaseMaterial"의 '<성능>(%)')


def parse(args) -> dict:
    """요청 인자(MultiDict) → {use/size/drive: [값], levels: {모험: (이상, 이하)},
    skills: [선박 스킬 item_id], and: bool, beech: bool}. 두 기술이 필요한 스킬은 두 줄에서 같이 넘어와 중복을 뺀다.
    레벨은 <키>_min·<키>_max, 숫자가 아니면 없는 값(None), 둘 다 없으면 그 레벨은 거르지 않는다."""
    levels = {}
    for key, name in LEVELS.items():
        low, high = (int(v) if (v := (args.get(f"{key}_{end}") or "").strip()).isdigit() else None for end in ("min", "max"))
        if low is not None or high is not None:
            levels[name] = (low, high)
    return {**{key: [v for v in args.getlist(key) if v] for key in CHOICES},
            "levels": levels, "skills": list(dict.fromkeys(int(v) for v in args.getlist("skill") if v.isdecimal())),
            "and": args.get("and") == "1", "beech": args.get("beech") == "1"}


def where(f: dict) -> tuple[pgsql.Composed, list]:
    """필터 → (' AND …' 조건, 인자). 정제 표 별칭은 r. 레벨은 이상~이하, 요구 레벨이 없는 배는 0으로 본다.
    선박 스킬은 고른 것 중 하나라도, f["and"]면 고른 스킬마다 조건을 하나씩(모두 가진 배)."""
    parts, params = [], []
    for key, col in CHOICES.items():
        if f[key]:
            parts.append(pgsql.SQL(" AND {} = ANY(%s)").format(pgsql.Identifier("r", col)))
            params.append(f[key])
    for name, (low, high) in f["levels"].items():
        need = pgsql.SQL("COALESCE((r.{} ->> {})::int, 0)").format(pgsql.Identifier("필요 레벨"), pgsql.Literal(name))
        for bound, op in ((low, ">="), (high, "<=")):
            if bound is not None:
                parts.append(pgsql.SQL(" AND {} {} %s").format(need, pgsql.SQL(op)))
                params.append(bound)
    for ids in ([[v] for v in f["skills"]] if f["and"] else [f["skills"]] if f["skills"] else []):
        parts.append(pgsql.SQL(" AND EXISTS (SELECT 1 FROM jsonb_array_elements(r.{}) e "
                               "WHERE (e->'스킬'->>'item_id')::int = ANY(%s))").format(pgsql.Identifier("선박 스킬")))
        params.append(ids)
    return pgsql.Composed(parts), params


def beech_expr(stat: str) -> pgsql.Composed:
    """너도밤나무(100%) 기준 성능 — 값 × 100 ÷ 재질 %, 반올림. 재질 %가 없으면 원래 값(선박 빌드 화면과 같은 식). 재질 표 별칭은 m."""
    return pgsql.SQL("COALESCE(ROUND({v} * 100.0 / NULLIF({p}, 0))::int, {v})").format(
        v=pgsql.Identifier("r", stat), p=pgsql.Identifier("m", f"{stat}(%)".replace("%", "%%")))


def query_pairs(f: dict) -> list[tuple[str, str]]:
    """정렬·페이지 이동 링크와 이름 검색 폼에 그대로 실어 보낼 (인자, 값) 목록."""
    pairs = [(key, v) for key in CHOICES for v in f[key]]
    for key, name in LEVELS.items():
        for end, bound in zip(("min", "max"), f["levels"].get(name, (None, None))):
            if bound is not None:
                pairs.append((f"{key}_{end}", str(bound)))
    pairs += [("skill", str(v)) for v in f["skills"]]
    if f["and"]:
        pairs.append(("and", "1"))
    if f["beech"]:
        pairs.append(("beech", "1"))
    return pairs
