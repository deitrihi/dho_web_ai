# Plan — 전체 사이트 첫 화면(/)에 modern-web-guidance·unslop 적용

요청(2026-12-17): webapp 첫 페이지에 새로 추가한 스킬(modern-web-guidance, unslop)을 적용.
대상: 전체 기능 사이트 첫 화면 `/` (`templates/index.html`). 공개 첫 화면(`/public`, `public_index.html`)은 따로 물어본다.

1. 스킬 기준 점검: 제목 구조, 목록 마크업, 잘린 글자(`text-truncate` + `title`), 키보드 초점, 숫자·날짜 표기, 문구.
2. `templates/index.html` 마크업 정리(h1, ul/li, time, 숫자 쉼표), `static/style.css`의 `.hover-bg`에 키보드 초점 상태 추가.
3. `base.html`(모든 화면 공통)은 건드리지 않는다. 점검에서 나온 공통 레이아웃 항목은 보고에만 적는다.
4. 미리보기: 전후를 같은 샘플 데이터로 렌더해 나란히 보여 준다(저장소 밖 /mnt/project-files/previews/home-skills/).
