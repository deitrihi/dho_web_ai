# 공개 페이지 밤바다 테마 결정 기록

- 2026-12-16 사용자가 시안 셋 중 "C 밤바다"를 골랐다. A(항해 일지)·B(열대 항구)는 쓰지 않는다.
- 적용 범위는 공개 화면(/public)만. `public` 변수가 참일 때 base.html이 `data-bs-theme="dark"`와 `body.public-theme`를 붙인다. 전체 기능 사이트는 Spacelab 밝은 테마 그대로다.
- 모든 규칙을 `body.public-theme` 아래에 둔다. 공개 화면에 새 화면이 생겨도 Bootstrap 다크 모드 변수로 대부분 맞고, 어긋나면 이 파일에 덧붙인다.
- Spacelab은 버튼과 상단 막대에 그라데이션 배경 이미지를 쓴다. 공개 화면에서는 `background-image:none`으로 꺼야 색이 보인다.
- `.table-light`, `.text-bg-light`, 비활성·읽기 전용 입력칸은 다크 모드에서도 밝게 남아서 따로 어둡게 바꿨다.
- 배너 그림(달·별·섬·배·파도·갈매기)과 기능 아이콘은 직접 그린 SVG다. 게임 로고·그림·상표는 쓰지 않는다.
- 제목 글꼴은 Google Fonts의 Jua(공개 화면만). 본문은 기존 Noto Sans KR. 처음엔 Black Han Sans였지만 사용자가 잘 안 읽힌다고 해서(12-16) Jua·Do Hyeon·Gothic A1 800·Noto Sans KR 800을 비교해 게임 느낌이 남고 획이 얇은 Jua로 바꿨다.
- 기능 카드 링크와 설명 문구는 원래 첫 화면 그대로다(test_public·test_sea_survey가 보는 href 유지).
- 움직임 줄이기 설정이면 배너 애니메이션을 끈다. 700px 이하에서는 그림을 배너 아래쪽으로 내린다.
- 2026-12-22 글자 대비: 산호색·초록·하늘색·회색 바탕의 글자는 흰색이 아니라 짙은 남색(#06263a)이다. 바탕색은 그대로 둔다.
  빨간 글자는 밝은 빨강(#ff8a80). 선박 빌드 증감 색은 `--diff-up`·`--diff-down`이고 전체 기능 사이트는 원래 색(대체값)을 쓴다.
- 2026-12-28 설정에서 고르면 전체 기능 사이트에도 밤바다를 쓴다. 공개 화면에만 맞는 규칙은 `body.public-site`로 갈랐다(context-notes-display-settings.md).
