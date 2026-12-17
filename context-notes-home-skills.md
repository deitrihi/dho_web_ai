# Context Notes — 첫 화면(/) 스킬 적용

## 대상
- `/`는 `index()` → `templates/index.html`(최근 등록·수정 항목 카드 + 대분류별 카테고리 카드). 허용 계정만 보고, 그 밖은 `/public`으로 보낸다(gate_full_site).
- 공개 첫 화면(`public_index.html`)은 이번에 건드리지 않았다(사용자에게 같이 할지 묻기로).

## 결정
- 쪽 제목 h1이 없었다 → `visually-hidden` h1 "카테고리 목록"(탭 제목과 같은 말). 화면 모양은 그대로 두고 화면 읽기 프로그램의 제목 탐색만 고친다. (modern-web-guidance accessibility: 쪽마다 h1 하나)
- 링크 묶음을 `div.row > div.col`에서 `ul.list-unstyled.row > li.col`로. 보이는 배치는 같고, 화면 읽기 프로그램이 개수를 먼저 알려 준다. (accessibility: Lists)
- 최근 항목: `text-truncate` + `title`로 "이름 - 분류 - 날짜" 한 줄을 잘라 보이던 것을 두 줄(이름 / 분류 · 날짜)로. `title`은 키보드·터치로 볼 수 없어 뺐고, 이름은 자르지 않고 어절 단위로 줄바꿈(`.home-name`: keep-all, break-word, text-wrap: pretty). 날짜는 `<time datetime>`. 날짜 계산(`strftime('%Y-%m-%d')`)은 바꾸지 않았다. (single-line-overflow: title에만 기대지 말 것 / form-factor-adaptation: 본문 pretty, 잘림 금지)
- `.hover-bg`: hover에만 있던 배경을 `:focus-visible`에도. 초점 테두리는 브라우저 기본을 그대로 쓴다. (accessibility: Focus indicators, 기본 초점 표시 우선)
- 개수 배지: `1532` → `1,532`(사이트 다른 곳의 `'{:,}'.format`과 같게), `tabular-nums`로 자릿수 정렬, 화면 읽기용 "개"를 숨김 글자로. (unslop 숫자 표기)
- 문구: "최근 업데이트된 문서" → "최근 등록·수정한 항목". 목록은 웹앱에서 등록·수정한 항목(updated_at 있는 것, context-notes-recent-items.md)이고 사이트는 다른 곳에서 "항목"이라 부른다. 다른 문구(대분류·카테고리 이름)는 원본 사이트 값이라 그대로.
- 점검했지만 넣지 않은 것: content-visibility(카드 7개·링크 약 80개라 렌더 부담이 작다), 스킵 링크·사이드바 `<nav>`·폰트 로딩(base.html 공통 레이아웃이라 이번 범위 밖, 보고에만 적음).
- 기준 시세 계산기(`_rate_calc.html`, 왼쪽 메뉴 버튼)는 base.html에 있어 손대지 않았다.

## 미리보기
- /mnt/project-files/previews/home-skills/build.py: Flask만 띄워(DB 없음) 예시 데이터로 전(before/ = main의 index.html·style.css)·후를 렌더해 index.html로 묶는다.
