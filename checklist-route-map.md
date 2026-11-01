# 체크리스트 — 동선 한눈에 보기
- [x] `build_sea_distances.py` — 쌍별 바다 경로(줄인 폴리라인) `sea_paths.json`, 배경 `static/worldmap_route.png`
- [x] 웹앱 — 경로 로드, `plan_route` 결과에 지도 데이터(구간 선·정류지·viewBox·순환 타일)
- [x] `_produce_macros.html` — 동선 위 SVG 지도
- [x] Dockerfile에 `sea_paths.json`
- [x] 로컬 검증(10672 사용자 URL, 유럽↔카리브 순환, 생산 담기 인도까지, 좌표 없는 정류지), 전체 렌더링 실패 0·동선 변화 0, 단위 테스트, 브라우저 스크린샷
- [x] 커밋
- [x] NAS 배포 + 실사이트 확인 — 생산 담기 예시 지도(선 9·점 9, viewBox 로컬과 동일), worldmap_route.png 200
