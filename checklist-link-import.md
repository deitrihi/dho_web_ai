# Checklist — 링크로 항목 등록

- [x] `dho_webapp.py`: `_save_item()` — attrs의 links/images를 옵션으로 반영 (기존 호출부 영향 없음 확인)
- [x] `dho_webapp.py`: 원본 fetch 헬퍼 추가 (scraper.py와 동일한 User-Agent/timeout 패턴)
- [x] `dho_webapp.py`: `/import` 라우트 (GET 폼 + POST 처리: URL 파싱 → 카테고리 검증 → 중복 확인 → fetch → parse → save → rebuild → redirect)
- [x] `templates/item_import.html` 작성
- [x] `templates/base.html` nav에 "링크로 등록" 버튼 추가
- [x] 로컬 실행 후 실제 URL로 등록 테스트 (신규 item_id) → 상세 페이지 정상 표시 확인
      — `ship/4054153`(개조 유송형 대만선)으로 실제 미등록 항목을 검증. Docker postgres +
      webapp(테스트 포트 5051)로 fetch→parse→save→rebuild_derived_tables()→상세 페이지
      렌더링까지 전체 흐름 확인. attrs 5건/tables 6건/links 1건 정상 저장,
      `item_backlinks`에도 반영됨(파생 테이블 재생성 확인)
- [x] 이미 존재하는 item_id로 재시도 → 덮어쓰지 않고 안내되는지 확인 (alert-info 정상 출력)
- [x] 잘못된 URL/알 수 없는 카테고리 입력 시 에러 메시지 확인 (alert-danger 정상 출력)
- [x] `python -m py_compile dho_webapp.py build_structured_db.py` 통과
- [x] CHANGELOG.md `[미커밋]`에 변경 항목 추가
- [x] 세션 로그 (`claude_logs/`, Obsidian) 기록
