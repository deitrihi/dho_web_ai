# 플랜 — chat.ai 대화 목록과 서버 대화 고르기

## 목표
- chat.ai를 단일 창에서 여러 대화로 나눈다. "새 대화", 대화 목록, 사용자별 DB 저장(새로고침해도 유지), 예전 대화를 다시 열어 이어 묻기(사용자 요청 2026-12-17 "대화 목록으로 만들어주는데, 음성비서 채널에서 요구사항이 있을꺼야 확인해서 함께 진행해줘").
- 음성비서 채널에서 정한 것을 같이 넣는다. 서버가 질문에 맞는 대화를 고르고(직전 대화 → 이름 → 요약 유사도 → 새 대화), 음성 비서는 질문만 보내 답과 고른 대화를 받는다. 음성 비서용 사용자별 키.

## 방법
- 저장(챗봇 쪽에서 처음 쓸 때 만든다, `chat/lib/conversations.ts`)
  - `chat_conversations(id text, user_id, title, title_auto, summary, summary_embedding real[], created_at, updated_at)`
  - `chat_messages(conversation_id, id, seq, role, message jsonb, created_at)` — UIMessage 그대로
- 사용자 식별: `chat/proxy.ts`가 `/auth/check` 결과의 user_id를 `x-dho-user-id` 요청 헤더로 넘긴다(클라이언트가 보낸 값은 덮어씀). 라우트는 이 헤더로 소유자를 확인한다.
- 음성 비서 키: 웹앱 `chat_keys`(사용자에 묶인 키, sha256 해시만 저장), 설정 > 계정 관리 > 챗봇 키에서 본인이 발급·폐기. `/auth/check`가 `Authorization: Bearer <키>`도 받는다. proxy.ts는 Authorization을 그대로 넘긴다.
- 1·2단계 파이프라인은 `chat/lib/chat-pipeline.ts`로 옮겨 웹(`/api/chat`, 스트림)과 음성(`/api/ask`, JSON)이 같이 쓴다.
- `/api/chat`: 클라이언트는 새 메시지 하나와 `conversationId`(또는 자동 고르기)만 보낸다. 서버가 DB에서 앞 대화를 읽어 붙이고, 질문은 바로, 답은 끝날 때 저장한다. 고른 대화는 `data-conversation` 파트로 알린다.
- 답이 끝나면(after) gpt-5-mini로 제목(처음 한 번)·요약을 갱신하고 요약을 임베딩해 둔다.
- 대화 고르기(`chat/lib/conversation-router.ts`): "새 대화로" → 새 대화 / "<이름> 대화에서" → 제목이 맞는 대화 / 마지막 대화를 5분 안에 다시 부름 → 그 대화 / 요약 임베딩 코사인 유사도(높으면 바로, 애매하면 gpt-5-mini가 후보 중 고름) / 그 밖은 새 대화.
- API: `GET/POST /api/conversations`, `GET/PATCH/DELETE /api/conversations/[id]`, `POST /api/conversations/[id]/split`(이 메시지부터 새 대화로 옮김 — "아니, 새 대화로"), `POST /api/ask`.
- 화면: 왼쪽 대화 목록(좁은 화면은 접기), 새 대화, 이름 바꾸기·삭제, 새 대화 화면에 "알맞은 대화 자동으로 찾기" 체크(기본 끔). 마지막으로 연 대화는 localStorage로 기억.

## 범위 밖
- 답변 속 아이템 링크(별도 개선 항목으로 남김).
- 음성 비서 앱 자체, 스트리밍 음성 API(음성비서 채널 API 약속 초안이 오면 맞춘다).
- run_sql 읽기 전용 DB 계정(앞서 제안한 개선 1번).
