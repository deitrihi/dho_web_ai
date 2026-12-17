# 체크리스트: chat.ai 대화 목록과 서버 대화 고르기

- [x] plan / checklist / context-notes 작성
- [ ] 웹앱 `chat_keys` 테이블, 설정 > 챗봇 키, `/auth/check` Bearer 키·user_id
- [ ] `chat/proxy.ts` — user_id 헤더, Authorization 전달
- [ ] `chat/lib/conversations.ts` — 테이블·저장·목록
- [ ] `chat/lib/chat-pipeline.ts` — 1·2단계 옮기기
- [ ] `chat/lib/conversation-router.ts` — 대화 고르기, 제목·요약 갱신
- [ ] `/api/chat` 저장·자동 고르기, `/api/conversations*`, `/api/ask`
- [ ] 화면 — 대화 목록, 새 대화, 이름 바꾸기·삭제, 자동 찾기
- [ ] `npm run lint` / `npm run build`, 로컬 Postgres로 저장·고르기 확인
- [ ] 화면 미리보기
- [ ] 사용자: 병합·배포(webapp + chat), 설정 > 챗봇 키 발급
- [ ] 사용자 실사용 확인
