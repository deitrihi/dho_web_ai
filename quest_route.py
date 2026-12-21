# 퀘스트 공략 원문(번호 단계 + 장소 이름)을 정류지 순서 목록으로 바꾸는 파서
"""
공략은 대부분 '1. 히혼 , 무뚝뚝한 소년과 대화' 꼴이다. ' , ' 앞이 장소이고, 그 글자를 정제 장소 테이블
(city/field/sea/dungeon/privateFarm) 이름과 공백을 무시하고 맞춰 장소를 정한다(plan-quest-route-refined.md).
연속으로 같은 장소에서 하는 단계는 정류지 하나로 묶는다.

정류지: {"place": {category, item_id, name} | None, "label": 원문 장소 글자, "xy": {x, y} | None,
         "steps": [{"no": 원래 번호, "sub": '1-2.'의 뒤 번호(있을 때만), "text": 행동, "notes": [다음 줄 보충 설명]}]}
- xy는 바다 지점(해역·도시 단계나 장소를 못 정한 단계 — 도시는 '도시에서 본 어느 지점')의 공략 좌표 '× x, y'(웹앱 수정본은 'x:5680, y:4285'도)와
  글 속 좌표('(12950, 6055 근처)', '좌표 3123,3878 부근' 등 — _coord)만 남긴다.
  단계 줄에 없으면 그 아래 보충 줄의 첫 좌표를 쓴다(도시는 단계가 하나인 정류지만).
- 번호 없는 줄은 바로 위 단계의 notes — 수정 화면에서 붙여넣은 이미지 Markdown 줄도 여기 들어가 화면에서 이미지로 보인다.
- '의뢰도시'는 의뢰 장소가 하나면 그 도시, 여럿이면 place 없이 label에 후보를 적는다.
- 장소 없이 '출항 후 …'라고 쓴 단계는 별도 정류지('<도시> 출항 후', depart: True) — 좌표가 있으면 그 바다 지점,
  없으면 바로 앞 도시를 place로 한다.
"""
import re

from psycopg.rows import tuple_row

PLACE_TABLES = ("city", "field", "sea", "dungeon", "privateFarm")
REQUEST_WORDS = {"의뢰도시", "의뢰 도시", "각 의뢰도시", "각 의뢰 도시"}

_STEP = re.compile(r"^\s*(\d+)(?:\s*-\s*(\d+))?\s*[.)]\s*(.*)$")  # '1-1.'처럼 가지 번호가 붙은 단계도
_COORD = re.compile(r"×\s*(\d+),\s*(\d+)|(?<![A-Za-z])x\s*[:：]\s*(\d+)\s*,\s*y\s*[:：]\s*(\d+)", re.I)
_NOISE = [
    _COORD,
    re.compile(r"\+\s*-\s*지도 출처\s*:.*$"),
    re.compile(r"지도 출처\s*:.*$"),
]
# 글 속 좌표(글자는 그대로 둔다): '(12950, 6055 근처)', '(6410 5680 근처)', '(좌표: 13600,4000)', '지정 좌표=15788,2792',
# '좌표 (767, 3153)', '515, 2164 근처'. '(200,000 두캇)'·'92000, 6장'처럼 뒤가 맞지 않는 숫자 쌍은 받지 않는다.
_TEXT_COORD = re.compile(
    r"좌표\s*[:=]?\s*\(?\s*(\d{1,5})\s*,\s*(\d{1,5})(?!\d)"
    r"|\(\s*(\d{1,5})\s*(?:,\s*|\s+)(\d{1,5})\s*(?:근처|부근|주변|인근)?\s*[).,]"
    r"|(?<![\d,])(\d{1,5})\s*,\s*(\d{1,5})\s*(?:근처|부근|주변|인근)")
MAP_W, MAP_H = 16384, 8192


def _coord(text: str) -> dict | None:
    """줄 속 첫 좌표 {x, y}. '× x, y'·'x:…, y:…' 표기가 먼저, 없으면 글 속 좌표.
    글 속 좌표는 '1,500'처럼 천 단위 쉼표로 보이는 쌍(쉼표 뒤 공백 없이 세 자리)과 지도 밖 값을 버린다."""
    m = _COORD.search(text)
    if m:
        return {"x": int(m.group(1) or m.group(3)), "y": int(m.group(2) or m.group(4))}
    for m in _TEXT_COORD.finditer(text):
        i = next(k for k in (1, 3, 5) if m.group(k))
        if text[m.end(i):m.start(i + 1)] == "," and len(m.group(i + 1)) == 3:
            continue
        x, y = int(m.group(i)), int(m.group(i + 1))
        if x < MAP_W and 0 < y < MAP_H:
            return {"x": x, "y": y}
    return None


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
                cxy = _coord(line)
                stop = stops[-1]
                # 단계 줄에 좌표가 없고 다음 줄에 좌표가 있으면 그 좌표를 바다 지점 정류지 좌표로 쓴다.
                # 도시는 단계가 하나인 정류지만('스톡홀름을 나와서 … 조우' + '- 스톡홀름의 북쪽 880,1944부근') — 도시 안 단계는 옮기지 않는다
                kind = stop["place"] and stop["place"]["category"]
                if cxy and stop["xy"] is None and (kind in (None, "sea") or (kind == "city" and len(stop["steps"]) == 1)):
                    stop["xy"] = cxy
                if _clean(line):
                    last_step["notes"].append(_clean(line))
            continue
        body = m.group(3)
        cxy = _coord(body)
        place, label, action = _place_of(_clean(body), by_name)
        if label in REQUEST_WORDS:
            cities = request or []
            if len(cities) == 1:
                place = cities[0]
            label = "의뢰 도시" + (f" ({' / '.join(c['name'] for c in cities)})" if len(cities) > 1 else "")
        # 좌표는 바다 지점에만 — 장소 미상·해역, 그리고 도시('고어에서 정서쪽 … (좌표 3193, 4111)' = 도시에서 본 바다 지점)
        xy = cxy if place is None or place["category"] in ("sea", "city") else None
        step = {"no": int(m.group(1)), "text": action, "notes": []}
        if m.group(2):
            step["sub"] = int(m.group(2))  # '1-1.'의 뒤 번호 — 화면에 '1-1.'로 보인다
        prev = stops[-1] if stops else None
        # '출항 후 …', '항구 출항하자마자 …'처럼 장소 없이 출항을 말하면 바로 앞 도시에서 나온 직후 지점.
        # 좌표가 있으면 그 바다 지점(place 없음), 없으면 그 도시 위치.
        depart = (place is None and not label and "출항" in action
                  and prev is not None and prev["place"] is not None and prev["place"]["category"] == "city")
        if depart:
            label = f"{prev['place']['name']} 출항 후"
            place = None if xy else prev["place"]
        same = (prev is not None and place is not None and prev["place"] is not None
                and (prev["place"]["category"], prev["place"]["item_id"]) == (place["category"], place["item_id"])
                and prev.get("depart", False) == depart
                # 도시는 좌표 유무·값이 같을 때만(도시 안 단계와 도시 앞바다 지점은 다른 정류지)
                and (prev["xy"] == xy if place["category"] == "city" else (xy is None or prev["xy"] in (None, xy))))
        if same:
            prev["steps"].append(step)
            prev["xy"] = prev["xy"] or xy
        else:
            stops.append({"place": place, "label": label or (place or {}).get("name") or "", "xy": xy, "steps": [step],
                          **({"depart": True} if depart else {})})
        last_step = step
    return stops or None
