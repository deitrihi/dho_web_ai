# Checklist — 저장 파이프라인 비동기 자동화

- [x] `build_embeddings.py`: 증분 방식으로 리팩터링 (`items_search` vs 기존
      `item_embeddings.embedded_text` 비교, 변경분만 재임베딩, 사라진 항목 삭제) +
      `--full` 플래그로 기존 전체 재생성 동작 유지
- [x] `dho_webapp.py`: advisory lock 상수 + `run_pipeline_async(category)` 작성
      (파생 테이블 8종 → build_embeddings → build_wikijs_pages --categories → build_wiki_chunks,
      백그라운드 스레드, 실패는 app.logger.error)
- [x] `dho_webapp.py`: `item_new`/`item_edit`/`item_import` 세 곳 모두
      `rebuild_derived_tables()` 동기 호출 → `run_pipeline_async()` 비동기 호출로 교체
- [x] `docker-compose.yml`: webapp 서비스에 `WIKI_DATABASE_URL`/`WIKIJS_URL` 컨테이너
      네트워크 주소 추가
- [x] `Dockerfile`: build_wikijs_pages.py/build_wiki_chunks.py COPY 추가, 주석 갱신
- [x] `README.md`: 데이터 파이프라인 절 갱신 (동기/비동기 구분, 임베딩/Wiki.js 자동화 반영)
- [x] `python -m py_compile dho_webapp.py build_embeddings.py`
- [x] 로컬 Docker(webapp 이미지 재빌드+재기동)로 실제 저장 테스트: 저장 응답이
      ~0.1초로 즉시 반환됨(기존 ~12초 동기 대기 사라짐) 확인
- [x] 저장 4건(그중 2건은 거의 동시)을 실행해 advisory lock 직렬화 확인 — 전부 에러 없이
      순서대로 처리됨, `item_embeddings`/`items_search`/Wiki.js 페이지까지 전부 반영 확인
      (테스트 항목은 검증 후 사용자 승인받아 정리함)
- [x] CHANGELOG.md `[미커밋]`에 변경 항목 추가
- [x] 세션 로그 (`claude_logs/`, Obsidian) 기록
