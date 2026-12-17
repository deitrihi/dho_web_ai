# 음성 비서 ↔ chat.ai API

음성비서 채널과 같이 정한 약속(2026-12-17 초안)을 구현한 내용. 웹 화면(`app/page.tsx`)도 같은 API를 쓴다. 주소는 모두 basePath `/chat` 아래.

## 인증

- 웹: 웹앱 로그인 쿠키. 음성 비서: `Authorization: Bearer <키>`. 키는 웹앱 설정 > 사이트 관리 > API 키에서 쓰임새 "챗봇"으로 발급한다(발급한 사람이 키 주인이자 대화 주인).
- `proxy.ts`가 쿠키와 Authorization을 웹앱 `/auth/check`에 넘긴다. 200이면 확인된 이메일을 `x-dho-user` 요청 헤더로 붙여 라우트에 넘긴다(밖에서 온 같은 헤더는 덮어씀).
- 쓰임새 "API" 키는 챗봇에 못 쓰고, "챗봇" 키는 `/api/v1`에 못 쓴다.

## 엔드포인트

| 요청 | 하는 일 | 응답 |
|---|---|---|
| `GET /chat/api/conversations` | 내 대화 목록, 최근 질문 순 | `{"conversations": [{id, title, summary, last_used_at, message_count}]}` |
| `GET /chat/api/conversations/{id}/messages` | 대화 하나의 메시지(UIMessage + `via`, `status`, `created_at`) | `{"conversation": {...}, "messages": [...]}` |
| `POST /chat/api/ask` | 질문하기 | 스트림 |
| `POST /chat/api/ask/{질문 id}/move` | 그 질문(과 바로 뒤 답)을 새 대화로 옮겨 다시 답하기. 본문 없음 | 스트림 |
| `PATCH /chat/api/conversations/{id}` | 제목 바꾸기 `{"title": "..."}`(40자까지) | 바뀐 대화 |
| `DELETE /chat/api/conversations/{id}` | 대화 지우기(웹 화면용) | 204 |

질문하기 본문: `{"question": "...", "conversation": "auto" | "new" | 대화 id, "client_msg_id": "...", "via": "voice" | "web"}`. `conversation`을 빼면 `auto`.

## 스트림

AI SDK(ai 7.x) UI 메시지 스트림(SSE `data: {json}` 줄, 끝에 `data: [DONE]`). 순서:

1. `{"type":"start","messageId":"a_..."}`
2. `{"type":"data-route","data":{"conversation_id","title","created","reason","confidence","candidates":[{"id","title","score"}]},"transient":true}`
3. 도구 조각(`tool-input-start` 등)과 `start-step`/`finish-step`
4. 답 `text-start` / `text-delta` / `text-end`
5. `{"type":"data-done","data":{"question_id":"q_...","answer_id":"a_...","status":"complete"|"incomplete"},"transient":true}` — 답을 저장한 뒤 보낸다
6. `{"type":"finish"}`

`incomplete`는 1단계가 도구 호출 한도(24스텝)에 걸려 자료 수집을 못 끝낸 경우. 스트림 중 오류는 `{"type":"error","errorText":"서버 에러가 발생했습니다."}`로 끝나고, 질문은 남고 답은 저장하지 않는다.

## 대화 고르기(`conversation: "auto"`)

먼저 맞는 데서 멈춘다(`lib/conversation-router.ts`).

1. `named` — 질문이 "<이름> 대화에서/로/에 ..."로 시작하고 제목이 맞는 대화(같은 제목 먼저, 없으면 제목에 이름이 든 최근 대화). 그 앞말은 떼고 저장·답한다. "새 대화로 ..."는 새 대화.
2. `recent` — 마지막 질문이 5분 안인 대화.
3. `similar` — 질문 임베딩과 대화 요약 임베딩의 코사인 유사도 1등이 0.75 이상이고 2등보다 0.05 이상 높음.
4. `llm` — 1등이 0.5 이상인데 3에 못 미치면 gpt-5-mini가 상위 3개 중 하나나 새 대화를 고름.
5. `new` — 그 밖.

지정한 대화는 `explicit`, `"new"`는 `new`. `confidence`는 named·recent·explicit·지정 new가 1, similar·llm은 고른 대화의 유사도, auto로 간 new는 1 − 1등 유사도(gpt-5-mini가 new를 고르면 0.5).

답을 저장한 뒤 gpt-5-mini가 대화 요약(3문장 이내)을 다시 쓰고 임베딩한다. 제목은 처음 한 번 짓고, 사용자가 바꾼 제목은 그대로 둔다.

## 오류(스트림 시작 전, JSON `{"error":{"code","message"}}`)

| 상태 | code | 언제 |
|---|---|---|
| 401 | `unauthorized` | 로그인·키 없음, 틀린 키, 폐기된 키 |
| 403 | `forbidden` | 허용 이메일이 아님, 챗봇 키가 아님 |
| 404 | `not_found` | 대화·질문이 없거나 다른 사람 것 |
| 409 | `busy` | 그 대화가 앞 질문에 답하는 중 |
| 422 | `empty_question` | 질문이 비었거나 1000자 넘음 |
| 500 | `server_error` | 그 밖 |

같은 `client_msg_id`가 다시 오면: 저장된 답이 있으면 그 답을 같은 스트림 모양으로 다시 보내고(`reason: explicit`), 아직 답하는 중이면 409, 답 없이 끝났으면 그 질문에 다시 답한다.

## 모델에 보내는 기록

대화의 최근 12개 메시지의 글만 보낸다(도구 호출 결과는 빼고). 대화가 길어져도 매번 보내는 양이 늘지 않는다.
