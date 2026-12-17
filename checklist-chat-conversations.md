# 체크리스트: chat.ai 대화 목록과 서버 대화 고르기

- [x] plan / checklist / context-notes 작성
- [x] 웹앱 `api_keys.scope`, 설정 > API 키 쓰임새, `/auth/check` Bearer chat 키, `/api/v1`은 api 키만
- [x] `chat/proxy.ts` — Authorization 전달, `x-dho-user`, JSON 오류 모양
- [x] `chat/lib/conversations.ts` — 테이블·저장·목록·옮기기
- [x] `chat/lib/chat-pipeline.ts` — 1·2단계 옮기기, 최근 12개 메시지 글만
- [x] `chat/lib/conversation-router.ts` — 대화 고르기, 제목·요약 갱신
- [x] `/api/ask`, `/api/ask/{id}/move`, `/api/conversations*`, `/api/chat` 지움
- [x] 화면 — 대화 목록, 새 대화, 이름 바꾸기·지우기, 알맞은 대화 찾기
- [x] `chat/VOICE_API.md`, `chat/README.md`
- [x] `npm run lint` / `npm run build`
- [x] 로컬 Postgres(pgvector) + 가짜 웹앱·OpenAI·DeepSeek 서버로 저장·고르기·스트림·중복·409·옮기기 확인
- [ ] 웹앱 테스트(test_auth, test_api) — DB가 있는 곳에서
- [x] main 병합(2026-12-17 사용자 요청)
- [ ] 사용자: 배포(webapp + chat), 설정 > API 키에서 쓰임새 "챗봇" 키 발급
- [ ] 사용자 실사용 확인(실제 모델로 대화 고르기 숫자 맞추기)
