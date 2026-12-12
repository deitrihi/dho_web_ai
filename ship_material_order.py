# 선박 빌드 강화 칸(돛·포문·일반)별 재료 표시 순서를 계산하는 모듈
import json

# 강화 칸 → 그 칸에 넣을 수 있는 재료 종류(기본 순서도 이 순서)
SLOTS = {"돛": ["돛"], "포문": ["포문"], "일반": ["일반", "재질"]}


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
    저장된 순서를 앞에 두고, 거기 없는 재료(새로 생긴 것)는 기본 순서(재료 종류 → 이름)로 뒤에 붙인다."""
    out = {}
    for slot, kinds in SLOTS.items():
        usable = sorted((m for m in materials if m["재료 종류"] in kinds), key=lambda m: kinds.index(m["재료 종류"]))
        rank = {}
        for i in saved.get(slot, []):
            rank.setdefault(i, len(rank))
        out[slot] = [m["item_id"] for m in sorted(usable, key=lambda m: (m["item_id"] not in rank, rank.get(m["item_id"], 0)))]
    return out
