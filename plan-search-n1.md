# 검색 N+1 쿼리 단일화 계획

## 목표
`/search`의 `get_search_results`가 매칭 카테고리마다 같은 ILIKE를 다시 실행(N+1)해서 짧은 검색어가 2~5초 걸리는 문제를 해결한다.

## 방법
- 카테고리별 건수 쿼리 + 카테고리별 항목 쿼리(N회) + 라벨 쿼리(N회)를 한 번의 쿼리로 합친다.
  - `COUNT(*) OVER (PARTITION BY category)`로 건수, `ROW_NUMBER() OVER (PARTITION BY category ORDER BY item_id)`로 카테고리당 상위 `SEARCH_PER_CATEGORY`건.
  - `category_localization`을 조인해서 대분류명·라벨도 같이 가져온다.
- 정렬 규칙(대분류 순서, 커스텀 소분류 순서/건수순)과 반환 구조는 그대로 둔다.

## 검증
- 수정 전후 7개 검색어 결과가 같은지 비교(동률 카테고리 순서 차이는 허용).
- 응답 시간 비교.
