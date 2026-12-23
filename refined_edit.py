# 정제 값 ↔ 웹앱 수정 화면 글자를 서로 바꾸는 변환기(참조는 이름, 시대는 '15세기 4·5기', 표는 탭 구분, 묶음 값은 '키: 값' 줄)
"""
웹앱 정제 수정 화면(plan-refined-source.md)이 쓴다. 칸마다 '종류(kind)'를 정하고 그 종류로 글자를 만들고(encode) 되돌린다(decode).

종류: int, bool, text, lines(글자 목록), ref(항목 참조), refs(참조 목록), eras(시대), dict(묶음 값), table(행 목록), json(그 외).
jsonb 칸의 종류는 같은 카테고리의 실제 값(samples)을 보고 정한다. 참조는 이름으로 쓰고, 같은 이름이 여러 개면 '이름#123'으로 지정한다.
"""
import json
import re
from typing import Any, Callable

from schema_draft import ParseError, eras, show_eras

LEVEL_KEYS = {"모험", "교역", "전투", "합계"}
# 표·묶음 값의 칸 순서 — 무엇(대상) → 조건 → 수치. 웹앱 표시(dho_webapp._refined_table)도 같은 순서를 쓴다.
TABLE_KEY_ORDER = ["결과", "분류", "종류", "위치", "스킬", "대상", "아이템", "장비", "효과", "레시피", "레거시 피스", "선체", "직업",
                   "장소", "NPC", "출처", "획득 방법", "상세", "내용", "조선 랭크", "기본 재질", "도시", "시대",
                   "필요 레벨", "필요 능력치", "레벨", "랭크", "친밀도", "수치", "PT", "수량", "최소", "최대", "기대",
                   "페이지", "로마 코인", "부연 설명", "필요 재료", "우대 스킬", "조합", "전문", "세트", "택일"]
GAME_KEY_ORDER = ["모험", "교역", "전투", "합계", "항해장", "감시", "회계사", "창고당번", "부함장", "선의",
                  "내구도", "세로돛", "가로돛", "조력", "선회", "내파", "장갑", "선실", "필요 선원", "포실", "창고",
                  "북", "서", "남", "동", "소형1", "소형2", "중형", "대형1", "대형2"]
TRUE_WORDS = {"예", "참", "y", "yes", "true", "1", "o"}
FALSE_WORDS = {"아니오", "거짓", "n", "no", "false", "0", "x", ""}


class EditError(Exception):
    """입력 글자를 값으로 못 바꿈 — 화면에 칸별로 보여준다."""


class NotFoundError(EditError):
    """이름으로 쓴 항목이 없음 — 등록 화면은 등록 중인 항목 자신인지 한 번 더 본다."""


def is_ref(v) -> bool:
    return isinstance(v, dict) and "item_id" in v and "category" in v


def is_eras(v) -> bool:
    return isinstance(v, list) and bool(v) and all(isinstance(e, dict) and ("세기" in e or "특수" in e) for e in v)


def game_order(keys) -> list:
    rank = {k: n for n, k in enumerate(GAME_KEY_ORDER)}
    return sorted(keys, key=lambda k: rank.get(k, len(rank)))


def table_columns(rows: list[dict]) -> list[tuple[str, str | None]]:
    """dict 목록의 칸 목록 — 레벨 묶음({모험, 교역, 전투})은 (키, 하위 키)로 나눈다."""
    cols: list[tuple[str, str | None]] = []
    for r in rows:
        for k, x in r.items():
            subs = game_order(x) if isinstance(x, dict) and x and set(x) <= LEVEL_KEYS else [None]
            for s in subs:
                if (k, s) not in cols:
                    cols.append((k, s))
    rank = {k: n for n, k in enumerate(TABLE_KEY_ORDER)}
    level_rank = {k: n for n, k in enumerate(GAME_KEY_ORDER)}
    cols.sort(key=lambda c: (rank.get(c[0], len(rank)), level_rank.get(c[1], -1) if c[1] else -1))
    return cols


# ---------------------------------------------------------------------------
# 종류 정하기
# ---------------------------------------------------------------------------


def value_kind(samples: list, type_hint: str = "") -> dict:
    """실제 값들로 종류를 정한다. 반환: {'kind': …, 'cats': [...] (참조), 'cols': [...] (표)}."""
    vals = [s for s in samples if s not in (None, [], {}, "")]
    if type_hint == "시대[]" or (vals and is_eras(vals[0])):
        return {"kind": "eras"}
    if not vals:
        return {"kind": "json"}
    if all(isinstance(v, bool) for v in vals):
        return {"kind": "bool"}
    if all(isinstance(v, int) and not isinstance(v, bool) for v in vals):
        return {"kind": "int"}
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
        return {"kind": "json"}
    if all(isinstance(v, str) for v in vals):
        return {"kind": "text"}
    if all(is_ref(v) for v in vals):
        return {"kind": "ref", "cats": sorted({v["category"] for v in vals})}
    if all(isinstance(v, list) and all(is_ref(e) for e in v) for v in vals):
        return {"kind": "refs", "cats": sorted({e["category"] for v in vals for e in v})}
    if all(isinstance(v, list) and all(isinstance(e, str) for e in v) for v in vals):
        return {"kind": "lines"}
    if all(isinstance(v, list) and all(isinstance(e, dict) and not is_ref(e) for e in v) for v in vals):
        rows = [e for v in vals for e in v]
        cols = table_columns(rows)
        cells = {}
        for k, s in cols:
            col_vals = [(r.get(k) or {}).get(s) if s else r.get(k) for r in rows]
            cells[(k, s)] = {"kind": "int"} if s else value_kind(col_vals)
        return {"kind": "table", "cols": cols, "cells": cells}
    if all(isinstance(v, dict) and not is_ref(v) for v in vals):
        if all(isinstance(x, (int, str)) or x is None for v in vals for x in v.values()):
            return {"kind": "dict", "keys": game_order(dict.fromkeys(k for v in vals for k in v))}
        return {"kind": "json"}
    return {"kind": "json"}


def field_kind(field: dict, samples: list) -> dict:
    """refined.fields 행(type, column_type) + 그 칸의 실제 값들 → 종류."""
    t, ct = field["type"], field["column_type"]
    m = re.fullmatch(r"→(\w+)", t)
    if ct == "integer" and m:
        return {"kind": "ref", "cats": [m.group(1)], "id_only": True}
    if ct == "integer":
        return {"kind": "int"}
    if ct == "boolean":
        return {"kind": "bool"}
    if ct == "text":
        return {"kind": "text"}
    if ct == "text[]":
        return {"kind": "lines"}
    if not samples and (m := re.fullmatch(r"→([\w|*]+)(\[\])?", t)):  # 값이 아직 없는 참조 칸 — 정의된 대상 카테고리로
        return {"kind": "refs" if m.group(2) else "ref", "cats": [] if m.group(1) == "*" else sorted(m.group(1).split("|"))}
    return value_kind(samples, t)


# ---------------------------------------------------------------------------
# 값 → 글자
# ---------------------------------------------------------------------------


NEWLINE_MARK = "↵"  # 표 칸 안의 줄바꿈 — 탭 구분 한 줄에 담기 위해


def ref_text(item_id: int, name: str | None, cats: list[str], counts: dict | None) -> str:
    """참조 → 이름. 이 칸이 가리킬 수 있는 카테고리(cats) 안에 같은 이름이 여러 개면 '이름#123'으로 써서
    되돌릴 때 정확히 찾게 한다(웹앱 이름 찾기도 같은 카테고리 범위에서 찾는다). counts: (카테고리, 이름) → 항목 수."""
    if not name:
        return f"#{item_id}"
    if counts is None:
        return name
    n = sum(counts.get((c, name), 0) for c in cats) if cats else counts.get(("*", name), 0)
    return f"{name}#{item_id}" if n > 1 else name


def name_counts(rows) -> dict:
    """(카테고리, 이름) 행들 → {(카테고리, 이름): 수, ('*', 이름): 전체 수} — encode의 dups 인자."""
    counts: dict = {}
    for category, name in rows:
        counts[(category, name)] = counts.get((category, name), 0) + 1
        counts[("*", name)] = counts.get(("*", name), 0) + 1
    return counts


def encode(value: Any, spec: dict, names: dict | None = None, cell: bool = False, dups: dict | None = None) -> str:
    """값을 수정 화면 글자로. names: (카테고리, item_id) → 이름 (정수로 저장된 참조용),
    dups: (카테고리, 이름) → 항목 수(이름이 겹치면 '이름#번호'). cell: 표 칸 안(한 줄)."""
    kind = spec["kind"]
    if value is None or value == [] or value == {}:
        return ""
    if kind == "int":
        return str(value)
    if kind == "bool":
        return "예" if value else "아니오"
    if kind == "text":
        return str(value)
    if kind == "lines":
        return (" / " if cell else "\n").join(value)
    if kind == "ref":
        if isinstance(value, int):
            return ref_text(value, (names or {}).get((spec["cats"][0], value)), spec["cats"], dups)
        # 저장된 이름은 원본 링크 글자('관석의 펜던트 1')일 수 있어 실제 항목 이름을 우선 쓴다
        return ref_text(value["item_id"], (names or {}).get((value["category"], value["item_id"])) or value.get("name"),
                        spec.get("cats") or [], dups)
    if kind == "refs":
        return (" / " if cell else "\n").join(
            encode(v, {"kind": "ref", "cats": spec.get("cats") or []}, names, cell, dups) for v in value)
    if kind == "eras":
        return show_eras(value)
    if kind == "dict":
        # jsonb는 키 순서를 바꿔 저장하므로 게임 화면 순서(모험·교역·전투, 항해장·감시 …)로
        parts = [f"{k}{' ' if cell else ': '}{value[k]}" for k in game_order(value) if value[k] is not None]
        return (", " if cell else "\n").join(parts)
    if kind == "table":
        cols = spec["cols"]
        lines = ["\t".join(s or k for k, s in cols)]
        for r in value:
            lines.append("\t".join(
                encode((r.get(k) or {}).get(s) if s else r.get(k), spec["cells"][(k, s)], names, cell=True, dups=dups)
                .replace("\t", " ").replace("\n", NEWLINE_MARK)
                for k, s in cols))
        return "\n".join(lines)
    return json.dumps(value, ensure_ascii=False)


# ---------------------------------------------------------------------------
# 글자 → 값
# ---------------------------------------------------------------------------

ERA_SHOWN = re.compile(r"(\d+)세기(?: ([\d·]+)기)?")


def parse_eras(text: str):
    """'15세기 4·5기, 16세기 1기' / '14세기' / '신화시대' (화면 표기) 또는 원본 표기('17세기 : 1, 2') → [{세기, 기}]."""
    t = text.strip()
    if not t:
        return None
    try:
        return eras(t)
    except ParseError:
        pass
    out = []
    for part in [p.strip() for p in t.split(",") if p.strip()]:
        if part in ("신화시대", "기원전"):
            out.append({"특수": part})
            continue
        m = ERA_SHOWN.fullmatch(part)
        if not m:
            raise EditError(f"시대 형식 아님: '{part}' (예: 15세기 4·5기, 16세기 1기)")
        periods = [int(x) for x in m.group(2).split("·")] if m.group(2) else [None]
        out += [{"세기": int(m.group(1)), "기": p} for p in periods]
    return out


def parse_scalar(text: str):
    t = text.strip()
    if re.fullmatch(r"-?[\d,]+", t) and re.search(r"\d", t):
        return int(t.replace(",", ""))
    return t


Resolver = Callable[[str, list[str], list[dict]], dict]


def decode(text: str, spec: dict, resolve: Resolver, current: Any = None, cell: bool = False):
    """수정 화면 글자를 값으로. resolve(이름, 카테고리 목록, 지금 값의 참조들) → 참조. 빈 글자는 None."""
    kind = spec["kind"]
    t = (text or "").strip()
    if kind == "bool":
        if t.lower() in TRUE_WORDS:
            return True
        if t.lower() in FALSE_WORDS:
            return False
        raise EditError(f"'예' 또는 '아니오'로 입력: '{t}'")
    if not t:
        return None
    if kind == "int":
        if not re.fullmatch(r"-?[\d,]+", t):
            raise EditError(f"숫자가 아님: '{t}'")
        return int(t.replace(",", ""))
    if kind == "text":
        return t.replace(NEWLINE_MARK, "\n") if cell else t
    if kind == "lines":
        return [p.strip() for p in (t.split(" / ") if cell else t.splitlines()) if p.strip()]
    known = refs_in(current)
    if kind == "ref":
        return resolve(t, spec.get("cats") or [], known)
    if kind == "refs":
        return [resolve(p.strip(), spec.get("cats") or [], known)
                for p in (t.split(" / ") if cell else t.splitlines()) if p.strip()]
    if kind == "eras":
        return parse_eras(t)
    if kind == "dict":
        out = {}
        for part in [p.strip() for p in re.split(r", |\n" if cell else r"\n", t) if p.strip()]:
            # 화면 칸: '필요 선원: 40'(키에 공백 가능), 표 칸 안: '감시 40'(마지막 단어가 값)
            m = re.fullmatch(r"(.+?):\s*(\S.*)", part) if not cell else re.fullmatch(r"(.+)\s+(\S+)", part)
            if not m:
                raise EditError(f"'키: 값' 형식 아님: '{part}'")
            out[m.group(1).strip()] = parse_scalar(m.group(2))
        return out
    if kind == "table":
        return decode_table(t, spec, resolve, current)
    try:
        return json.loads(t)
    except json.JSONDecodeError as e:
        raise EditError(f"JSON 형식 오류: {e.msg} ({e.lineno}행)") from e


def decode_table(text: str, spec: dict, resolve: Resolver, current) -> list[dict] | None:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return None
    header = [h.strip() for h in lines[0].split("\t")]
    by_label = {(s or k): (k, s) for k, s in spec["cols"]}
    unknown = [h for h in header if h not in by_label]
    if unknown:
        raise EditError(f"모르는 칸 이름: {', '.join(unknown)} (쓸 수 있는 칸: {', '.join(by_label)})")
    current_rows = current if isinstance(current, list) else []
    out = []
    for n, ln in enumerate(lines[1:], 1):
        cells = ln.split("\t")
        row: dict = {}
        for h, c in zip(header, cells):
            k, s = by_label[h]
            try:
                v = decode(c, spec["cells"][(k, s)], resolve, [r.get(k) for r in current_rows], cell=True)
            except EditError as e:
                raise EditError(f"데이터 {n}행 '{h}' 칸: {e}") from e
            if s:
                if v is not None:
                    row.setdefault(k, {})[s] = v
            elif v is not None or spec["cells"][(k, s)]["kind"] == "bool":
                row[k] = v
        out.append(row)
    return out or None


def refs_in(value) -> list[dict]:
    if is_ref(value):
        return [value]
    if isinstance(value, dict):
        return [r for v in value.values() for r in refs_in(v)]
    if isinstance(value, list):
        return [r for v in value for r in refs_in(v)]
    return []


def canonical(value, spec: dict | None = None) -> str:
    """바뀌었는지 비교용 — 참조는 (카테고리, item_id)만, 정수로 저장된 참조는 참조로 맞춘다."""
    def strip(v):
        if is_ref(v):
            return {"category": v["category"], "item_id": v["item_id"]}
        if isinstance(v, dict):
            return {k: strip(x) for k, x in v.items() if x not in (None, [], {})}
        if isinstance(v, list):
            return [strip(x) for x in v]
        return v
    if spec and spec.get("id_only") and isinstance(value, int):
        value = {"category": spec["cats"][0], "item_id": value}
    if value in ([], {}, ""):
        value = None
    return json.dumps(strip(value), ensure_ascii=False, sort_keys=True)
