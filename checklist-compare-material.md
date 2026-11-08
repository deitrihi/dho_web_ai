# 비교 페이지 선박 재질 맞추기 체크리스트

- [x] `compare.py` — `parse_material_choices`, `group_materials`, `apply_material`
- [x] `test_compare.py` — 위 함수 테스트 (철→너도밤나무 예시, 같은 재질, 잘못된 입력)
- [x] `dho_webapp.py` — 재질 97종 로드, `/compare`에서 `materials` 적용
- [x] `templates/compare.html` — 선박별 재질 선택, 환산 칸 원래 값 표시
- [x] `static/compare.js` — 재질 변경 시 URL 갱신, 추가/빼기 때 `materials` 유지
- [x] 테스트 실행
- [x] 로컬 웹앱에서 251175(철) 등으로 확인
- [x] CHANGELOG, 세션 로그, 커밋
