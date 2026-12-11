# 선박 빌더 화면의 선박 선택 목록 — 정제 선박 행을 선박 크기별로 묶고 정렬한다(plan-ship-builder.md)

# 선박 크기 표시 순서 — draft_ship_schema.SIZE_HELM과 같은 값(웹앱은 정제 스크립트를 import하지 않는다)
SIZE_ORDER = ("소형1", "소형2", "중형", "대형1", "대형2")
OTHER_SIZE = "기타"


def group_ships(rows) -> list[dict]:
    """refined.ship 행(item_id, name, 선박 크기, 용도) → [{size, ships: [{item_id, name, 용도}]}].
    크기는 SIZE_ORDER 순서, 모르는 크기·없는 크기는 '기타'로 맨 뒤. 같은 크기 안에서는 이름 순."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        size = r["선박 크기"] if r["선박 크기"] in SIZE_ORDER else OTHER_SIZE
        groups.setdefault(size, []).append({"item_id": r["item_id"], "name": r["name"], "용도": r["용도"]})
    order = list(SIZE_ORDER) + [OTHER_SIZE]
    return [{"size": s, "ships": sorted(groups[s], key=lambda x: (x["name"] or "", x["item_id"]))}
            for s in order if s in groups]
