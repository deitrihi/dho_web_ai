# 체크리스트 — 퀘스트 공략 동선
- [x] `quest_route.py` 파서 + 단위 테스트(`test_quest_route.py`)
- [x] `build_refined_adventure.py` — `refined.quest_route` 적재, 로컬 적재 후 해석률 확인 (4,857건, 장소 다 풀린 퀘스트 4,410 / 단계 95.4%)
- [x] 지도 팝업 매크로 분리(생산 동선 화면 변화 없음 확인)
- [x] 웹앱 `/quest/<id>/route` — 정류지 좌표, 지도(실선·점선), 템플릿
- [x] 퀘스트 상세 "공략" 버튼
- [x] 로컬 검증 — 전체 퀘스트 렌더링 오류 0, 예시 퀘스트 화면 확인, 기존 테스트 — 5,052건 200·지도 2,633건, 생산 페이지 27개 전후 동일, Playwright 스크린샷 JS 오류 0, 테스트 153개 통과
- [x] 커밋 (Dockerfile에 quest_route.py 추가 포함)
- [x] NAS 배포 + 정제 재적재 — `./deploy.sh webapp` → NAS `build_refined_all.py`(동선 4,867건, 검색 33,663 / 역링크 531,491), 운영 curl 확인 200
