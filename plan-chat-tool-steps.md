# 플랜 — chat.ai 도구 실행 과정 접기

## 목표
- 답을 찾는 동안 도구 호출(get_item_detail 등)이 입력 JSON과 함께 하나씩 펼쳐져 화면을 덮던 것을, 기본은 접힌 진행 표시 한 줄로 바꾸고 누르면 펼쳐 보이게 한다(사용자 요청 2026-12-20, 휴대폰 화면 캡처).

## 방법
- `chat/app/page.tsx`: 메시지 parts에서 연달아 나온 도구 호출을 한 묶음으로 모은다(`groupParts`). 글은 그대로 보여 준다.
- `chat/app/components/tool-steps.tsx`: 묶음 하나를 `<details>` 하나로. 접힌 줄은 답을 받는 중이고 묶음이 맨 끝이면 "자료 찾는 중 · N번 조회함"(Bootstrap spinner), 아니면 "자료 N번 조회함 · M번 실패". 펼치면 호출마다 다시 `<details>`(이름 · 완료/실패/실행 중), 그 안에 입력 JSON과 결과.
- 입력 JSON은 요약 줄에서 빼고 펼친 안쪽으로 옮긴다. 안쪽은 `overflow-wrap:anywhere`로 좁은 화면에서 옆으로 넘치지 않게.
- `globals.css`: summary 기본 삼각형 대신 글자 앞 꺾쇠(mask, 열리면 회전, prefers-reduced-motion이면 회전 애니메이션 없음).

## 범위 밖
- 도구 이름 한국어 표시, 1·2단계 파이프라인과 API 변경.
