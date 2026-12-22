# 공개 사이트 휴대폰 화면 맥락 노트

- 공개 화면은 `body.public-theme`(밤바다 테마)라서 새 규칙은 모두 `.public-theme` 아래에 둔다. 전체 기능 사이트는 그대로.
  예외: `templates/ship_build.html`의 표 세로 돌리기는 페이지 `<style>`에 있어 전체 기능 사이트의 선박 빌드에도 md 미만에서 적용된다.
- 위 메뉴를 접으면 메뉴 안의 "비교" 개수 배지는 메뉴를 열어야 보인다.
- 스크롤을 문서로 옮겨도 `static/plan.js`의 `scrollerOf`는 `document.scrollingElement`로 돌아가므로 괜찮다.
- 표 세로 돌리기: `thead/tbody/tr`을 `display:contents`로 풀고 `table`을 `grid-auto-flow:column` 그리드(12행)로.
  `d-none` 줄(상한·너도밤나무)은 `display:none !important`라 계속 숨는다. 재질 선택칸의 인라인 `min-width:12rem`은 `!important`로 덮는다.
- 실제 브라우저로 그려 보지 못했다(이 환경은 브라우저 설치 불가). 수치는 CSS에서 계산한 값.
- 2026-12-22: 스크롤을 문서로 옮기며 `.shell-main`의 overflow를 풀자 flex 자식의 최소 너비가 표 너비가 되어 비교·생산·선박 빌드가 통째로 옆으로 넘쳤다.
  `min-width:0`으로 막는다. 이 줄을 지우면 `.table-responsive`가 듣지 않는다.
- 2026-12-22: 선박 그레이드 선택칸 두 개는 md 미만에서 한 줄에 하나씩 놓는다(공개·전체 기능 공통).
- 2026-12-22: 위 메뉴를 메뉴 버튼으로 접던 방식을 없애고, 전체 기능 사이트처럼 lg 미만에서 아이콘만 늘 보이게 했다(사용자 요청).
  360px에서 아이콘이 두 줄이라 메뉴 높이는 58px에서 128px로 늘었다. "비교" 개수 배지는 이제 바로 보인다.
