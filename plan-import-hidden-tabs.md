# Plan — /import에 숨은 탭 데이터 수집 추가

## 배경

`equippedEffect/795005` 같은 페이지는 탭(예: 검/곤봉/지팡이/도구/머리/몸/팔/다리/장신구)
버튼 뒤에 각각 다른 표가 숨어 있고, 서버가 내려주는 원본 HTML엔 현재 활성 탭 하나의
표만 들어있다. 전체 크롤링 파이프라인은 이미 `scrape_hidden_tabs.py`(Playwright로 탭을
실제로 클릭)로 이 문제를 해결했지만(33,496건 중 약 3,365건 영향), `/import`(링크로
등록)는 단순 `requests.get`이라 이 문제를 그대로 갖고 있었다 — 활성 탭 1개만 등록되고
나머지는 누락됨.

## 목표

`/import`가 숨은 탭 마커를 감지하면 Playwright로 나머지 탭을 클릭해서 표/속성을 마저
모으고 합친 뒤 저장한다. `scrape_hidden_tabs.py`의 로직(`INACTIVE_MARKER`, `crawl_one`)을
그대로 재사용 — 새로 만들지 않는다.

## 설계 결정 (사용자 확인 완료)

- Playwright를 `/import`에 추가하기로 결정(대안: 경고만 표시하고 사후 수동 처리 —
  기각). Docker 이미지가 커지고(Chromium) 숨은 탭이 있는 항목은 등록에 수 초 더
  걸리는 트레이드오프를 감수.
- `scrape_hidden_tabs.crawl_one()`을 그대로 import해서 재사용 — 탭 클릭 로직 중복
  작성 안 함. `requests.get`으로 받은 기본(활성) 탭 데이터를 signature set으로 미리
  채워 넣어서, `crawl_one`이 이미 있는 표/속성은 다시 안 넣고 새로 발견되는 것만
  반환하게 함(기존 스크립트가 이미 이 방식으로 동작).
- 감지 조건: `scrape_hidden_tabs.INACTIVE_MARKER in html`(기존 파이프라인과 동일 기준).
- 병합된 새 표/속성은 기존 항목들 뒤에 이어지는 position을 부여(렌더링 순서가 기존
  탭 다음에 나머지 탭들이 오도록).
- Playwright 실행 자체가 실패하면(브라우저 미설치 등) 등록을 막고 에러 메시지 표시 —
  부분 데이터로 조용히 저장하지 않음(사용자가 "완전 해결"을 선택했으므로 실패를
  숨기지 않는 쪽이 맞다고 판단).
- 숨은 탭이 없는 일반 페이지는 지금처럼 `requests.get` 한 번으로 빠르게 끝남 — 영향 없음.

## 영향 범위

- `requirements.txt`: `playwright` 추가
- `Dockerfile`: playwright 브라우저(Chromium) 설치 단계 추가, `scrape_hidden_tabs.py`
  이미지에 COPY 추가
- `dho_webapp.py`: `/import`에 숨은 탭 감지 + Playwright 병합 로직 추가
