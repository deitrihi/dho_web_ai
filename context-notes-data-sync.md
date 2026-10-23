# Context Notes — 원본 사이트 주기적 동기화

## 2026-09-10 | 문제 정의 및 turbo-stream 발견

사용자가 "기존 크롤링 데이터와 원본 사이트 차이가 커지고 있다, 별도 스케쥴 서버에서
주기적으로 확인/갱신하고 싶다"고 요청. 처음엔 "상세 페이지 3만여 건을 매번 다 받아
비교하는 수밖에 없다"고 답했음(ETag/Last-Modified 없음, sitemap/robots 없음 확인 후).

사용자가 `/db/quest/4056645` 상세 페이지에 "갱신 날짜"가 보인다고 알려줘서 재조사 →
그 페이지 원본 HTML에 "갱신 2026-08-21" 텍스트를 직접 확인. 그런데 상세 페이지 HTML 안
갱신일 텍스트만으로는 여전히 "상세 페이지를 열어야 한다"는 문제가 안 풀림 — 그래서
목록 페이지도 같이 까봤더니 목록 페이지 HTML 안에 React Router SSR 로더 데이터가 그대로
직렬화돼 있고, 거기 각 항목 레코드에 `updated_at`이 이미 포함돼 있는 걸 발견.

## turbo-stream 포맷 리버스엔지니어링 과정

1. `/db/quest` 목록 페이지 HTML 안에서 `updated_at` 텍스트 키가 딱 1번만 리터럴로
   등장하는데 날짜 패턴(`202X-XX-XX`)은 50개 나옴 — 문자열 키가 어딘가 중복 제거(dedup)
   되고 있다는 뜻으로 판단.
2. React Router 7 프로젝트라는 걸 이미 알고 있었음(`window.__reactRouterContext`,
   `unstable_enableNodeReadableStream` 등 HTML에서 확인) → single-fetch 아키텍처가
   `<route>.data` 엔드포인트를 지원할 가능성 추정 → `curl -I .../quest.data` 시도 →
   `X-Remix-Response: yes` 헤더로 확인됨. HTML 전체(360KB) 대신 데이터만(121KB) 받아짐.
3. `.data` 응답 바디가 통째로 유효한 JSON 배열이라는 걸 확인(`json.loads`로 바로 파싱
   성공). 배열 원소들을 인덱스로 까보니 `{"_K": V}` 형태의 객체가 반복적으로 등장 —
   `K`, `V` 둘 다 같은 배열의 인덱스이고, `K`를 resolve하면 필드명 문자열, `V`를
   resolve하면 필드값이 나옴을 실측으로 확인(`arr[7]="category"`, `arr[8]="quest"`
   식으로 대조).
4. `rows` 필드의 값이 `[1691, 1692, ...]`(정수 50개) — 이 정수들도 각각 인덱스라서
   `arr[1691]`을 resolve하면 `{entity, typed, rels}` 형태의 래퍼가 나오고, 그 안
   `entity`를 다시 resolve하면 최종적으로 `{id, category, name, info_type,
   description, updated_at, images}` 필드를 가진 실제 항목 레코드가 나옴을 확인.
   실측 예: `id=4056645, updated_at="2026-08-21 01:19:29"` — 사용자가 링크로 준
   상세 페이지의 "갱신 2026-08-21"과 정확히 일치.
5. 음수 값(`-7` 등)은 `undefined`류 센티널로 추정(일반 인덱스는 항상 0 이상이므로
   구분 가능) — 정확한 의미(undefined 전용인지 NaN/기타도 겹치는지)까지는 검증 안 함,
   구현 시 "음수면 리터럴로 취급하고 더 이상 resolve 안 함" 정도로만 처리해도 우리
   목적(`id`/`updated_at` 추출)엔 충분해 보임.
6. 페이지네이션: `?page=N` 파라미터가 실제로 동작(`total`/`page` 필드로 확인). 페이지
   크기를 늘리는 파라미터(`pageSize`/`limit`/`perPage`)는 다 시도해봤지만 전부 무시되고
   50건 고정 — 서버 쪽에서 강제하는 값으로 보임.

## 왜 이 방향이 맞다고 판단했나

- 상세 페이지 전수(33,496건) 대신 목록 `.data` 전수(카테고리당 `ceil(total/50)`페이지,
  합계 약 670건)로 충분 — 요청 수 약 50배 절감, 소요 시간도 7~9시간 → 10~15분으로 추정.
- 이미 `dho_webapp.py`의 `/import`(overwrite) + `backfill_hidden_tabs.py`가 "원본에서
  다시 받아 덮어쓰기 + 파생 테이블 재생성"을 검증된 형태로 갖고 있어서, 새로 만들 부분은
  "무엇을 갱신해야 하는지 찾는 로직"(diff 감지)뿐이라고 결론. 처음부터 크롤러+파서를
  새로 설계하는 것보다 기존 코드 재사용 폭이 훨씬 큼.

## 다음 세션에서 이어갈 때

- `plan-data-sync.md`의 "열린 질문" 3가지(스케쥴 서버-NAS 네트워크 접근, 신규/변경 확인
  스캔 통합 여부, 배치 후 전체 파이프라인 자동 트리거 방법)를 사용자와 확정한 뒤
  `sync_check.py` 구현 착수.
- turbo-stream resolver는 이번 조사에서 쓴 스크래치 코드를 정리해서 재사용 가능한 형태로
  옮기면 됨(스크래치 파일은 세션 임시 디렉터리에 있었고 커밋 안 됨 — 다시 구현 필요).

## 2026-09-10 | 사용자 확인 + 구현

3가지 열린 질문 전부 추천안대로 확정: HTTP 방식(내부 도커 네트워크), 스캔 주 2회 통합,
관리자 HTTP 엔드포인트로 전체 파이프라인 트리거. 이어서 사용자가 "NAS 서버의 docker에
등록되어야 한다"고 확인해줘서 — "별도 스케쥴 서버"가 별도 머신이 아니라 NAS
`docker-compose.yml`에 새 서비스를 추가하는 구조라는 걸 명확히 함. `docker-compose.yml`을
읽어보니 `webapp`이 이미 `http://wikijs:3000`처럼 컨테이너 이름으로 내부 네트워크 통신을
하고 있어서, `sync` 서비스도 `http://webapp:5050`으로 똑같이 접근하면 된다는 걸 확인 —
이러면 애초에 "외부 IP로 접근 가능한가"라는 질문 자체가 무의미해짐(같은 스택 안이므로
항상 가능).

### 구현하며 결정한 것들

- **cron 대신 파이썬 상시 루프**(`sync_scheduler.py`): 도커 컨테이너 안 시스템 cron은
  컨테이너의 환경변수(`WEBAPP_URL`/`ADMIN_TOKEN` 등)를 기본적으로 못 물려받는 게 흔한
  함정이라, `env` 파일을 따로 만들어 cron job에서 source하는 우회 대신 그냥 파이썬
  프로세스 하나가 10분마다 UTC 요일/시각을 체크하는 방식을 택함. 코드가 더 단순하고
  프로젝트의 기존 스크립트들과 스타일이 통일됨.
- **light_pipeline 임계값 30건**: 근거가 있는 값은 아니고, "diff가 평소엔 적을
  것"(원 요청 근거)이라는 전제 하에 적당히 보수적으로 잡은 기본값. 실사용하면서 너무
  자주 배치 모드로 빠지면(예: 매주 diff가 30건을 넘기면) 올리는 걸 고려.
- **`/admin/run-full-pipeline`가 `build_wikijs_pages.py --all`을 호출**: 전체 70개
  카테고리를 매번 스캔하는 게 느려 보이지만, 이 스크립트가 이미 `content_hash`
  비교로 변경 없는 페이지는 건너뛰는(skipped) 증분 구조라는 걸 코드에서 확인
  (`build_wikijs_pages.py:357-378`) — diff가 몇 건이든 `--all` 호출 비용은 대체로
  "33,496건 해시 비교" 수준이지 "33,496건 재생성"이 아님. `build_embeddings.py`도
  이미 기본이 증분(`items_search`와 `item_embeddings.embedded_text` 비교)이라 동일.
- **sync 서비스 이미지는 Postgres/Flask/Playwright를 안 담음** — `requirements-sync.txt`로
  `requests`/`beautifulsoup4`만 설치. sync 컨테이너는 원본 사이트와 webapp에만 HTTP로
  말하고 DB에 직접 안 붙는다는 설계(결정 0/1)를 이미지 크기로도 강제한 셈.

### 검증한 것 / 못 한 것

- `turbo_stream.py`를 저장된 quest.data 픽스처 + 실시간 tarotCard(22건, 1페이지)
  양쪽으로 검증 완료. `sync_check.py`의 diff 로직(bootstrap/무변경/변경 3가지 케이스)도
  실제 API 함수 호출로 스모크 테스트 완료 — 전부 기대대로 동작.
- `docker build -f Dockerfile.sync .`는 로컬 Docker Desktop이 꺼져 있어서 이번 세션엔
  못 돌려봄(`open //./pipe/dockerDesktopLinuxEngine: ...` 에러) — `docker compose config`
  문법 검증은 통과했고 Dockerfile 자체는 기존 webapp Dockerfile과 동일한 패턴(검증된
  `python:3.13-slim` 베이스)이라 빌드는 될 걸로 예상하지만, NAS 배포 전에 실제 빌드
  확인 필요.
- 70개 카테고리 전체 실스캔(약 670 요청, 10~15분)은 이번 세션에서 실행 안 함 — 개별
  카테고리(quest, tarotCard) 단위로만 검증. 전체 스캔은 실제 배포 후 첫 실행(bootstrap)
  때 자연히 검증됨.
- NAS 실배포, `/import`/`/admin/run-full-pipeline` 실제 반영 확인, 2026-08-20
  커넥션 고갈 사고 재발 여부 모니터링은 전부 미착수 — 다음 단계.

## 2026-09-10 | NAS 실배포 및 배포 중 발견한 버그 2건

사용자가 "NAS에 실 배포를 준비해줘"라고 요청. 기존 `deploy.sh`/`deploy.config`(SSH 키
인증, rsync 데몬 전송)가 이미 있어서 그대로 활용 — `deploy.sh`에 `sync` 타겟만 추가하고
바로 실배포 진행.

### 사고 1 — 로컬 `.env`가 NAS `.env`를 덮어씀

배포 전에 SSH로 NAS `.env`에 직접 `ADMIN_TOKEN`/`SYNC_WEEKDAYS`/`SYNC_HOUR`를 추가해뒀는데,
`deploy.sh`를 돌리고 나니 사라짐. 원인: `deploy.sh`의 `EXCLUDE_PATTERNS`에 `.env`가 없어서
tar 전송 때 로컬 `.env`(8/12일자, 새 변수 없음)가 그대로 원격을 덮어씀. 다행히 다른 값들
(POSTGRES_PASSWORD 등)은 로컬/NAS가 일치해서 webapp 자체는 안 깨짐(재기동 후 HTTP 200
확인) — ADMIN_TOKEN만 빈 값이 돼서 `/admin/run-full-pipeline`이 403으로 막힌 정도.
**교훈**: NAS `.env`를 SSH로 직접 고치는 건 다음 배포 때 사라지니 임시방편일 뿐 —
로컬 `.env`(배포 시 실제로 전송되는 파일)에 진짜로 추가해야 함. 로컬 `.env`에 제대로
추가한 뒤 재배포해서 해결.

### 사고 2 — `docker logs dho-sync`가 비어있음

배포 직후 로그를 확인했는데 `sync_scheduler.py`가 시작 시점에 찍어야 할 print()가 전혀
안 보임(컨테이너는 정상 실행 중인데도). 원인: 파이썬이 stdout이 터미널이 아니라 파이프로
리다이렉트될 때(도커 로그가 이 경우) 기본적으로 블록 버퍼링을 쓰는데, 이 스크립트는
print() 몇 줄 찍고 바로 10분 sleep 루프로 들어가서 버퍼가 안 차 flush가 안 됨. `docker
logs`가 영원히 비어있는 것처럼 보임. `Dockerfile.sync`의 CMD에 `-u`(unbuffered) 플래그
추가로 해결 — 재배포 후 즉시 로그 출력 확인.

### 사고 3(설계 버그) — bootstrap이 기존 격차를 놓침

첫 스캔을 실제로 돌려봤더니 원본 33,593건인데 운영 DB(Postgres `items_core`)는
33,540건 — 이미 53건 격차가 있었음(사용자가 애초에 말한 "차이가 커지고 있다"는 문제
그 자체). 그런데 `sync_check.py`의 bootstrap 로직이 "로컬 상태 파일이 비어있으면
diff를 아예 안 만든다"였어서, 이 53건을 못 잡고 그냥 "이게 기준선이다"로 삼켜버림 —
다음 스캔부터도 이 53건은 "원래 그랬던 것"처럼 취급돼서 영원히 diff로 안 잡힐 뻔함.

**수정**: `dho_webapp.py`에 `GET /admin/known-items`(ADMIN_TOKEN 인증, `items_core`의
전체 (category, item_id) 목록 반환) 신규 추가. `sync_check.py`의 diff 판정을 "로컬
상태에 없는 항목은 무조건 diff 아님"에서 "로컬 상태에 없으면 webapp에 이미 있는지
확인 — 있으면 기준선만 채움(diff 아님), 없으면 진짜 신규라 diff"로 변경. bootstrap과
스테디스테이트를 하나의 규칙으로 통합(더 단순해짐 — `is_bootstrap` 분기 자체가 없어짐).
NAS의 `sync_state.sqlite3`를 지우고(버그 있던 상태로 이미 33,593건이 "확인됨"으로
잘못 기록돼 있었음) 재배포 후 재스캔 → **diff 53건, 정확히 격차와 일치** 확인.

이 과정 전체가 "prepare a real deployment, then actually validate it end-to-end against
production" 없이는 못 잡았을 버그들 — 로컬 단위 테스트(스모크 테스트)는 turbo_stream
디코딩과 diff 비교 로직 자체는 맞게 검증했지만, "운영 DB와 원본 사이 기존 격차를
bootstrap이 어떻게 다뤄야 하는가"는 실제 운영 데이터로 돌려보기 전까진 안 드러났음.

### 남은 것
- diff 53건을 실제로 `sync_apply.py`로 반영할지는 사용자에게 확인 필요 (production
  데이터를 실제로 바꾸는 액션이라 별도 승인 필요하다고 판단)
- 다음 정기 스케쥴(월/목 03:00 UTC) 자동 실행이 실제로 도는지는 아직 미확인
