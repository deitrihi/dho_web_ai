# 사용자가 붙여넣은 ssjoy 상세 화면 HTML(div.dhoinfoRead)을 우리 원본 형식(속성·표)으로 읽는 모듈
"""
웹앱의 등록·수정 화면이 쓴다(plan-paste-html.md). 사이트에 접속하지 않고 받은 글자만 읽는다.
결과는 raw_attrs·raw_tables와 같은 모양이라 정제 규칙(draft_*_schema.py)을 그대로 적용할 수 있다. 정제 규칙은
예전 원본 사이트의 글자 모양('2,000,000 두캇', '[ 모험 ] 일반', 툴팁 자리 '?')을 기대하므로 여기서 그 모양으로 맞춘다.
"""
import re
from collections import defaultdict

from bs4 import BeautifulSoup, CData, NavigableString, Tag

import draft_adventure_schema
import draft_item_schema
import draft_npc_schema
import draft_person_schema
import draft_ship_schema
import draft_world_schema
from schema_draft import Item, ParseError

SCHEMA = {slug: spec for module in (draft_world_schema, draft_npc_schema, draft_item_schema, draft_ship_schema,
                                    draft_person_schema, draft_adventure_schema) for slug, spec in module.SCHEMA.items()}

LINK_RE = re.compile(r"(?:https?://(?:www\.)?ssjoy\.org)?/dho/(?:([a-zA-Z]+)/)?(\d+)(?:[/?#]|$)")
EDIT_LINK_RE = re.compile(r"[?&]mid=([a-zA-Z]+)&document_srl=(\d+)")
SKIP_TAGS = {"script", "style", "img", "button"}
BLOCK_TAGS = {"div", "p", "li", "ul", "ol", "tr", "dt", "dd"}
BLOCK = "\x00"  # 블록 경계 — 빈 줄 없이 줄바꿈 하나로 줄인다(<br>은 쓴 만큼 줄바꿈)


class PasteError(Exception):
    """붙여넣은 글자에서 항목을 못 읽음 — 화면에 그대로 보여준다."""


def _raw_text(node) -> str:
    if isinstance(node, NavigableString):
        return re.sub(r"\s+", " ", node) if type(node) in (NavigableString, CData) else ""  # 주석은 버린다
    classes = node.get("class") or []
    if node.name in SKIP_TAGS or (node.name == "table" and "map" in classes):
        return ""
    if node.name == "br":
        return "\n"
    if "questionSign" in classes:
        return " ?"
    if "raquo" in classes or "destination" in classes:
        return " "
    if "mark" in classes and node.find_parent("a"):
        return ""  # 링크 이름에 붙은 '*' 표시
    if node.name == "table":  # 칸 안의 표는 쉼표로 이어 한 줄로
        return ", ".join(_text(td) for td in node.find_all("td") if _text(td))
    text = "".join(_raw_text(c) for c in node.children)
    if "unit" in classes or "star" in classes:
        return f" {text} "
    return f"{BLOCK}{text}{BLOCK}" if node.name in BLOCK_TAGS else text


def _text(node) -> str:
    t = re.sub(r" {2,}", " ", _raw_text(node))
    t = re.sub(rf"[ \n]*{BLOCK}[ \n{BLOCK}]*", "\n", t)
    t = re.sub(r" *\n *", "\n", t)
    return re.sub(r"\? ?([:,])", r"?\1", t).strip()


def _cell(node: Tag, names: dict) -> dict:
    links = []
    for a in node.find_all("a", href=True):
        m = LINK_RE.match(a["href"])
        if not m:
            continue
        category, item_id = m.group(1), int(m.group(2))
        if not category:  # 번호만 있는 링크 — 그 번호를 쓰는 항목이 하나일 때만 안다
            found = [c for c, i in names if i == item_id]
            if len(found) != 1:
                continue
            category = found[0]
        if _text(a).endswith("…") and names.get((category, item_id)):
            a.string = names[(category, item_id)]  # 긴 이름은 화면에 줄여 나온다
        links.append({"category": category, "item_id": item_id, "text": _text(a)})
    text = _text(node)
    if not text and (stars := len(node.select("span.starOn"))):
        text = str(stars)  # 난이도는 별 그림 개수로만 나온다
    return {"text": text, "links": links, "images": []}


def _grid(trs: list[Tag], tags: list[str]) -> list[list[Tag]]:
    """rowspan·colspan으로 합친 칸을 모든 행에 풀어 쓴 표."""
    grid: list[list[Tag]] = []
    carry: dict[int, tuple[Tag, int]] = {}  # 열 → (위에서 내려온 칸, 남은 행 수)
    for tr in trs:
        row: list[Tag] = []
        cells = tr.find_all(tags, recursive=False)

        def take_carry():
            while len(row) in carry:
                cell, left = carry.pop(len(row))
                if left > 1:
                    below[len(row)] = (cell, left - 1)
                row.append(cell)

        below: dict[int, tuple[Tag, int]] = {}
        for td in cells:
            take_carry()
            for _ in range(_span(td, "colspan")):
                if _span(td, "rowspan") > 1:
                    below[len(row)] = (td, _span(td, "rowspan") - 1)
                row.append(td)
        take_carry()
        carry = below
        if row:
            grid.append(row)
    return grid


def _span(td: Tag, name: str) -> int:
    value = td.get(name, "1")
    return min(max(int(value), 1), 1000) if value.isdigit() else 1


def _table(table: Tag, label: str, tab: str | None, names: dict) -> dict:
    head = table.find("thead")
    body = table.find("tbody") or table
    head_rows = _grid(head.find_all("tr", recursive=False), ["th", "td"]) if head else []
    headers = [_text(th).replace("?", "").strip() for th in head_rows[-1]] if head_rows else []
    if label == "선박 스킬" and headers:
        headers[0] = "스킬"
    rows = [[_cell(td, names) for td in row] for row in _grid(body.find_all("tr", recursive=False), ["td"])]
    for row in rows:
        row[0]["text"] = row[0]["text"].replace("소비 공헌도 ?", "소비 공헌도?")
    if tab and label != "획득 방법":  # 획득 방법은 머리글 모양으로 종류를 알 수 있고, 나머지는 탭 이름이 있어야 구분된다
        headers = ["구분", *headers]
        rows = [[{"text": tab, "links": [], "images": []}, *row] for row in rows]
    return {"label": label, "headers": headers, "rows": rows}


def _fix_attr(label: str, text: str) -> str:
    if label == "분류":
        text = re.sub(r"^\[\s*(\S+?)\s*\]\s*", r"[ \1 ] ", text)  # 퀘스트 '[모험] 일반'
        text = re.sub(r"\(\s*(\S+ \?, \S+?)\s*\)$", r"( \1 )", text)  # 선박 '교역용 (대형2 ?, 범선)'
    return text


def parse(html: str, names: dict | None = None) -> dict:
    """→ {html, kind(종류 이름), category·item_id(로그인 화면의 '수정' 링크에서, 없으면 None), title, description, attrs, tables}.
    names: 우리 DB의 (카테고리, item_id) → 이름. 카테고리 없이 번호만 있는 링크와 줄여 쓴 이름을 알아내는 데 쓴다."""
    names = names or {}
    read = BeautifulSoup(html, "html.parser").select_one("div.dhoinfoRead")
    h1 = read and read.select_one(".readHeader h1")
    if not h1:
        raise PasteError('<div class="dhoinfoRead">로 시작하는 HTML을 찾지 못했습니다. 화면 글자가 아니라 HTML을 복사해 주세요.')
    kept_html = str(read)  # 아래에서 종류 이름을 떼어 내기 전 모습
    edit = next((m for a in read.select(".readFooter a[href]") if (m := EDIT_LINK_RE.search(a["href"]))), None)
    kind = h1.select_one(".infoType")
    kind_name = _text(kind.extract()) if kind else ""
    description = read.select_one(".readHeader p.description")

    attrs, tables = [], []
    for tr in read.select(".readBody > table.meta > tbody > tr"):
        if "author" in (tr.get("class") or []):
            continue  # 정보를 등록한 회원과 수정일
        cells = tr.find_all(["th", "td"], recursive=False)
        for th, td in zip(cells[::2], cells[1::2]):
            label = _text(th)
            if not label:
                continue
            position = len(attrs) + len(tables)
            found = [t for t in td.select("table.internal") if not t.find_parent("table", class_="internal")]
            for t in found:
                dd = t.find_parent("dd")
                tab = dd and dd.find_previous_sibling("dt")
                tables.append({**_table(t, label, _text(tab) if tab else None, names), "position": position})
            if not found:
                cell = _cell(td, names)
                attrs.append({"label": label, **cell, "text": _fix_attr(label, cell["text"]), "position": position})
    return {"html": kept_html, "kind": kind_name, "category": edit and edit.group(1), "item_id": edit and int(edit.group(2)),
            "title": _text(h1), "description": _text(description) if description else "", "attrs": attrs, "tables": tables}


def merge(old: dict, new: dict) -> dict:
    """원본 {attrs, tables}에 붙여넣은 것을 같은 이름끼리 바꿔 넣는다. 붙여넣은 쪽에 없는 속성·표와 이미지는 그대로 둔다."""
    out = {}
    for kind in ("attrs", "tables"):
        key = lambda x: re.sub(r"[?\s]", "", x["label"])
        before = defaultdict(list)
        for x in old[kind]:
            before[key(x)].append(x)
        pasted = defaultdict(list)
        for x in new[kind]:
            pasted[key(x)].append(x)
        out[kind] = [x for k, xs in before.items() if k not in pasted for x in xs]
        for k, xs in pasted.items():
            for x in xs:
                was = before[k][0] if before[k] else {}
                x = {**x, "label": was.get("label", x["label"]), "position": was.get("position", x["position"])}
                if kind == "attrs":
                    x["images"] = x["images"] or was.get("images", [])
                out[kind].append(x)
        out[kind].sort(key=lambda x: x["position"])
    return out


def changed_tables(old: dict, new: dict) -> list[str]:
    """붙여넣어 내용이 달라지는 표 이름 — 획득 방법처럼 입력 칸이 없는 표도 저장 전에 알리는 데 쓴다. 띄어쓰기와 빈 칸은 보지 않는다."""
    def contents(raw: dict) -> dict[str, list]:
        out = defaultdict(list)
        for t in raw["tables"]:
            out[t["label"]] += [[x for c in row if (x := re.sub(r"[?\s]", "", c.get("text") or ""))] for row in t["rows"]]
        return out
    before, after = contents(old), contents(new)
    return [label for label in after if after[label] != before.get(label)]


def refine(category: str, item_id: int | None, name: str, raw: dict) -> tuple[dict, dict]:
    """원본 {attrs, tables}에 그 카테고리의 정제 규칙을 적용한다 → ({칸: 값}, {칸: 못 읽은 이유})."""
    item = Item(category, item_id or 0, name)
    for a in raw["attrs"]:
        item.attrs[a["label"]] = (a["text"] or "", a["links"])
    for t in raw["tables"]:
        item.tables[t["label"]].append((t["headers"], t["rows"]))
    values, errors = {}, {}
    for f in SCHEMA.get(category, ([], []))[0]:
        try:
            values[f.name] = f.fn(item)
        except ParseError as e:
            errors[f.name] = str(e)
    return values, errors
