# 체크리스트 — 저장 목록에 선박 빌드·목표 공략 추가

- [x] `dho_webapp.py` SAVE_KINDS에 목표 공략·한눈에 보기, 출발 도시 고정
- [x] `templates/goal_route.html` 재계산 폼이 저장 항목(saved=)을 유지
- [x] `dho_webapp.py` saved_list에 내 선박 빌드 섞기, `templates/saved_list.html`
- [x] 테스트(test_saved에 목표 공략·선박 빌드) — DB 필요, 클라우드는 DB 없는 테스트만
- [x] 미리보기

- 클라우드: DB 없는 테스트 135개 통과, 저장 목록 SQL은 임시 표로 확인. test_saved는 items_core가 없어 못 돌림 — 실제 DB에서 확인 필요.
