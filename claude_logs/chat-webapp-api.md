# 챗봇에 웹앱 계산 API 연결

## 2026-12-17
- 요청: chat.ai 이후 웹앱에 기능이 많이 늘었으니, 이미 있는 계산 API 4종(비교, 레시피 생산, 여러 레시피 생산, 퀘스트 동선 단일·통합)을 챗봇에 붙여 달라.
- 행동: `chat/lib/webapp-api.ts`(내부 호출 + 결과 줄이기)와 도구 4개(compare_items, plan_recipe_production, plan_multi_production, get_quest_route), 1·2단계 프롬프트 안내, DHO_CHAT_API_KEY 설정 추가.
- 결정과 이유: 계산은 웹앱 Python에만 있어 HTTP로 부른다(같은 결과, 중복 구현 없음). 내부 주소는 proxy.ts와 같은 WEBAPP_INTERNAL_URL. 키는 챗봇 전용으로 따로 발급해 폐기·사용 기록을 분리. 퀘스트 단일·통합은 도구 하나(id 개수로 엔드포인트 선택), 생산은 입력이 달라 둘로. 2단계 system에 붙는 양을 줄이려고 지도·선택지·트리 노드 판매처를 빼고 6만 자에서 자른다.
- 확인: lint·build 통과, 가짜 웹앱 서버로 파라미터·오류 처리·줄이기 확인.
- 미해결: 실제 웹앱·DB·LLM으로 답변 품질 확인, 운영 키 발급과 .env 반영, 실제 응답 크기 확인(필요하면 DROP_KEYS 조정).
- 병합: 사용자 요청으로 claude/project-thread-bslq63(계산 도구 4종 + 대화 목록)을 main에 병합(커밋 d2d7b19). 충돌은 CHANGELOG 한 곳, 두 기록을 모두 남김. 병합 뒤 lint·build 통과, DB 없이 되는 파이썬 테스트 177개 통과. 배포는 사용자.
