# 플랜 — chat.ai 대화 목록과 서버 대화 고르기

## 목표
- chat.ai를 단일 창에서 여러 대화로 나눈다. "새 대화", 대화 목록, 사용자별 DB 저장(새로고침해도 유지), 예전 대화를 다시 열어 이어 묻기(사용자 요청 2026-12-17 "대화 목록으로 만들어주는데, 음성비서 채널에서 요구사항이 있을꺼야 확인해서 함께 진행해줘").
- 음성비서 채널의 "음성 비서 ↔ chat.ai API 약속" 초안을 서버 설계 기준으로 삼는다. 구현 내용은 `chat/VOICE_API.md`.

## 방법
- 인증: 웹앱 `api_keys`에 `scope`(api·chat) 칸. chat 키는 발급한 사람(created_by)이 주인. `/auth/check`가 Bearer chat 키를 받아 주인 이메일로 확인. `/api/v1`은 api 키만.
- `chat/proxy.ts`: Authorization도 `/auth/check`에 넘기고, 확인된 이메일을 `x-dho-user` 요청 헤더로 라우트에 넘긴다. API 오류는 `{"error":{"code","message"}}`.
- 저장(`chat/lib/conversations.ts`, 처음 쓸 때 테이블을 만든다): `chat_conversations(id uuid, user_email, title, title_set, summary, summary_embedding vector(1536), last_used_at, created_at)`, `chat_messages(id, conversation_id, seq, role, parts jsonb, via, client_msg_id, status, created_at)`.
- 1·2단계 파이프라인은 `chat/lib/chat-pipeline.ts`로 옮겨 `/api/ask`와 옮기기가 같이 쓴다. 모델에는 최근 메시지 12개의 글만 보낸다.
- 대화 고르기(`chat/lib/conversation-router.ts`): named → recent(5분) → similar(≥0.75, 2등보다 0.05) → llm(0.5~) → new. 답 뒤(after) 요약·임베딩 갱신, 제목은 처음 한 번.
- API: `GET /api/conversations`, `GET /api/conversations/{id}/messages`, `POST /api/ask`(스트림, data-route·data-done), `POST /api/ask/{id}/move`, `PATCH`·`DELETE /api/conversations/{id}`. 예전 `/api/chat`은 지운다.
- 화면: 왼쪽 대화 목록(좁은 화면은 ☰로 열기), 새 대화, 이름 바꾸기·지우기, 새 대화 화면에 "알맞은 대화를 찾아서 이어가기" 체크(기본 끔). 마지막으로 연 대화는 localStorage.

## 범위 밖
- 답변 속 아이템 링크(따로 할 일로 남김).
- 음성 비서 앱 자체.
- run_sql 읽기 전용 DB 계정(앞서 제안한 개선 1번).
