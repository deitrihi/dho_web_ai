# Checklist — 원본 사이트 주기적 동기화

## 조사/검증 (완료)
- [x] 원본 사이트가 ETag/Last-Modified/sitemap.xml/robots.txt를 지원하는지 확인 → 없음
- [x] 상세 페이지에 갱신 날짜가 노출되는지 확인 (`/db/quest/4056645` → "갱신 2026-08-21")
- [x] 목록 페이지의 `.data` 엔드포인트(React Router 7 single-fetch) 존재 확인
- [x] `.data` 응답(turbo-stream 포맷)에 항목별 `updated_at`이 포함되는지 확인 → 포함됨,
      상세 페이지 표시값과 일치 확인
- [x] turbo-stream 역참조 구조 파악 (JSON 배열 + `_K:V` 인덱스 참조) 및 resolver 로직 검증
- [x] 페이지네이션 파라미터(`?page=N`) 동작 확인, 페이지당 50건 고정(파라미터로 못 늘림)
- [x] 기존 `/import`(overwrite) + `backfill_hidden_tabs.py` 배치 패턴이 그대로 재사용
      가능한지 코드 확인

## 설계
- [x] 사용자와 열린 질문 3가지 확정 (`plan-data-sync.md` "확정된 결정" 참고) — HTTP 방식,
      스캔 주 2회 통합, 관리자 HTTP 엔드포인트로 전체 파이프라인 트리거
- [x] turbo-stream resolver를 재사용 모듈로 분리 (`turbo_stream.py`)
- [x] "별도 스케쥴 서버" = NAS docker-compose 신규 서비스 구조로 확정 (2026-09-10 추가 확인)

## 구현 (완료, 2026-09-10)
- [x] `turbo_stream.py`: turbo-stream 역참조 resolver
- [x] `sync_check.py`: 카테고리 자동 발견(홈페이지 파싱) + `.data` 전수 스캔 → diff 산출,
      첫 실행은 기준선만 저장(diff 안 만듦)
- [x] `sync_state.sqlite3` 스키마 (`item_state`: category, item_id, updated_at, checked_at)
- [x] `sync_apply.py`: `backfill_hidden_tabs.py` 패턴을 diff 소스만 바꿔 재사용, 진행상황
      로컬 sqlite 기록(중단 후 재개 가능), light_pipeline 임계값(30건) 분기
- [x] `dho_webapp.py`에 `POST /admin/run-full-pipeline` 추가 (ADMIN_TOKEN Bearer 인증,
      `FINALIZE_SENTINEL`로 기존 파이프라인 큐에 임베딩/Wiki.js(--all)/wiki_chunks 3단계만
      태움 — 전부 자체 증분이라 --all로 돌려도 안전)
- [x] `sync_scheduler.py`: 컨테이너 상시 루프로 UTC 요일/시각 체크 (시스템 cron이
      "컨테이너 환경변수를 못 물려받는" 문제를 피하려고 파이썬 루프 방식 채택)
- [x] `Dockerfile.sync` + `requirements-sync.txt`(requests/bs4만 — Postgres/Flask/Playwright
      불필요) + `docker-compose.yml`에 `sync` 서비스 추가 (`sync_data` named volume,
      `http://webapp:5050` 내부 네트워크 접근)
- [x] `.env.example`에 `ADMIN_TOKEN`/`SYNC_WEEKDAYS`/`SYNC_HOUR` 추가

## 검증
- [x] turbo_stream.py를 저장된 quest.data 픽스처 + 실시간 tarotCard 요청 양쪽으로 검증,
      상세 페이지 표시값(2026-08-21)과 일치 확인
- [x] sync_check.py 핵심 함수(scan_all/diff_against_state/update_state) 라이브 API로
      end-to-end 스모크 테스트 — bootstrap 시 diff 0건, 무변경 시 diff 0건, 강제 변경
      시뮬레이션 시 diff 1건 정확히 감지
- [x] 전체 파일 `python -m py_compile` 통과, CLI `--help` 인자 파싱 확인
- [x] `docker compose config` 문법 검증 통과
- [x] NAS 실배포 완료 (2026-09-10) — `deploy.sh`에 `sync` 타겟 추가, NAS 빌드로
      `docker build -f Dockerfile.sync .` 대신 검증(로컬 Docker Desktop 미실행이라
      로컬 빌드는 스킵, NAS 원격 빌드는 성공)
- [x] 실제 첫 스캔 실행 중 버그 발견+수정: bootstrap이 "첫 실행은 diff 없음"으로
      설계돼 있었는데, 실제로는 원본(33,593건)과 운영 DB(33,540건) 사이에 이미 53건
      격차가 있었음 — 이걸 diff로 못 잡던 문제. `/admin/known-items`(webapp, items_core
      전체 id 목록) 추가해서 로컬 상태에 없는 항목을 "webapp에 이미 있으면 기준선만
      채움, 없으면 진짜 diff"로 구분하도록 `sync_check.py` 로직 수정 — 재실행해서
      diff 53건(정확히 일치) 확인 완료
- [x] `docker logs dho-sync`가 배포 직후 비어있는 버그 발견+수정 — 파이썬 기본 블록
      버퍼링 때문(Dockerfile.sync `CMD`에 `-u` 추가로 해결)
- [ ] diff 53건을 실제로 `sync_apply.py`로 반영할지 — 사용자 확인 대기 중
- [ ] 배치 반영 후 NAS 커넥션/큐 상태 모니터링 (2026-08-20 사고 재발 방지 확인)
- [ ] 다음 정기 스케쥴(월/목 03:00 UTC) 자동 실행 확인 — 아직 도래 안 함
