# sync 동기화 403 수정

## 2026-11-17 | sync-동기화-403-수정

### 요청
- NAS 크롤링 동기화가 안 되는 원인 조사 후 수정·복구까지 전부 적용

### 행동
- NAS `dho-sync` 로그 확인: 스캔은 정상, 11-12(31건)·11-16(11건) `/import`가 전부 403
- `sync_apply.py` — `/import` 세션에 ADMIN_TOKEN 헤더 추가, 실패 목록 반환
- `sync_check.py` `mark_failed` + `sync_scheduler.py` — 실패 항목 updated_at을 비워 다음 스캔에서 재diff
- `test_sync.py` 신규(2개 통과, 수정 전 코드에선 실패 확인), 커밋 c29e858, `./deploy.sh sync`
- 진행 DB(`sync_apply_progress.sqlite3`)의 error 42건으로 재반영 → 42/42 성공, full pipeline 트리거, known-items 33,663→33,705(원본 스캔 수와 일치)

### 결정
- 원인: 11-10 `gate_full_site`(공개 페이지 커밋 6c8b1d4) 이후 토큰 없는 POST가 403, sync_apply는 `/import`에 토큰을 안 보냄
- 실패 항목은 행 삭제가 아니라 updated_at만 비움 — 삭제하면 webapp에 이미 있는 "변경" 항목이 diff에서 빠짐
- 복구는 state 초기화 대신 진행 DB의 error 목록 사용 — 변경 항목까지 복구 가능

### 미해결
- 없음 (다음 정기 실행 11-19 목 03:00 UTC에 자동 확인 가능)
