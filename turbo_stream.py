#!/usr/bin/env python3
"""dho-archive.vercel.app(React Router 7)의 `<route>.data` 응답(turbo-stream 포맷) 디코더.

포맷 설명
--------
`.data` 응답 바디는 그 자체로 유효한 JSON 배열이다. 배열의 각 원소가 "슬롯"이고,
반복되는 문자열/객체를 중복 없이 한 번만 담기 위해 다른 슬롯을 가리키는 정수 인덱스로
참조를 표현한다.

- 슬롯 값이 dict이고 키가 전부 `"_숫자"` 형태면: 각 `"_K": V` 쌍은 "키 이름은 slot[K],
  값은 slot[V]"라는 (키, 값) 참조 쌍이다. 즉 `resolve(K)`가 실제 필드명, `resolve(V)`가
  실제 필드값이다.
- 슬롯 값이 list면: 각 원소는 다른 슬롯을 가리키는 인덱스다.
- 그 외(str/int/float/bool/None)는 이미 리터럴 값이라 그대로 쓰면 된다.
- 음수 인덱스(예: `-7`)는 일반 슬롯이 아니라 `undefined`류 센티널이다.

실측(2026-09-10, `/db/quest/4056645` 상세 페이지의 "갱신 2026-08-21"과
`/db/quest.data`에서 뽑은 `updated_at: "2026-08-21 01:19:29"`가 일치)으로 검증함.
`plan-data-sync.md`/`context-notes-data-sync.md` 참고.
"""
from __future__ import annotations

from typing import Any

UNDEFINED = object()  # 음수 인덱스(참조 불가) 자리 표시자


def resolve(arr: list, idx: int, cache: dict[int, Any] | None = None) -> Any:
    """arr[idx]를 실제 값으로 재귀적으로 해석한다."""
    if idx < 0:
        return UNDEFINED
    if cache is None:
        cache = {}
    if idx in cache:
        return cache[idx]

    raw = arr[idx]
    if isinstance(raw, dict) and raw and all(k.startswith("_") for k in raw):
        cache[idx] = {}  # 순환 참조 대비(있다면) 먼저 채워둠
        resolved = {
            resolve(arr, int(k[1:]), cache): resolve(arr, v, cache) for k, v in raw.items()
        }
        cache[idx] = resolved
        return resolved
    if isinstance(raw, list):
        cache[idx] = []
        resolved = [resolve(arr, i, cache) for i in raw]
        cache[idx] = resolved
        return resolved
    cache[idx] = raw
    return raw


def extract_route_data(arr: list) -> dict:
    """루트(slot 0)를 해석해서 {routeId: {...loader data...}} 형태로 돌려준다."""
    return resolve(arr, 0)


def find_list_data(arr: list) -> dict:
    """여러 라우트 데이터 중 `rows`/`total`을 가진 목록(category) 라우트의 data를 찾는다.
    라우트 id 이름에 의존하지 않아서(예: "routes/category") 사이트 구조가 조금 바뀌어도
    안전하다."""
    root = extract_route_data(arr)
    for route_result in root.values():
        if not isinstance(route_result, dict):
            continue
        data = route_result.get("data")
        if isinstance(data, dict) and "rows" in data and "total" in data:
            return data
    raise ValueError("응답에서 rows/total을 가진 목록 데이터를 찾지 못했습니다")


def extract_rows(list_data: dict) -> list[dict]:
    """find_list_data()가 돌려준 dict에서 항목 레코드(entity) 리스트만 뽑는다."""
    rows = list_data.get("rows", [])
    entities = []
    for row in rows:
        entity = row.get("entity") if isinstance(row, dict) else None
        if isinstance(entity, dict) and "id" in entity:
            entities.append(entity)
    return entities
