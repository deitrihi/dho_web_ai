# Context Notes — 링크로 항목 등록

## 2026-08-19

- 사용자 요청: DB 최신화 논의 중, 수정 추적은 나중으로 미루고 "추가"만 우선 처리하기로
  결정. webapp에 링크 입력 → 등록 버튼 형태로.
- 기존 구조 파악: webapp은 PostgreSQL만 보고 동작(`items_core`/`raw_attrs`/`raw_tables`),
  수동 항목 추가(`item_new`)가 이미 있고 저장 후 `rebuild_derived_tables()`로 8개
  파생 스크립트를 서브프로세스로 재실행하는 패턴이 있음 — 이 패턴을 그대로 재사용.
- `build_structured_db.py`의 `extract_detail()`/`parse_cell()`이 HTML 문자열만 받는 순수
  함수라 sqlite 캐시 없이도 즉석 fetch한 HTML에 바로 적용 가능하다는 걸 확인 — 별도
  파싱 로직을 새로 안 짜고 그대로 import해서 재사용하기로 결정.
- item_id 체계: 수동 추가는 900,000,000+ 합성 ID를 쓰지만, 링크 등록은 원본에 실존하는
  항목이라 원본 item_id를 그대로 써야 함 — `next_item_id()`는 안 씀.
- 이미 등록된 항목 재입력 시 덮어쓸지 여부: "수정은 범위 밖"이라는 사용자 지시에 따라
  덮어쓰지 않고 안내만 하기로 결정 (재차 fetch/저장 자체를 안 함).

## 검증 (구현 후)

- 사용자가 예시로 준 `ship/4054153`이 실제로 dho_cache.sqlite3/dho_structured.sqlite3/
  Postgres 어디에도 없는, 진짜 미등록 항목이었음 — 실제 add-only 시나리오를 그대로
  테스트할 수 있었음.
- Docker Desktop이 꺼져 있어서 사용자에게 전체 테스트 여부를 먼저 물어봄 → "Docker로
  전체 테스트" 선택받고 진행. Docker Desktop 기동 시 기존 dho-postgres/webapp/chat/wikijs
  컨테이너가 `restart: unless-stopped`로 자동 재기동되어 있었음(기존 로컬 개발 스택,
  postgres_data 볼륨에 33,496건 이미 마이그레이션 되어 있었음).
- 포트 5050은 이미 떠 있는 운영용 dho-webapp 컨테이너(구 코드)가 쓰고 있어서, 변경된
  코드를 테스트하려고 로컬 `python -c`로 Flask 앱을 5051 포트에 별도로 띄워서 검증함
  (운영 컨테이너는 건드리지 않음 — 새 코드 반영은 사용자가 나중에
  `docker compose up -d --build webapp`로 직접 배포).
- 검증 결과: fetch→parse(build_structured_db.extract_detail 재사용)→save→
  rebuild_derived_tables()(item_backlinks 등 8개 파생 스크립트)→상세 페이지 렌더링까지
  전체 파이프라인 정상 동작 확인. 이미 등록된 항목 재시도 시 안내만 뜨고 덮어쓰지 않는
  것, 잘못된 링크 입력 시 에러 메시지도 확인.
- 테스트로 등록한 `ship/4054153`은 실제 원본에 존재하는 진짜 항목이라 되돌리지 않고
  그대로 둠 (테스트 부산물이 아니라 기능이 의도한 정상적인 데이터 추가).
