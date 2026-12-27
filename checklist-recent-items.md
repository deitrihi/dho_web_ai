# Checklist — 홈 화면 최근 업데이트 문서

- [x] `dho_webapp.py`에 `get_recent_items(db, limit=20)` 추가
- [x] `index()` 라우트에서 `recent_items` 템플릿 변수로 전달
- [x] `templates/index.html`에 카테고리 카드 위 "최근 업데이트" 섹션 추가
- [x] `recent_items`가 비어있을 때 섹션 숨김 처리
- [x] `python -m py_compile dho_webapp.py`로 문법 확인
- [x] CHANGELOG.md `[미커밋]`에 항목 추가

## 2026-12-24 수정 시각 기록
- [x] 실패하는 테스트 작성(`test_paste_item.test_edit_records_time`)
- [x] 수정 화면 저장 때 `updated_at` 기록
- [x] 안내 판단을 `raw_updated_at`으로 변경
- [x] 가상 데이터 DB에서 전체 테스트, main과 실패 목록 비교
- [x] 병합, 배포(사용자가 2026-12-24 승인)
- [ ] 배포 전에 수정한 항목의 시각 채우기(사용자 결정)
- [ ] 운영 첫 화면 확인
