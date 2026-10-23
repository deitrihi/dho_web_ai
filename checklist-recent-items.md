# Checklist — 홈 화면 최근 업데이트 문서

- [x] `dho_webapp.py`에 `get_recent_items(db, limit=20)` 추가
- [x] `index()` 라우트에서 `recent_items` 템플릿 변수로 전달
- [x] `templates/index.html`에 카테고리 카드 위 "최근 업데이트" 섹션 추가
- [x] `recent_items`가 비어있을 때 섹션 숨김 처리
- [x] `python -m py_compile dho_webapp.py`로 문법 확인
- [x] CHANGELOG.md `[미커밋]`에 항목 추가
