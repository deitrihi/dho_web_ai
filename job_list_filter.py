# 직업 목록 필터(계열, 필요 레벨, 우대 스킬)를 SQL 조건과 주소 인자로 바꾸는 모듈
import json

from psycopg import sql as pgsql

LEVELS = {"adv": "모험", "trade": "교역", "battle": "전투", "total": "합계"}


def parse(args) -> dict:
    """요청 인자(MultiDict) → {line: [계열], levels: {모험: (이상, 이하)}, skills: [스킬 item_id]}.
    레벨은 <키>_min·<키>_max, 숫자가 아니면 없는 값(None), 둘 다 없으면 그 레벨은 거르지 않는다."""
    levels = {}
    for key, name in LEVELS.items():
        low, high = (int(v) if (v := (args.get(f"{key}_{end}") or "").strip()).isdigit() else None for end in ("min", "max"))
        if low is not None or high is not None:
            levels[name] = (low, high)
    return {"line": [v for v in args.getlist("line") if v], "levels": levels,
            "skills": [int(v) for v in args.getlist("skill") if v.isdigit()]}


def where(f: dict) -> tuple[pgsql.Composed, list]:
    """필터 → (' AND …' 조건, 인자). 정제 표 별칭은 r. 레벨은 이상~이하, 요구 없는 레벨은 0으로 본다.
    우대 스킬은 고른 스킬을 모두 우대하는 직업만."""
    parts, params = [], []
    if f["line"]:
        parts.append(pgsql.SQL(' AND r."계열" = ANY(%s)'))
        params.append(f["line"])
    for name, (low, high) in f["levels"].items():
        need = pgsql.SQL("COALESCE((r.{} ->> {})::int, 0)").format(pgsql.Identifier("필요 레벨"), pgsql.Literal(name))
        for bound, op in ((low, ">="), (high, "<=")):
            if bound is not None:
                parts.append(pgsql.SQL(" AND {} {} %s").format(need, pgsql.SQL(op)))
                params.append(bound)
    if f["skills"]:
        parts.append(pgsql.SQL(' AND r."우대 스킬" @> %s::jsonb'))
        params.append(json.dumps([{"대상": {"item_id": s}} for s in f["skills"]]))
    return pgsql.Composed(parts), params


def query_pairs(f: dict) -> list[tuple[str, str]]:
    """정렬·페이지 이동 링크에 그대로 실어 보낼 (인자, 값) 목록."""
    pairs = [("line", v) for v in f["line"]]
    for key, name in LEVELS.items():
        for end, bound in zip(("min", "max"), f["levels"].get(name, (None, None))):
            if bound is not None:
                pairs.append((f"{key}_{end}", str(bound)))
    pairs += [("skill", str(s)) for s in f["skills"]]
    return pairs
