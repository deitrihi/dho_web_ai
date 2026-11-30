# 체크리스트 — 목표 공략

- [x] `goal_guide.py` 선행 그래프·자동 선택·순서·요약 + 테스트(`test_goal_guide.py` 5개)
- [x] `/<category>/<id>/guide` 라우트, 항목 상세 '목표 공략' 버튼(따라갈 출처가 있을 때만)
- [x] `templates/goal_guide.html` 요약 + 체크 목록, '다른 방법' 선택 링크
- [x] `static/goal_guide.js` 체크 저장(계정 동기화)·선행/후행 전파·요약 다시 그리기·완료 숨기기·초기화
- [x] 로컬 가짜 데이터(Postgres)로 렌더링·체크 흐름·모바일 폭 확인
- [ ] 실데이터(NAS)에서 마카로니펭귄(`/pet/1537812/guide`)·권리서(`/consumable/3334099`)·퀘스트 17677 확인
- [ ] NAS 배포(`./deploy.sh webapp`)
