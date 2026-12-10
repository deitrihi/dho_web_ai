# 여러 항목의 raw_attrs/raw_tables를 나란히 비교할 수 있는 섹션/행 구조로 합치는 순수 함수
"""
/compare 페이지용. DB 접근 없이 dho_webapp.py가 읽어 온 항목 dict 목록만 받는다
(dho_webapp.py는 import 시점에 Postgres에 붙어서 단위 테스트가 어렵기 때문에 분리).

항목 dict 형식
    {"attrs": [{"label", "text", "links", "position"}],
     "tables": [{"label", "headers", "rows": [[{"text", "links"}]], "position"}]}

결과 칸(cell) 형식 — 줄(line) 목록, 줄은 {"text", "links"} 조각 목록. 항목에 값이 없으면 None.
"""
import math
import re

_NUMBER_RE = re.compile(r"^-?[\d,]+(?:\.\d+)?$")


def parse_number(text: str | None) -> float | None:
    text = (text or "").strip()
    if not _NUMBER_RE.match(text):
        return None
    return float(text.replace(",", ""))


def _merge_order(sequences: list[list]) -> list:
    """항목마다 순서가 조금씩 다른 키 목록을 하나로 합친다. 새 키는 같은 항목에서 바로 앞에
    나온 키 뒤에 끼워 넣어서, 어느 항목에만 있는 표도 원래 자리 근처에 오게 한다."""
    merged: list = []
    for seq in sequences:
        prev = None
        for key in seq:
            if key not in merged:
                merged.insert(merged.index(prev) + 1 if prev is not None else len(merged), key)
            prev = key
    return merged


def _mark_max(row: dict) -> dict:
    """숫자 값이 2개 이상이고 서로 다르면 최대값 칸 번호를 row["max"]에, 나머지 칸의
    최대값 대비 차이를 row["below"]({칸 번호: "▼100"})에 담는다."""
    nums = {}
    for i, cell in enumerate(row["cells"]):
        if cell and len(cell) == 1 and len(cell[0]) == 1:
            n = parse_number(cell[0][0]["text"])
            if n is not None:
                nums[i] = n
    row["max"] = set()
    row["below"] = {}
    if len(nums) >= 2 and len(set(nums.values())) > 1:
        top = max(nums.values())
        row["max"] = {i for i, n in nums.items() if n == top}
        row["below"] = {i: f"▼{top - n:,.10g}" for i, n in nums.items() if n != top}
    return row


SKILL_TABLE = "선박 스킬"


def _skill_rows(per_item: list[list[dict]]) -> list[dict]:
    """선박 스킬 표(첫 칸 스킬, 나머지 칸 재료)를 스킬마다 한 행으로. 칸은 그 선박에서 필요한 재료 한 줄,
    재료가 없으면 '기본 보유'. 첫 항목의 스킬 순서대로 놓고, 뒤 항목에만 있는 스킬은 아래에 붙인다."""
    rows: dict[str, dict] = {}
    for i, tables in enumerate(per_item):
        for r in (r for t in tables for r in t["rows"]):
            skill, materials = r[0], []
            for c in r[1:]:
                if (c.get("text") or "").strip() in ("", "–"):
                    continue
                # 사용자가 고친 정제 값은 재료가 한 칸에 모여 있다 → 재료마다 조각 하나로
                materials += ([{"text": link["text"], "links": [link]} for link in c["links"]]
                              if len(c["links"]) > 1 else [c])
            row = rows.setdefault(skill["text"], {"label": skill["text"], "links": skill["links"],
                                                  "cells": [None] * len(per_item), "max": set(), "below": {}})
            row["cells"][i] = [materials or [{"text": "기본 보유", "links": []}]]
    return list(rows.values())


def build_compare_sections(items: list[dict]) -> list[dict]:
    """[{"title": 표 이름 또는 None, "rows": [{"label", "cells", "max", "below"}]}] 를 돌려준다.

    - 속성은 label 하나가 한 행.
    - 표는 비교 대상 전부에서 행이 1개 이하면 헤더마다 한 행으로 펼쳐 제목 있는 섹션이 된다
      (예: 선박 기본 성능 › 내구도). 어느 항목에서든 행이 여럿이면(획득 방법 등)
      표 전체가 한 행이 되고 칸 안에 표의 행을 한 줄씩 나열한다.
    - 선박 스킬 표는 스킬마다 한 행인 제목 있는 섹션(행에 스킬 "links"도 있음)이 된다.
    - 펼치지 않은 행들은 연속된 것끼리 제목 없는 섹션으로 묶는다.
    """
    sequences = []
    for it in items:
        entries = [(a["position"], ("attr", a["label"])) for a in it["attrs"]]
        entries += [(t["position"], ("table", t["label"])) for t in it["tables"]]
        entries.sort(key=lambda e: e[0])
        seq = []
        for _, key in entries:
            if key not in seq:
                seq.append(key)
        sequences.append(seq)

    def tables_of(it, label):
        return [t for t in it["tables"] if t["label"] == label]

    sections: list[dict] = []
    for kind, label in _merge_order(sequences):
        if kind == "attr":
            cells = []
            for it in items:
                lines = [[{"text": a["text"], "links": a["links"], "orig": a.get("orig")}]
                         for a in it["attrs"] if a["label"] == label]
                cells.append(lines or None)
            row = _mark_max({"label": label, "cells": cells})
            if sections and sections[-1]["title"] is None:
                sections[-1]["rows"].append(row)
            else:
                sections.append({"title": None, "rows": [row]})
            continue

        per_item = [tables_of(it, label) for it in items]
        if label == SKILL_TABLE:
            sections.append({"title": label, "rows": _skill_rows(per_item)})
            continue
        flat = all(len(ts) <= 1 and sum(len(t["rows"]) for t in ts) <= 1 for ts in per_item)
        if flat:
            headers = _merge_order([ts[0]["headers"] for ts in per_item if ts])
            rows = []
            for h in headers:
                cells = []
                for ts in per_item:
                    t = ts[0] if ts else None
                    if t is None or h not in t["headers"] or not t["rows"]:
                        cells.append(None)
                        continue
                    c = t["rows"][0][t["headers"].index(h)]
                    cells.append([[c]] if (c.get("text") or "").strip() else None)
                rows.append(_mark_max({"label": h, "cells": cells}))
            sections.append({"title": label, "rows": rows})
            continue

        cells = []
        for ts in per_item:
            lines = []
            for t in ts:
                for r in t["rows"]:
                    parts = [c for c in r if (c.get("text") or "").strip()]
                    if parts:
                        lines.append(parts)
            cells.append(lines or None)
        row = {"label": label, "cells": cells, "max": set(), "below": {}}
        if sections and sections[-1]["title"] is None:
            sections[-1]["rows"].append(row)
        else:
            sections.append({"title": None, "rows": [row]})
    return sections


MATERIAL_STATS = ("내구도", "세로돛", "가로돛")  # 선박 기본 재질이 %로 바꾸는 기본 성능 항목


def parse_material_choices(raw: str | None) -> dict[int, int]:
    """URL의 materials=251175:33797,... 를 {선박 item_id: 재질 item_id}로. 잘못된 조각은 버린다."""
    choices: dict[int, int] = {}
    for part in (raw or "").split(","):
        ship_id, sep, material_id = part.strip().partition(":")
        if sep and ship_id.isdigit() and material_id.isdigit():
            choices[int(ship_id)] = int(material_id)
    return choices


def ship_material_id(item: dict) -> int | None:
    """선박의 원래 기본 재질(shipBaseMaterial) item_id. 재질 attr이 없으면 None."""
    for a in item["attrs"]:
        if a["label"] == "기본 재질":
            for link in a["links"]:
                if link.get("category") == "shipBaseMaterial":
                    return link["item_id"]
    return None


def group_materials(materials: dict[int, dict]) -> list[dict]:
    """재질 선택 목록용. 효과(내구도/세로돛/가로돛 %)가 같은 재질끼리 처음 나온 순서대로 묶는다.
    materials 형식: {item_id: {"item_id", "name", "pct": {"내구도": 140, ...}}}"""
    groups: dict[tuple, dict] = {}
    for m in materials.values():
        key = tuple(m["pct"].get(s) for s in MATERIAL_STATS)
        if key not in groups:
            dur, vert, horiz = key
            sails = f"돛 {vert}%" if vert == horiz else f"세로돛 {vert}% · 가로돛 {horiz}%"
            groups[key] = {"label": f"내구 {dur}% · {sails}", "materials": []}
        groups[key]["materials"].append(m)
    return list(groups.values())


def apply_material(item: dict, materials: dict[int, dict], material_id: int) -> dict:
    """선박 item을 다른 기본 재질로 바꾼 복사본을 돌려준다. 기본 성능의 내구도/세로돛/가로돛은
    표시값 × 새 재질% ÷ 원래 재질% 를 반올림한다(원래 기준값을 정확히 모르므로 ±1 오차 가능).
    바뀐 칸에는 원래 값을 "orig"로 남긴다. 바꿀 수 없으면 item을 그대로 돌려준다."""
    orig_id = ship_material_id(item)
    if orig_id == material_id or orig_id not in materials or material_id not in materials:
        return item
    old, new = materials[orig_id], materials[material_id]

    attrs = []
    for a in item["attrs"]:
        if a["label"] == "기본 재질":
            link = {"category": "shipBaseMaterial", "item_id": material_id, "text": new["name"]}
            a = {**a, "text": new["name"], "links": [link], "orig": a["text"]}
        attrs.append(a)

    tables = []
    for t in item["tables"]:
        if t["label"] == "기본 성능" and t["rows"]:
            row = list(t["rows"][0])
            for stat in MATERIAL_STATS:
                if stat not in t["headers"]:
                    continue
                i = t["headers"].index(stat)
                value = parse_number(row[i].get("text"))
                if value is None or not old["pct"].get(stat) or not new["pct"].get(stat):
                    continue
                converted = math.floor(value * new["pct"][stat] / old["pct"][stat] + 0.5)
                row[i] = {**row[i], "text": f"{converted:,}", "orig": row[i]["text"]}
            t = {**t, "rows": [row] + t["rows"][1:]}
        tables.append(t)
    return {**item, "attrs": attrs, "tables": tables}


def parse_compare_keys(raw: str | None) -> list[tuple[str, int]]:
    """URL의 items=ship:1,cannon:2 를 (category, item_id) 목록으로. 잘못된 조각과 중복은 버린다."""
    keys: list[tuple[str, int]] = []
    for part in (raw or "").split(","):
        category, sep, item_id = part.strip().partition(":")
        if sep and category and item_id.isdigit() and (category, int(item_id)) not in keys:
            keys.append((category, int(item_id)))
    return keys
