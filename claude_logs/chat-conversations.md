# chat.ai 대화 목록과 서버 대화 고르기

## 2026-12-17
- 요청: chat.ai를 대화 목록으로 나누고, 음성비서 채널의 요구사항(서버가 대화를 고름, 음성 비서 키, API)을 같이 넣어 달라.
- 행동: 웹앱 `api_keys.scope`와 `/auth/check` Bearer chat 키, proxy.ts의 `x-dho-user`, 대화·메시지 테이블, 1·2단계 파이프라인 분리, 대화 고르기(named → recent → similar → llm → new), `/api/ask`·옮기기·대화 API, 웹 화면 대화 목록. `/api/chat`은 지움.
- 결정과 이유: 음성비서 채널 초안을 기준으로 하고, 초안의 열린 항목은 초안 값으로 넣어 context-notes에 가정으로 적었다. 웹 화면도 같은 API로 옮겨 저장이 한 곳에서만 일어나게 했다. 모델에는 최근 12개 메시지의 글만 보내 대화가 길어져도 비용이 늘지 않게 했다.
- 확인: lint·build 통과. 로컬 Postgres(pgvector)로 저장·목록·옮기기·이름 매칭·유사도 판정, 가짜 웹앱·OpenAI·DeepSeek 서버로 /api/ask 스트림 순서, 요약·제목 저장, recent·named·similar·llm·explicit, 중복 client_msg_id 재전송, 409, 422, 404, 옮기기, 남의 x-dho-user 헤더 덮어쓰기.
- 미해결: 웹앱 테스트(test_auth·test_api)는 DB가 없어 못 돌림. 실제 모델·DB로 답과 대화 고르기 숫자 확인. 아이템 링크. 병합·배포·chat 키 발급은 사용자.
- 병합: 사용자 요청으로 claude/project-thread-bslq63(계산 도구 4종 + 대화 목록)을 main에 병합(커밋 d2d7b19). 충돌은 CHANGELOG 한 곳, 두 기록을 모두 남김. 병합 뒤 lint·build 통과, DB 없이 되는 파이썬 테스트 177개 통과. 배포는 사용자.
