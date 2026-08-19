# /import 숨은 탭 데이터 수집

## 요청
- 사용자가 `equippedEffect/795005` 링크를 주며 "장비품 탭 8개 안에 목록이 있다"고
  알려줌 — `/import`가 이 탭 데이터를 놓치고 있는지 확인, 확인 결과 실제로 활성 탭
  1개만 가져오고 나머지 7개는 빠뜨리는 걸 확인.

## 행동
- 원인 확인: 서버 렌더 HTML엔 활성 탭 표 1개뿐이고, 나머지는 JS로 탭 클릭해야 채워짐.
  기존 전체 크롤링 파이프라인엔 이미 `scrape_hidden_tabs.py`(Playwright)로 해결책이
  있었지만 `/import`는 이걸 안 씀.
- Docker 이미지 크기(Chromium 추가로 커짐)/등록 속도 트레이드오프를 짚고 사용자에게
  확인 → "Playwright 추가(완전 해결)" 선택받음.
- 처음엔 `scrape_hidden_tabs.crawl_one()`을 그대로 재사용하려 했으나, 실제
  `equippedEffect/795005`로 테스트하니 8탭을 다 클릭해도 최종 새 표가 1개뿐인 버그를
  발견. 원인: `crawl_one`이 표를 라벨+헤더로만 중복 판정하는데, 이 카테고리는 8탭이
  전부 같은 라벨("장비품")·같은 헤더고 행(장비 목록)만 달라서 두 번째 탭부터 전부
  "이미 본 표"로 오판해 버려짐.
- `_merge_hidden_tabs()`를 새로 작성 — 탭 클릭 루프는 같은 로직 재사용하되, 중복
  판정에 rows까지 포함시키고 새로 찾은 표 라벨에 탭 이름을 붙임(예: "장비품 (곤봉
  지팡이)")으로 겹침 문제를 해결.
- `requirements.txt`에 `playwright==1.61.0`, `Dockerfile`에 `playwright install
  --with-deps chromium` + `scrape_hidden_tabs.py` COPY 추가.
- 검증: `docker compose build webapp`로 Chromium 포함 이미지 빌드 성공(1.91GB),
  `docker exec`로 실행 중인 컨테이너 안에서 Chromium이 실제로 페이지를 여는 것 확인.
  `_merge_hidden_tabs`를 실제 페이지에 직접 호출해서 8개 탭 전부(1/1/18/9/23/1/16/6행)
  정확히 캡처됨을 확인, `_save_item`으로 실제 저장까지 검증 후 테스트 데이터 정리.

## 결정
- `crawl_one()` 재사용 대신 자체 병합 로직 새로 작성(이유는 위 버그).
- 새로 찾은 표는 라벨에 탭 이름을 붙여서 저장/렌더링에서 구분 가능하게 함.
- Playwright 실행 자체가 실패하면 등록을 막고 에러 메시지 표시(부분 데이터로 조용히
  저장하지 않음).

## 해결 / 미해결
- 해결: `/import`의 숨은 탭 데이터 누락 문제 해결 및 실제 검증 완료.
- 미해결(별도 이슈로 기록): 이번에 발견한 `crawl_one()`의 중복 판정 버그는 전체
  크롤링 파이프라인(`scrape_hidden_tabs.py run`)에도 같은 영향이 있을 수 있음 —
  이미 크롤링된 equippedEffect류 데이터가 일부 탭만 반영됐을 가능성이 있음. 이번
  작업 범위 밖이라 `scrape_hidden_tabs.py` 자체는 손대지 않았고, 사용자에게 별도로
  알림.
