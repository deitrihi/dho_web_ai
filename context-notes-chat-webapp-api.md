# 컨텍스트 노트 — 챗봇에 웹앱 계산 API 연결

- 2026-12-17: 사용자 요청 "API 4종부터 붙여줘"(비교, 레시피 생산, 여러 레시피 생산, 퀘스트 동선 단일·통합).
- 계산은 웹앱 Python(dho_webapp.py의 *_data 함수)에만 있어서 챗봇이 DB로 다시 짜지 않고 `/api/v1`을 HTTP로 부른다. 웹앱 화면과 같은 결과.
- 내부 주소는 proxy.ts가 이미 쓰는 `WEBAPP_INTERNAL_URL`(compose에서 http://webapp:5050). `/api/v1`은 gate_full_site에서 빠져 있어 키만 있으면 된다.
- 키는 웹앱 api_keys 테이블에서 발급한 챗봇 전용 키를 `DHO_CHAT_API_KEY`로 받는다. 따로 두면 폐기·사용 기록을 챗봇만 따로 볼 수 있다.
- 퀘스트 단일·통합은 도구 하나로 둔다(id 개수와 보고 옵션으로 엔드포인트를 고른다). 통합은 웹앱 QUEST_COMBO_MAX=2라 도구 입력도 최대 2개.
- 생산은 단일(fill=창고 최대 횟수)과 여러 레시피(창고 넘칠 때 중간 제작)의 입력·응답이 달라 도구를 나눈다.
- 응답 줄이기: formatGatheredData가 JSON.stringify(…, null, 2)로 2단계 system에 붙이므로 지도 좌표·도시 선택지 목록·트리 노드별 판매처처럼 답변에 안 쓰는 큰 값을 뺀다. 형태를 실제 DB로 확인하지 못해(클라우드에 DB 없음) 키 이름으로만 빼고, 모르는 키는 그대로 둔다. 길이 상한 60,000자.
- 확인(2026-12-17, 클라우드): npm run lint·build 통과. 실제 응답 모양을 흉내 낸 가짜 /api/v1 서버로 도구 함수 호출 확인 — 쿼리 파라미터(items, materials, count, fill, src_/have_/skip/slot, count_<id>, return, report)와 Bearer 키 전달, 키 없음·401·404·500·연결 실패가 {error}로 돌아오는 것, 지도·선택지 값 제거, 6만 자 넘으면 잘림 표시. 실제 웹앱·DB·LLM으로는 확인 못 함.
- 빌드 경고(Turbopack, next.config.ts → lib/error-log.ts의 process.cwd 경로)는 main에서도 나오는 기존 경고.
