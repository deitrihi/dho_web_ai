# Plan — 저장 파이프라인 비동기 자동화 (임베딩/Wiki.js 포함)

## 배경

지금은 항목 저장(`item_new`/`item_edit`/`item_import`) 시 `items_core`/`raw_attrs`/`raw_tables`
저장 직후 파생 테이블 8종(`rebuild_derived_tables()`)을 **동기**로 기다렸다가(~12초)
응답한다. `build_embeddings.py`(임베딩)와 `build_wikijs_pages.py`/`build_wiki_chunks.py`
(Wiki.js 문서)는 API 비용/시간 때문에 자동 목록에서 빠져 있어 수동 실행해야 했다.

## 목표

- `items_core`/`raw_attrs`/`raw_tables` 저장까지만 동기, 그 이후(파생 테이블 8종 +
  임베딩 + Wiki.js 문서 생성/청크 임베딩) 전부 백그라운드로 자동 진행.
- 저장 요청은 원본 저장이 끝나는 즉시 응답(리다이렉트)한다 — 뒷단이 몇 초~몇 분 걸려도
  사용자를 기다리게 하지 않는다.

## 설계 결정 (사용자 확인 완료)

- **임베딩 증분화**: `build_embeddings.py`는 지금 매번 전체 33,496건을 DROP 후
  재생성(20~40분, API 비용 $0.2~0.3) — 저장할 때마다 자동 트리거하기엔 부적합해서,
  `items_search`와 기존 `item_embeddings.embedded_text`를 비교해 **새 항목/텍스트가
  바뀐 항목만** 재임베딩하도록 증분 방식으로 바꾼다. 텍스트가 사라진 항목은
  `item_embeddings`에서도 삭제. 기존 "전체 재생성"은 `--full` 플래그로 남겨서 임베딩
  모델을 바꾸는 등 의도적 전체 재생성이 필요할 때 수동으로 쓸 수 있게 유지.
- **Wiki.js 문서 생성 범위**: 저장된 항목의 **카테고리 전체**로 `build_wikijs_pages.py
  --categories <category>` 재실행. 스크립트가 이미 콘텐츠 해시 비교로 안 바뀐 페이지는
  건너뛰므로 실제 Wiki.js 쓰기는 그 항목뿐 — 카테고리 내 나머지 항목은 DB 조회+해시
  비교(로컬, 빠름)만 거친다. 단일 항목 전용 옵션을 스크립트에 새로 추가하진 않는다
  (간단한 쪽 선택).
- **동시성 보호**: 저장 요청이 겹치면 백그라운드 파이프라인끼리 공유 파생 테이블
  (`items_search`/`item_embeddings` 등)을 동시에 건드릴 수 있어, Postgres advisory
  lock(`pg_advisory_lock`)으로 파이프라인 전체를 직렬화한다 — gunicorn이 여러 워커
  프로세스로 뜨므로 in-process 락(threading.Lock)만으론 워커 간 레이스를 못 막는다.
- **컨테이너 내부 접속 주소**: `build_wikijs_pages.py`/`build_wiki_chunks.py`를 webapp
  컨테이너 안에서 자동 실행하려면 `WIKIJS_URL`/`WIKI_DATABASE_URL`이 컨테이너 네트워크
  주소(`http://wikijs:3000`, `postgres:5432/wikidb`)를 가리켜야 한다 — `.env`의 기본값은
  호스트에서 수동 실행할 때 쓰는 값(`localhost:3001`, `localhost:5434`)이라 그대로 두면
  컨테이너 안에서 실패한다. `docker-compose.yml`의 `webapp` 서비스에 `DATABASE_URL`과
  같은 패턴으로 명시적으로 오버라이드해서 넣는다.
- **실패 처리**: 백그라운드라 HTTP 응답에 에러를 실어 보낼 수 없으므로 `app.logger.error`로
  남긴다(`docker compose logs webapp`/`docker logs dho-webapp`로 확인 가능) — 기존
  방식과 동일한 채널, 새 로그 파일은 안 만듦(과함).
- **한계(문서화만, 이번엔 안 고침)**: 백그라운드 스레드 실행 중 webapp 프로세스가
  재시작되면 그 파이프라인은 유실된다 — 개인용 로컬 도구 규모에서는 다음 저장 시
  자연히 재수렴되므로 영속 큐까지는 과함.

## 영향 범위

- `build_embeddings.py`: 증분 기본 동작 + `--full` 플래그로 리팩터링
- `dho_webapp.py`: `rebuild_derived_tables()`를 백그라운드 스레드 기반
  `run_pipeline_async(category)`로 교체(파생 테이블 8종 + 임베딩 + wikijs 문서 +
  wiki 청크, advisory lock으로 직렬화). `item_new`/`item_edit`/`item_import`
  세 호출부 모두 교체
- `docker-compose.yml`: `webapp` 서비스에 `WIKI_DATABASE_URL`/`WIKIJS_URL` 컨테이너
  네트워크 주소 추가
- `Dockerfile`: `build_wikijs_pages.py`/`build_wiki_chunks.py`를 이미지에 COPY 추가
- `README.md`: 자동 파이프라인 설명 갱신(8종 → 동기/비동기 분리 + 임베딩/Wiki.js 포함)
