# 맥락 메모: chat.ai 도구 실행 과정 접기

- 1단계(gpt-5-mini)의 글은 `chat/lib/chat-pipeline.ts`에서 걸러져 화면에 안 나온다. 그래서 답 글은 도구 호출이 모두 끝난 뒤 2단계에서만 나오고, "도구 묶음이 메시지 맨 끝"이면 아직 답을 찾는 중이라고 볼 수 있다.
- 진행 중 판단은 `busy && 마지막 메시지 && 마지막 묶음`. 요청이 끊겨 state가 input-available로 남아도 busy가 아니면 돌지 않는다.
- `<details>`는 React가 open을 건드리지 않는 비제어 요소라, 스트리밍 중 다시 그려도 사용자가 펼친 상태가 유지된다(묶음 key는 첫 part의 index).
- 이 환경에서는 Chromium을 받을 수 없어(다운로드 차단) 브라우저로 화면을 직접 찍어 보지 못했다. 미리보기는 컴포넌트를 react-dom/server로 렌더링한 HTML.
