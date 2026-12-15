# 선박 빌드 강화 칸(돛·포문·일반)별 재료 표시 순서를 계산하는 모듈
import json

# 강화 칸 → 그 칸에 넣을 수 있는 재료 종류(기본 순서도 이 순서)
SLOTS = {"돛": ["돛"], "포문": ["포문"], "일반": ["일반", "재질"]}

# 일반 칸의 세부 카테고리 순서. 여러 성능을 가진 재료는 이 순서에서 먼저 오는 성능의 카테고리로 간다.
# 내구도 = 아래 성능이 하나도 없는 재료, 재질 = 선박 기본 재질이 있는 재료(성능과 상관없이 항상 맨 아래)
GENERAL_STATS = [("선회", ["선회"]), ("내파", ["내파"]), ("장갑", ["장갑"]), ("선실", ["선실"]), ("창고", ["창고"]),
                 ("포실", ["포실"]), ("돛", ["세로돛", "가로돛"]), ("조력", ["조력"])]
GENERAL_CATEGORIES = ["내구도"] + [name for name, _ in GENERAL_STATS] + ["재질"]


def general_category(m: dict) -> str:
    """일반 칸 재료의 세부 카테고리. 올려 주는(기대값 +) 성능을 깎는 성능보다 먼저 본다
    (금고: 선실 -2·창고 +6 → 창고). 올려 주는 성능이 내구도뿐이면 내구도, 하나도 없으면 성능이 있는 순서대로."""
    if m.get("선박 기본 재질") is not None:
        return "재질"
    stats = m.get("성능 범위") or {}
    up = lambda k: k in stats and ((stats[k] or {}).get("기대") or 0) > 0  # noqa: E731
    for name, keys in GENERAL_STATS:
        if any(up(k) for k in keys):
            return name
    if up("내구도"):
        return "내구도"
    for name, keys in GENERAL_STATS:
        if any(k in stats for k in keys):
            return name
    return "내구도"


def parse_saved(value: str | None) -> dict[str, list[int]]:
    """app_settings에 저장된 JSON → {칸: [item_id]}. 형식이 틀린 부분은 버린다."""
    try:
        data = json.loads(value) if value else {}
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    out = {}
    for slot in SLOTS:
        ids = data.get(slot)
        if isinstance(ids, list):
            out[slot] = [i for i in ids if isinstance(i, int) and not isinstance(i, bool)]
    return out


def slot_orders(materials: list[dict], saved: dict[str, list[int]]) -> dict[str, list[int]]:
    """칸별 재료 item_id 순서. materials는 이름순으로 받는다.
    일반 칸은 세부 카테고리 순서가 먼저다. 그 안에서 저장된 순서를 앞에 두고,
    거기 없는 재료(새로 생긴 것)는 기본 순서(재료 종류 → 이름)로 뒤에 붙인다."""
    out = {}
    for slot, kinds in SLOTS.items():
        usable = sorted((m for m in materials if m["재료 종류"] in kinds), key=lambda m: kinds.index(m["재료 종류"]))
        rank = {}
        for i in saved.get(slot, []):
            rank.setdefault(i, len(rank))
        category = (lambda m: GENERAL_CATEGORIES.index(general_category(m))) if slot == "일반" else (lambda m: 0)
        out[slot] = [m["item_id"] for m in sorted(
            usable, key=lambda m: (category(m), m["item_id"] not in rank, rank.get(m["item_id"], 0)))]
    return out


FAVORITES_MAX = 100  # 쿠키 크기를 넘지 않게


def clean_favorites(ids) -> list[int]:
    """즐겨찾기 재료 item_id 목록 정리 — 정수만, 중복 제거, 앞에서부터 FAVORITES_MAX개."""
    if not isinstance(ids, list):
        return []
    out = []
    for i in ids:
        if isinstance(i, int) and not isinstance(i, bool) and i not in out:
            out.append(i)
    return out[:FAVORITES_MAX]


def parse_favorites(value: str | None) -> list[int]:
    """user_settings·쿠키에 저장된 JSON 목록 → item_id 목록. 형식이 틀리면 빈 목록."""
    try:
        return clean_favorites(json.loads(value) if value else [])
    except ValueError:
        return []
