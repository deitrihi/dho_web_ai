# 첫 화면(/)에 modern-web-guidance·unslop 적용 (2026-12-17)

- 요청: 새로 추가한 스킬(modern-web-guidance, unslop)을 webapp 첫 페이지에 적용. 프론트 작업은 두 스킬을 항상 참고.
- 대상: 허용 계정이 여는 전체 사이트 `/`(templates/index.html). 공개 첫 화면 `/public`은 사용자에게 같이 할지 묻기로 하고 손대지 않음.
- 행동: modern-web-guidance에서 accessibility, single-line-overflow, defer-rendering-heavy-content, css-layout, form-factor-adaptation을 읽고 점검. index.html 마크업(h1, ul/li, time, 숫자 쉼표, 잘림 제거)과 style.css(.hover-bg 초점, .tabular-nums, .home-name) 수정. 문구는 카드 제목 하나만 바꿈.
- 결정과 이유: context-notes-home-skills.md.
- 확인: DB 없는 단위 테스트 156개 통과(1개 건너뜀). 첫 화면은 예시 데이터로 렌더해 1400px·420px·키보드 초점 스크린샷 확인. 운영 DB로는 렌더하지 못함.
- 미해결: base.html 공통 항목(스킵 링크, 왼쪽 메뉴를 `<nav>`로, 웹 글꼴 로딩)은 모든 화면에 영향이 있어 사용자 결정 대기. 공개 첫 화면 적용 여부도 대기.
