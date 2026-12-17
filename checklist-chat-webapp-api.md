# 체크리스트: 챗봇에 웹앱 계산 API 연결

- [x] plan / checklist / context-notes 작성
- [x] `chat/lib/webapp-api.ts` — 내부 호출 + 응답 줄이기
- [x] `chat/app/api/chat/route.ts` — 도구 4개, 1단계·2단계 프롬프트 안내
- [x] `.env.example`, `chat/.env.local.example`, `docker-compose.yml` — DHO_CHAT_API_KEY
- [x] `chat/README.md` 도구 목록
- [x] `npm run lint` / `npm run build`
- [x] 가짜 웹앱 서버로 도구 호출·응답 줄이기 확인
- [ ] 사용자: 설정 > 사이트 관리 > API 키에서 챗봇용 키 발급, NAS `.env`에 DHO_CHAT_API_KEY, `./deploy.sh`로 chat 배포
- [ ] 사용자 실사용 확인
