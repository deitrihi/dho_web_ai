# 컨텍스트 노트 — 외부 개발자용 JSON API

- 2026-11-18: 사용자 답변 — 외부 개발자 키 발급, 정제 데이터 우선, 조회+계산+문서(저장 목록 제외).
- API를 별도 모듈이 아니라 `dho_webapp.py` 안 Blueprint로 둔다. 계산 함수(build_produce_tree, quest_guide 등)가 전부 이 파일에 있어 분리하면 순환 import가 생긴다.
- 기존 `/api/sell-prices`(ADMIN_TOKEN)는 sell_price_app 전용이라 그대로 두고, 새 API는 `/api/v1` 아래에 둔다.
- 키는 sha256 해시만 저장한다. 키 자체가 무작위 32바이트라 느린 해시(bcrypt)가 필요 없고, 요청마다 조회하기 쉽다.
- 계산 API 입력은 웹앱 URL 쿼리와 같게 둔다. 웹앱 화면에서 쓰던 URL의 경로만 바꾸면 같은 결과를 JSON으로 받는다.
- 항목 상세는 `fields`(정제 레코드 그대로, 참조는 {category,item_id,name}) + `attrs`/`tables`(비교 화면과 같은 글자+링크 형식, 정제 없으면 원본)를 함께 준다.
- 계산 분리: compare_data / recipe_produce_data / produce_cart_data / quest_route_data / quest_combo_data. 화면 라우트는 여기에 색상·그룹 제목만 더해 렌더링한다. 저장·공유 스냅샷(render_snapshot)은 화면 라우트를 그대로 거치므로 영향 없음.
- 생산 API는 `_api_ends()`로 start/end를 쿼리에서만 읽는다. 화면의 produce_ends()는 사용자 설정·쿠키를 읽고 save_produce_ends()가 저장하는데, API 호출이 사용자 설정을 바꾸면 안 되기 때문.
- JSON 변환: set → 정렬 목록(비교 max), (카테고리, id) 튜플 키 → "카테고리:id"(레시피 yields), Markup → 문자열.
- 키 원문은 발급 POST 후 세션에 넣고 목록 GET에서 pop — 새로고침으로 재발급되지 않게 PRG. 세션 쿠키는 서명만 되고 암호화는 아니지만 발급자 본인 브라우저에 한 번만 머문다.
- last_used_at은 60초 간격으로만 갱신(요청마다 쓰기 방지).
- 범위 밖으로 남긴 것: rate limit(생산·퀘스트 통합 계산이 무거워 외부 공개 시 필요할 수 있음), CORS(브라우저에서 직접 부를 때), 저장 목록 API.
- 테스트: test_api.py 11개, 전체 207개 통과(로컬 Postgres 5434).
