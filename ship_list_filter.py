# 선박 목록 필터(용도·크기·추진 방식, 필요 레벨, 너도밤나무 기본성능)를 SQL 조건과 주소 인자로 바꾸는 모듈
from psycopg import sql as pgsql

CHOICES = {"use": "용도", "size": "선박 크기", "drive": "추진 방식"}  # 주소 인자 → 정제 칸
LEVELS = {"adv": "모험", "trade": "교역", "battle": "전투"}
BEECH_STATS = ["내구도", "세로돛", "가로돛"]  # 기본 재질 %가 있는 성능(refined."shipBaseMaterial"의 '<성능>(%)')


def parse(args) -> dict:
    """요청 인자(MultiDict) → {use/size/drive: [값], levels: {모험: (레벨, 이상?)}, beech: bool}. 숫자가 아닌 레벨은 버린다."""
    levels = {}
    for key, name in LEVELS.items():
        v = (args.get(key) or "").strip()
        if v.isdigit():
            levels[name] = (int(v), args.get(key + "_up") == "1")
    return {**{key: [v for v in args.getlist(key) if v] for key in CHOICES},
            "levels": levels, "beech": args.get("beech") == "1"}


def where(f: dict) -> tuple[pgsql.Composed, list]:
    """필터 → (' AND …' 조건, 인자). 정제 표 별칭은 r. 레벨은 ↑면 이상(요구 없는 배 제외), 아니면 이하(요구 없는 배 포함)."""
    parts, params = [], []
    for key, col in CHOICES.items():
        if f[key]:
            parts.append(pgsql.SQL(" AND {} = ANY(%s)").format(pgsql.Identifier("r", col)))
            params.append(f[key])
    for name, (level, up) in f["levels"].items():
        need = pgsql.SQL("(r.{} ->> {})::int").format(pgsql.Identifier("필요 레벨"), pgsql.Literal(name))
        parts.append(pgsql.SQL(" AND {} >= %s").format(need) if up
                     else pgsql.SQL(" AND COALESCE({}, 0) <= %s").format(need))
        params.append(level)
    return pgsql.Composed(parts), params


def beech_expr(stat: str) -> pgsql.Composed:
    """너도밤나무(100%) 기준 성능 — 값 × 100 ÷ 재질 %, 반올림. 재질 %가 없으면 원래 값(선박 빌드 화면과 같은 식). 재질 표 별칭은 m."""
    return pgsql.SQL("COALESCE(ROUND({v} * 100.0 / NULLIF({p}, 0))::int, {v})").format(
        v=pgsql.Identifier("r", stat), p=pgsql.Identifier("m", f"{stat}(%)".replace("%", "%%")))


def query_pairs(f: dict) -> list[tuple[str, str]]:
    """정렬·페이지 이동 링크와 이름 검색 폼에 그대로 실어 보낼 (인자, 값) 목록."""
    pairs = [(key, v) for key in CHOICES for v in f[key]]
    for key, name in LEVELS.items():
        if name in f["levels"]:
            level, up = f["levels"][name]
            pairs.append((key, str(level)))
            if up:
                pairs.append((key + "_up", "1"))
    if f["beech"]:
        pairs.append(("beech", "1"))
    return pairs
