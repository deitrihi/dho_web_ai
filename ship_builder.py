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


# 기본 스펙 — 원본 상세 화면의 '기본 성능'·'적재' 표와 같은 칸·순서(draft_ship_schema.SHIP_STATS/SHIP_LOAD와 같은 값)
SHIP_STATS = ("내구도", "세로돛", "가로돛", "조력", "선회", "내파", "장갑")
SHIP_LOAD = ("선실", "필요 선원", "포실", "창고")
LEVEL_ORDER = ("모험", "교역", "전투")


def _num(v) -> str:
    return "–" if v is None else f"{v:,}"


def ship_spec(rec: dict, material_name: str | None = None) -> dict:
    """정제 선박 행(refined.ship) → 기본 스펙 표시 값. attr_rows는 한 줄에 놓을 속성 묶음(사용자 지정 배치):
    [분류, 조타 숙련도, 필요 레벨], [기본 재질, 강화 횟수]. 그 아래 기본 성능 표, 적재 표.
    기본 재질은 {item_id, name}(링크는 화면에서), 값이 없는 칸은 None."""
    kind = ", ".join(x for x in (rec.get("선박 크기"), rec.get("추진 방식")) if x)
    cls = (rec.get("용도") or "") + (f" ({kind})" if kind else "")
    levels = rec.get("필요 레벨") or {}
    rank = {k: n for n, k in enumerate(LEVEL_ORDER)}
    level_text = ", ".join(f"{k} {levels[k]}" for k in sorted(levels, key=lambda k: rank.get(k, len(rank))))
    helm, up, mat = rec.get("최대 조타 숙련도"), rec.get("강화 횟수"), rec.get("기본 재질")
    return {
        "attr_rows": [
            [("분류", cls.strip() or None),
             ("조타 숙련도", None if helm is None else _num(helm)),  # 정제 칸 '최대 조타 숙련도' — 빌더에서는 짧게
             ("필요 레벨", level_text or None)],
            [("기본 재질", None if mat is None else {"item_id": mat, "name": material_name or str(mat)}),
             ("강화 횟수", None if up is None else
              f"{up} (기본 강화 : {_num(rec.get('기본 강화'))}, 재강화 : {_num(rec.get('재강화'))})")],
        ],
        "tables": [("기본 성능", list(SHIP_STATS), [_num(rec.get(s)) for s in SHIP_STATS]),
                   ("적재", list(SHIP_LOAD), [_num(rec.get(s)) for s in SHIP_LOAD])],
    }
