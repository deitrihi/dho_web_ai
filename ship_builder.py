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


# 그레이드(plan-ship-builder.md 4단계) — 최종 그레이드 1~8(gradePerformance 범위), 보너스는 1·3·6 그레이드에서만 고른다(사용자 설명)
MAX_GRADE = 8
BONUS_GRADES = (1, 3, 6)

# 강화 슬롯 — 한 번 강화에 4칸: 돛, 포문, 일반·재질 2칸(선박 스킬 표의 돛·포문·선박 재료 1·2와 같은 순서)
SLOT_KINDS = (("돛", ("돛",)), ("포문", ("포문",)), ("일반·재질", ("일반", "재질")), ("일반·재질", ("일반", "재질")))
MATERIAL_STATS = ("내구도", "세로돛", "가로돛", "조력", "선회", "내파", "장갑", "선실", "포실", "창고")


def bonus_grades(grade: int | None) -> list[int]:
    """최종 그레이드까지 보너스를 고르는 그레이드 — 3G → [1, 3], 6G 이상 → [1, 3, 6]."""
    return [g for g in BONUS_GRADES if grade and g <= grade]


def _range_text(ranges) -> str:
    """성능 범위 {성능: {최소, 최대}} → '세로돛 0~10, 선회 -2~0' (게임 성능 순서)."""
    ranges = ranges or {}
    order = [s for s in MATERIAL_STATS if s in ranges] + [s for s in ranges if s not in MATERIAL_STATS]
    return ", ".join(f"{s} {ranges[s]['최소']}~{ranges[s]['최대']}" for s in order)


def material_expect(ranges) -> dict:
    """성능 범위 {성능: {최소, 최대, 기대}} → 한 번 넣었을 때의 기대값 {성능: 기대}.
    기대는 정제 값(최소~최대의 중간값, 사용자 확인)을 쓰고, 없으면 (최소+최대)/2로 채운다."""
    out = {}
    for stat, r in (ranges or {}).items():
        v = r.get("기대")
        if v is None and r.get("최소") is not None and r.get("최대") is not None:
            v = (r["최소"] + r["최대"]) / 2
        if v is not None:
            out[stat] = int(v) if v == int(v) else v
    return out


def result_stats(rec: dict) -> list[dict]:
    """강화 결과 표의 칸 — 재료가 올리는 성능(MATERIAL_STATS)마다 {성능, 기본, 상한}.
    상한은 정제 칸 '강화 상한'({성능: 상한}, 강화로 오르는 양의 한도). 값이 없으면 None.
    기대값 합(재료마다 기대값을 더한 값)은 슬롯을 바꿀 때마다 화면(static/ship_builder.js)에서 더한다."""
    caps = rec.get("강화 상한") or {}
    return [{"성능": s, "기본": rec.get(s), "상한": caps.get(s)} for s in MATERIAL_STATS]


def fits_ship(mat: dict, ship: dict) -> bool:
    """선박 재료의 장착 조건(선박 크기 소형/중형/대형, 추진 방식)이 배와 맞는지. 조건이 비었으면 모든 배."""
    size, drive = mat.get("장착 선박 크기"), mat.get("장착 추진 방식")
    ship_size = (ship.get("선박 크기") or "").rstrip("12")  # 소형1·소형2 → 소형, 대형1·대형2 → 대형
    return (not size or size == ship_size) and (not drive or drive == ship.get("추진 방식"))


def slot_materials(rows, ship: dict) -> dict[str, list[dict]]:
    """refined.shipMaterial 행 → 재료 종류별(돛·포문·일반·재질) 이 배에 맞는 재료 [{item_id, name, 종류, 성능}], 이름 순.
    선체 재료는 강화 슬롯에 들어가지 않아 뺀다."""
    kinds = {k for _, ks in SLOT_KINDS for k in ks}
    out: dict[str, list[dict]] = {k: [] for k in ("돛", "포문", "일반", "재질")}
    for r in rows:
        if r["재료 종류"] in kinds and fits_ship(r, ship):
            out[r["재료 종류"]].append({"item_id": r["item_id"], "name": r["name"], "종류": r["재료 종류"],
                                     "성능": _range_text(r.get("성능 범위")),
                                     "기대": material_expect(r.get("성능 범위"))})
    for v in out.values():
        v.sort(key=lambda x: (x["name"] or "", x["item_id"]))
    return out


def enhance_rows(rec: dict) -> list[str]:
    """처음 열리는 강화 줄 이름 — 기본 강화 횟수만큼(재강화는 빌더에서 다루지 않는다, 사용자 요청).
    줄마다 슬롯 4칸(SLOT_KINDS). 그 뒤 줄은 화면의 '강화 추가' 버튼으로 더한다."""
    return [f"강화 {n}" for n in range(1, (rec.get("기본 강화") or 0) + 1)]


BONUS_CLASSES = ("기본 성능", "옵션 스킬", "보조 성능", "선박 부품")  # gradeBonus '분류' 표시 순서(정제 규칙의 순서)


def group_bonuses(rows) -> list[dict]:
    """refined.gradeBonus 행(item_id, name, 분류) → [{분류, bonuses: [{item_id, name}]}], 분류는 BONUS_CLASSES 순서(모르면 뒤), 안은 이름 순."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(r["분류"] or "기타", []).append({"item_id": r["item_id"], "name": r["name"]})
    rank = {c: n for n, c in enumerate(BONUS_CLASSES)}
    return [{"분류": c, "bonuses": sorted(v, key=lambda x: (x["name"] or "", x["item_id"]))}
            for c, v in sorted(groups.items(), key=lambda kv: (rank.get(kv[0], len(rank)), kv[0]))]
