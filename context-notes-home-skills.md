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

## 공개 첫 화면(/public) — 12-17 사용자가 "공개도 적용"

- 이미 h1이 있어서 제목은 그대로. 기능 카드 7개를 `<ul role="list">`/`<li>`로 바꿨다. `list-style:none`·grid를 쓰면 Safari가 목록 의미를 지우므로 role="list"를 단다(modern-web-guidance accessibility). 같은 이유로 전체 사이트 첫 화면 목록 2개에도 달았다.
- 카드 강조(테두리·그림자)를 `:hover`뿐 아니라 `:focus-visible`에도 준다. 초점 테두리는 브라우저 기본. 위로 2px 들뜨는 움직임은 `prefers-reduced-motion: no-preference`일 때만.
- 소개 글과 카드 설명이 좁은 칸에서 "선/박은", "구/매"처럼 낱말 중간에서 끊겨서 `word-break:keep-all`, `overflow-wrap:break-word`, `text-wrap:pretty`를 줬다. 제목에는 `text-wrap:balance`.
- 문구(unslop): 소개 "퀘스트 동선, 생산 재료, 선박 강화까지. 출항 전에 필요한 계산을 여기서 끝내세요." → "퀘스트 동선, 생산 재료, 선박 강화 결과를 출항 전에 계산합니다." (조각 문장과 광고투 명령을 평서문으로, 사실은 그대로). 목표 공략 설명에서 군더더기 "한눈에"를 뺐다. 기능 이름·링크·다른 설명은 그대로.
- 글자 대비는 확인만(설명 글 #93b2c8은 카드 배경에서 5.6:1 이상).
- test_public·test_sea_survey는 DB가 있어야 돌아서 못 돌렸다. 링크(url_for) 목록은 main과 같음을 확인했다.
