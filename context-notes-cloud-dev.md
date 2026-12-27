# 컨텍스트 노트 — 클라우드 개발 환경

## 2026-12-22
- 사용자 결정: 실제 DB나 덤프를 쓰지 않고 상황에 맞는 가상 데이터로 테스트한다.
- 컨테이너에는 Docker 데몬이 없어 docker compose 대신 설치된 PostgreSQL 16을 5439 포트에 직접 띄운다. pgvector는 Ubuntu 패키지(0.6.0)라 운영 이미지와 버전이 다르다.
- 설치 스크립트는 `DATABASE_URL` 환경변수를 읽지 않는다. DB를 매번 지우고 새로 만들기 때문에 다른 DB를 건드리지 않게 하려는 것이다.
- 가상 항목은 원본 표 형식을 흉내 내지 않고 정제 테이블에 바로 넣는다. `build_refined_all.py`를 다시 돌리거나 웹앱에서 항목을 저장하면 정제 테이블이 다시 만들어져 가상 항목이 사라지므로, 그때는 설치 스크립트를 다시 돌린다.
- 해역 이름만은 원본 계층에 넣는다. 해역조사 CSV의 해역이 없으면 `build_refined_all.py`가 실패한다.
- jsdelivr CDN이 막혀 있어 같은 버전을 npm에서 받아 캡처할 때 대신 준다.
- `dho_webapp`을 쓰는 테스트 17개 파일 중 7개 통과(일부 건너뜀): auth, goal_route, quest_route, ship_builds, ship_list, user_settings, webapp_comments.
- 항목이 없거나 실제 item_id를 쓰는 탓에 실패: api, completions, game_accounts, public, quest_list, refined_source, saved, sea_survey, search, sell_prices.
