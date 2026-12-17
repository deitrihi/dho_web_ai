# 플랜 — 챗봇에 웹앱 계산 API 연결

## 목표
- chat.ai가 DB만 직접 조회해서, chat.ai 이후 웹앱에 생긴 계산 기능을 못 쓴다(사용자 지적 2026-12-17).
- 웹앱 `/api/v1`에 이미 있는 계산 API 4종(비교, 레시피 생산, 여러 레시피 생산, 퀘스트 동선 단일·통합)을 챗봇 1단계 도구로 붙인다(사용자 요청 2026-12-17 "API 4종부터 붙여줘").

## 방법
- `chat/lib/webapp-api.ts`: 웹앱 내부 주소(`WEBAPP_INTERNAL_URL`, proxy.ts와 같은 값)로 `Authorization: Bearer <DHO_CHAT_API_KEY>`를 붙여 GET 호출. 실패는 throw하지 않고 `{error}`로 돌려 모델이 다른 방법을 고르게 한다.
- 도구 4개(`chat/app/api/chat/route.ts`).
  - `compare_items` → `/compare`
  - `plan_recipe_production` → `/recipes/<id>/produce`
  - `plan_multi_production` → `/produce`
  - `get_quest_route` → 퀘스트 1개면 `/quests/<id>/route`, 2개이거나 보고 옵션이 있으면 `/quests/route`
- 입력은 id(카테고리:id, 레시피 id, 퀘스트 id). id는 기존 도구(get_item_detail, search_items)로 찾는다고 프롬프트에 안내.
- 2단계로 넘기는 양 줄이기: 지도·화면 전용 키(route_map, point_map, maps, map_xy, start_options 등) 제거, `{text, links}` 칸은 글자만, 비교표 칸은 한 줄 글자로, 생산 트리 노드의 판매처 목록은 빼고(구매 목록에 같은 판매처가 있음), 그래도 크면 길이 상한에서 자른다.
- 설정: `.env.example`·`chat/.env.local.example`에 `DHO_CHAT_API_KEY`, `docker-compose.yml` chat 서비스 environment에 같은 이름.

## 범위 밖
- API가 아직 없는 기능(목표 공략, 매각 단가, 해역 거리·항로, 해역조사, 선박 빌드, 캐릭터별 기록)은 다음 단계.
- 생산 동선의 구입·생산 도시 직접 지정(buy_at_ 등)은 도구 입력에 넣지 않는다.
