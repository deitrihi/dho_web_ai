# Checklist — 레시피 "생산" 페이지

- [x] `templates/item.html` 레시피 헤더에 "생산" 버튼
- [x] `dho_webapp.py` 재료 재귀 전개(`build_produce_tree`) + 구매 목록 집계
- [x] `dho_webapp.py` 구입처 조회 + 도시 좌표 + 동선 탐욕법
- [x] `/recipe/<id>/produce` 라우트 + `templates/produce.html`
- [x] 로컬 SQLite로 recipe/28375(기능성 돛줄) 렌더링 검증 — 로프 전개/구매 전환, 동선
- [x] 전체 레시피 일괄 실행해 예외 없는지 확인 (3,045건 × 2 입력, 실패 0)
- [x] `python -m py_compile dho_webapp.py`
- [x] CHANGELOG.md `[미커밋]` 항목
- [x] 커밋 (d3e3ed0)
- [x] NAS 배포 + 실사이트 확인 — 28375 시나리오 3종 로컬과 동일, 1128936/10618/11003 200
