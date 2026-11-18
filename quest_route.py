# 퀘스트 공략 원문(번호 단계 + 장소 이름)을 정류지 순서 목록으로 바꾸는 파서
"""
공략은 대부분 '1. 히혼 , 무뚝뚝한 소년과 대화' 꼴이다. ' , ' 앞이 장소이고, 그 글자를 정제 장소 테이블
(city/field/sea/dungeon/privateFarm) 이름과 공백을 무시하고 맞춰 장소를 정한다(plan-quest-route-refined.md).
연속으로 같은 장소에서 하는 단계는 정류지 하나로 묶는다.

정류지: {"place": {category, item_id, name} | None, "label": 원문 장소 글자, "xy": {x, y} | None,
         "steps": [{"no": 원래 번호, "text": 행동, "notes": [다음 줄 보충 설명]}]}
- xy는 바다 지점(해역 단계나 장소를 못 정한 단계)의 공략 좌표 '× x, y'(웹앱 수정본은 'x:5680, y:4285'도)만 남긴다.
  단계 줄에 없으면 그 아래 보충 줄의 첫 좌표를 쓴다.
- 번호 없는 줄은 바로 위 단계의 notes — 수정 화면에서 붙여넣은 이미지 Markdown 줄도 여기 들어가 화면에서 이미지로 보인다.
- '의뢰도시'는 의뢰 장소가 하나면 그 도시, 여럿이면 place 없이 label에 후보를 적는다.
- 장소 없이 '출항 후 …'라고 쓴 단계는 바로 앞 도시를 place로 한 별도 정류지('<도시> 출항 후', depart: True)가 된다.
"""
import re

from psycopg.rows import tuple_row

PLACE_TABLES = ("city", "field", "sea", "dungeon", "privateFarm")
REQUEST_WORDS = {"의뢰도시", "의뢰 도시", "각 의뢰도시", "각 의뢰 도시"}

_STEP = re.compile(r"^\s*(\d+)\s*[.)]\s*(.*)$")
_COORD = re.compile(r"×\s*(\d+),\s*(\d+)|(?<![A-Za-z])x\s*[:：]\s*(\d+)\s*,\s*y\s*[:：]\s*(\d+)", re.I)
_NOISE = [
    _COORD,
    re.compile(r"\+\s*-\s*지도 출처\s*:.*$"),
    re.compile(r"지도 출처\s*:.*$"),
]


def _clean(text: str) -> str:
    for p in _NOISE:
        text = p.sub("", text)
    return text.strip()


def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text)


def place_index(db) -> list[dict]:
    """정제 장소 테이블 전체 → [{category, item_id, name}] (parse_route의 places)."""
    cur = db.cursor(row_factory=tuple_row)
    return [{"category": t, "item_id": iid, "name": name}
            for t in PLACE_TABLES
            for iid, name in cur.execute(f'SELECT item_id, name FROM refined."{t}" WHERE name IS NOT NULL')]


def _by_name(places: list[dict]) -> dict[str, dict | None]:
    """공백 뺀 이름 → 장소. 같은 이름이 둘 이상이면 None(판별하지 않음)."""
    out: dict[str, dict | None] = {}
    for p in places:
        key = _norm(p["name"])
        out[key] = None if key in out else p
    return out


def _place_of(body: str, by_name: dict[str, dict | None]) -> tuple[dict | None, str, str]:
    """단계 본문 → (장소, 장소 글자, 행동). ' , '나 ' . ' 앞 글자가 장소 이름이면 그 장소('플리머스. 항구관리와 대화'),
    아니면 본문 맨 앞에 붙은 장소 이름 중 가장 긴 것('브루나이에 입항하여 …'). 못 정하면 (None, '', 본문)."""
    for i in sorted(i for i in (body.find(","), body.find(".")) if i > 0):
        head, rest = body[:i].strip(), body[i + 1:].strip()
        place = by_name.get(_norm(head))
        if place or head in REQUEST_WORDS:
            return place, head, rest
    flat = _norm(body)
    key = next((flat[:k] for k in range(len(flat), 0, -1) if by_name.get(flat[:k])), None)
    if key:
        n, i = 0, 0  # 원문에서 이름이 끝나는 곳(공백 포함)
        while n < len(key):
            n += not body[i].isspace()
            i += 1
        return by_name[key], body[:i], body
    return None, "", body


def parse_route(text: str | None, places: list[dict], request: list[dict] | None = None) -> list[dict] | None:
    """공략 원문 → 정류지 목록. 번호 단계가 하나도 없으면(자유 서술) None.
    places = 정제 장소 [{category, item_id, name}](place_index), request = 의뢰 장소 참조 [{category, item_id, name}]."""
    if not text:
        return None
    by_name = _by_name(places)
    stops: list[dict] = []
    last_step = None
    for line in text.splitlines():
        m = _STEP.match(line)
        if not m:
            if last_step is not None:
                cm = _COORD.search(line)
                stop = stops[-1]
                # 단계 줄에 좌표가 없고 다음 줄에 '× x, y'가 있으면 그 좌표를 바다 지점 정류지 좌표로 쓴다
                if cm and stop["xy"] is None and (stop["place"] is None or stop["place"]["category"] == "sea"):
                    stop["xy"] = {"x": int(cm.group(1) or cm.group(3)), "y": int(cm.group(2) or cm.group(4))}
                if _clean(line):
                    last_step["notes"].append(_clean(line))
            continue
        body = m.group(2)
        cm = _COORD.search(body)
        place, label, action = _place_of(_clean(body), by_name)
        if label in REQUEST_WORDS:
            cities = request or []
            if len(cities) == 1:
                place = cities[0]
            label = "의뢰 도시" + (f" ({' / '.join(c['name'] for c in cities)})" if len(cities) > 1 else "")
        at_sea = place is None or place["category"] == "sea"
        xy = {"x": int(cm.group(1) or cm.group(3)), "y": int(cm.group(2) or cm.group(4))} if cm and at_sea else None
        step = {"no": int(m.group(1)), "text": action, "notes": []}
        prev = stops[-1] if stops else None
        # '출항 후 …', '항구 출항하자마자 …'처럼 장소 없이 출항을 말하면 바로 앞 도시에서 나온 직후 지점(좌표가 있으면 좌표가 우선)
        depart = (place is None and not label and xy is None and "출항" in action
                  and prev is not None and prev["place"] is not None and prev["place"]["category"] == "city")
        if depart:
            place, label = prev["place"], f"{prev['place']['name']} 출항 후"
        same = (prev is not None and place is not None and prev["place"] is not None
                and (prev["place"]["category"], prev["place"]["item_id"]) == (place["category"], place["item_id"])
                and prev.get("depart", False) == depart
                and (xy is None or prev["xy"] in (None, xy)))
        if same:
            prev["steps"].append(step)
            prev["xy"] = prev["xy"] or xy
        else:
            stops.append({"place": place, "label": label or (place or {}).get("name") or "", "xy": xy, "steps": [step],
                          **({"depart": True} if depart else {})})
        last_step = step
    return stops or None
