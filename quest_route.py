# 퀘스트 공략 원문(번호 단계 + 장소 링크)을 정류지 순서 목록으로 바꾸는 파서
"""
공략은 대부분 '1. 히혼 , 무뚝뚝한 소년과 대화' 꼴이다. ' , ' 앞이 장소이고, 원본 공략 속성에 그 장소의 링크
(city/field/sea …)가 달려 있어 링크 글자로 장소를 정한다. 연속으로 같은 장소에서 하는 단계는 정류지 하나로 묶는다.

정류지: {"place": {category, item_id, name} | None, "label": 원문 장소 글자, "xy": {x, y} | None,
         "steps": [{"no": 원래 번호, "text": 행동, "notes": [다음 줄 보충 설명]}]}
- xy는 바다 지점(해역 단계나 장소를 못 정한 단계)의 공략 좌표 '× x, y'(웹앱 수정본은 'x:5680, y:4285'도)만 남긴다.
  단계 줄에 없으면 그 아래 보충 줄의 첫 좌표를 쓴다.
- 번호 없는 줄은 바로 위 단계의 notes — 수정 화면에서 붙여넣은 이미지 Markdown 줄도 여기 들어가 화면에서 이미지로 보인다.
- '의뢰도시'는 의뢰 장소가 하나면 그 도시, 여럿이면 place 없이 label에 후보를 적는다.
"""
import re

PLACE_CATEGORIES = {"city", "field", "sea", "dungeon", "privateFarm"}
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


def _place_of(body: str, links: list[dict]) -> tuple[dict | None, str, str]:
    """단계 본문 → (장소 링크, 장소 글자, 행동). ' , ' 앞 글자와 똑같은 링크가 있으면 그 장소,
    쉼표가 없으면 본문 맨 앞에 붙은 장소 링크('브루나이에 입항하여 …'). 못 정하면 (None, '', 본문)."""
    if "," in body:
        head, rest = (s.strip() for s in body.split(",", 1))
        link = next((l for l in links if l.get("text") == head), None)
        if link or head in REQUEST_WORDS:
            return link, head, rest
    link = next((l for l in links if l.get("text") and body.startswith(l["text"])), None)
    if link:
        return link, link["text"], body
    return None, "", body


def parse_route(text: str | None, links: list[dict], request: list[dict] | None = None) -> list[dict] | None:
    """공략 원문 → 정류지 목록. 번호 단계가 하나도 없으면(자유 서술) None.
    links = 공략 속성의 원본 링크, request = 의뢰 장소 참조 [{category, item_id, name}]."""
    if not text:
        return None
    links = [l for l in links if l.get("category") in PLACE_CATEGORIES]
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
        link, label, action = _place_of(_clean(body), links)
        place = {"category": link["category"], "item_id": link["item_id"], "name": link["text"]} if link else None
        if label in REQUEST_WORDS:
            cities = request or []
            if len(cities) == 1:
                place = cities[0]
            label = "의뢰 도시" + (f" ({' / '.join(c['name'] for c in cities)})" if len(cities) > 1 else "")
        at_sea = place is None or place["category"] == "sea"
        xy = {"x": int(cm.group(1) or cm.group(3)), "y": int(cm.group(2) or cm.group(4))} if cm and at_sea else None
        step = {"no": int(m.group(1)), "text": action, "notes": []}
        prev = stops[-1] if stops else None
        same = (prev is not None and place is not None and prev["place"] is not None
                and (prev["place"]["category"], prev["place"]["item_id"]) == (place["category"], place["item_id"])
                and (xy is None or prev["xy"] in (None, xy)))
        if same:
            prev["steps"].append(step)
            prev["xy"] = prev["xy"] or xy
        else:
            stops.append({"place": place, "label": label or (place or {}).get("name") or "", "xy": xy, "steps": [step]})
        last_step = step
    return stops or None
