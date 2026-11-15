# 체크리스트 — 퀘스트 2개 통합 공략

- [x] 단일 퀘스트 공략 계산을 함수로 분리(`quest_guide`) — 기존 공략 페이지 결과 그대로
- [x] `merge_quest_stops` 끼워 넣기 DP + 단위 테스트
- [x] `/quest/route?items=` 통합 공략 페이지 + 템플릿
- [x] `static/quest_cart.js` 담기 버튼·네비 개수·검색 추가/빼기, CLIENT_STATE_KEYS·로그아웃 정리
- [x] 퀘스트 상세 "공략 담기" 버튼, 네비 "퀘스트" 링크
- [x] 테스트 전체 통과(172개), 로컬 브라우저 확인(Playwright)
- [x] 커밋, NAS 배포(2026-11-15, f8a8c9a)
- [ ] 검색 결과 퀘스트 수주 위치 "[리스본]" 표시 — 커밋, NAS 배포
