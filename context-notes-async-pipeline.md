# Context Notes — 저장 파이프라인 비동기 자동화

## 2026-08-19

- 배경: 링크 등록 기능 구현 직후, 사용자가 "저장 시 어디까지 즉시 반영되냐"고 질문 →
  파생 테이블 8종은 동기, 임베딩/Wiki.js는 수동이라고 답함. 사용자가 이어서
  "items_core/raw_attrs/raw_tables만 즉시, 나머지(파생 테이블+임베딩+Wiki.js)는 전부
  비동기 자동"으로 바꾸고 싶다고 요청.
- 구현 전에 `build_embeddings.py`가 매번 전체 33,496건을 DROP 후 재생성(20~40분, API
  비용)하는 방식이라, 그대로 자동 트리거하면 저장할 때마다 비용이 쌓인다는 점을
  먼저 짚고 사용자에게 확인 — "증분 방식으로 스크립트 변경" 선택받음. Wiki.js 문서
  생성 범위는 "카테고리 전체 재실행"(간단한 쪽) 선택받음.
- 동시성: gunicorn이 워커 2개(Dockerfile `--workers 2`)로 뜨므로 in-process
  threading.Lock으론 워커 간 레이스를 못 막음 — Postgres advisory lock으로 결정.
- 컨테이너 내부에서 Wiki.js 스크립트를 자동 실행하려면 `WIKIJS_URL`/`WIKI_DATABASE_URL`이
  컨테이너 네트워크 주소를 가리켜야 함을 발견 — `.env`의 기존 값은 호스트에서 수동
  실행할 때 쓰는 값(localhost)이라 컨테이너 안에선 안 맞음. docker-compose.yml의
  webapp 서비스에 명시적으로 오버라이드 추가하기로 결정 (DATABASE_URL과 동일 패턴).

## 검증 (구현 후)

- 로컬 Docker에서 webapp 이미지를 새로 빌드/재기동해서 실제 컨테이너 네트워크 환경으로
  검증(호스트에서 직접 python 실행은 컨테이너 전용 WIKIJS_URL/WIKI_DATABASE_URL 오버라이드를
  못 테스트하므로).
- 저장 응답 속도: 기존 ~12초(동기 8종 파이프라인 대기) → 약 0.03~0.1초로 즉시 반환 확인.
- 저장 4건(2건은 거의 동시에 fire)을 넣어 advisory lock 직렬화 테스트 — 전부 에러 없이
  순서대로 처리됨. 최종적으로 4건 모두 `item_embeddings`/`items_search`/Wiki.js
  페이지(`wikidb.pages`)까지 반영된 것을 확인.
- 테스트 중 셸(Git Bash)에 한글을 직접 넘긴 curl 요청 3건이 인코딩이 깨져 저장됨(기존
  메모리에 있던 "셸 한글 인코딩 문제"와 동일 증상, 이번 기능의 버그 아님) — 이후 Python
  requests로 재시도해서 정상 확인. 깨진 3건 + 정상 테스트 1건(ship/900000000~900000003)은
  실사용 데이터가 아니라서 검증 후 사용자 승인받아 items_core/item_embeddings/
  items_search/wikidb.pages에서 전부 삭제함(auto mode가 raw DELETE를 기본 차단해서
  명시적으로 확인받았음).
- 결론: 동기 구간(items_core/raw_attrs/raw_tables 저장)과 비동기 구간(파생 테이블+임베딩+
  Wiki.js) 분리, advisory lock 직렬화 모두 설계대로 동작.
