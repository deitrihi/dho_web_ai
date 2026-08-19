# Checklist — /import에 숨은 탭 데이터 수집 추가

- [x] `requirements.txt`에 `playwright==1.61.0` 추가
- [x] `Dockerfile`: `playwright install --with-deps chromium` 단계 + `scrape_hidden_tabs.py` COPY 추가
- [x] `dho_webapp.py`: 상단에 `import scrape_hidden_tabs`, `from playwright.sync_api import sync_playwright`, `import time`
- [x] `dho_webapp.py`: `_merge_hidden_tabs(url, detail)` 헬퍼 작성
      — 처음엔 `scrape_hidden_tabs.crawl_one()` 재사용을 시도했으나, 그 함수의 라벨+헤더
      기준 중복 제거가 equippedEffect처럼 탭마다 라벨/헤더가 동일한 카테고리에서 실측
      결과 8탭 중 1개만 남기고 다 버리는 걸 발견 — rows까지 포함한 자체 중복 판정 +
      탭 이름을 라벨에 붙이는 방식으로 새로 작성(탭 클릭 루프 자체는 동일 로직 재사용)
- [x] `/import` POST 처리에 `INACTIVE_MARKER in resp.text` 감지 → 병합 호출 연결, 실패 시 에러 메시지
- [x] `python -m py_compile dho_webapp.py`
- [x] 로컬 Docker로 실제 검증
      — `docker compose build webapp`로 Chromium 설치까지 포함해 이미지 빌드 성공(1.91GB),
      `docker exec`로 실행 중인 컨테이너 안에서 Chromium이 실제로 뜨고 페이지 탐색까지
      되는 것 확인. `_merge_hidden_tabs`를 `equippedEffect/795005`에 직접 호출해서 8개
      탭 전부(1/1/18/9/23/1/16/6행) 정확히 캡처됨을 확인, `_save_item`으로 실제 저장
      경로까지 검증(라벨 겹침 없이 8개 표 전부 raw_tables에 정상 저장 → 정리함)
- [x] CHANGELOG.md `[미커밋]`에 변경 항목 추가
- [x] 세션 로그 (`claude_logs/`, Obsidian) 기록
