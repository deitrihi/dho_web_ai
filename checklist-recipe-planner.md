# Checklist — 레시피 계획 섹션

- [x] `dho_webapp.py`에 `parse_recipe_materials()`/`parse_recipe_yield()` 추가
- [x] `item_detail()`에서 recipe의 "필요" 표 row에 `recipe_plan` 부착
- [x] `templates/item.html`에 "계획" 섹션 + 제작 횟수 입력 + 계산 JS 추가
- [x] 전체 recipe 3,045건 "재료" 행 파싱 검증 (수량 없는 14건 처리 확인)
- [x] recipe/1128936 렌더링 + 입력값 변경 시 계산 결과를 브라우저(Playwright)로 확인
- [x] `python -m py_compile dho_webapp.py`
- [x] CHANGELOG.md `[미커밋]` 항목 추가

## 추가 — 창고 수량
- [x] 창고 수량 입력 + 최대 제작 횟수 계산, 제작 횟수 자동 채움
- [x] 재료 표 열 이름 "구매 수량"으로 변경
- [x] 창고 초과/수량 미상 재료 안내 문구
- [x] 로컬 렌더링 + Playwright 확인 (1128936 창고 3000 → 14회, 938/980/938)
- [x] NAS 배포 — 실사이트 창고 3000 → 14회, 938/980/938 확인
