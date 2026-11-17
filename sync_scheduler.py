#!/usr/bin/env python3
"""sync_check.py + sync_apply.py를 주기적으로 실행하는 스케쥴러 (NAS docker-compose
`sync` 서비스의 진입점, 컨테이너 안에서 상시 실행되는 루프).

도커 컨테이너 안에서 시스템 cron을 쓰면 크론 작업이 컨테이너의 환경변수(WEBAPP_URL,
ADMIN_TOKEN 등)를 기본적으로 못 물려받는 문제가 있어서, 대신 파이썬 프로세스 하나가
계속 떠서 UTC 시각을 체크하다가 지정된 요일/시각이 되면 동기화를 한 번 실행하는 방식을
쓴다. Postgres에는 직접 접근하지 않고(`plan-data-sync.md` 결정 0/1), 배포된 webapp에
HTTP로만 반영한다.

사용법
------
    python sync_scheduler.py
    (환경변수) WEBAPP_URL(필수, 예: http://webapp:5050), ADMIN_TOKEN(필수 —
    /admin/known-items로 diff 기준선을 잡고, light_pipeline 배치 후엔
    /admin/run-full-pipeline도 트리거함), SYNC_WEEKDAYS(기본 "0,3" = 월,목 —
    Python weekday() 기준 월=0), SYNC_HOUR(기본 "3", UTC), SYNC_DATA_DIR(기본
    "/data" — 상태/진행상황 sqlite를 저장할 볼륨 경로)
"""
import os
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import sync_apply
import sync_check

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

DATA_DIR = Path(os.environ.get("SYNC_DATA_DIR", "/data"))
WEBAPP_URL = os.environ["WEBAPP_URL"]
ADMIN_TOKEN = os.environ["ADMIN_TOKEN"]
SYNC_WEEKDAYS = {int(d) for d in os.environ.get("SYNC_WEEKDAYS", "0,3").split(",")}  # Mon=0
SYNC_HOUR = int(os.environ.get("SYNC_HOUR", "3"))  # UTC 기준
CHECK_INTERVAL_SEC = 600  # 10분마다 시각 체크 — 스케쥴 자체가 주 단위라 정밀할 필요 없음

STATE_PATH = DATA_DIR / "sync_state.sqlite3"
PROGRESS_PATH = DATA_DIR / "sync_apply_progress.sqlite3"
DIFF_PATH = DATA_DIR / "diff.json"
LAST_RUN_MARKER = DATA_DIR / "last_run_date.txt"


def already_ran_today() -> bool:
    if not LAST_RUN_MARKER.exists():
        return False
    return LAST_RUN_MARKER.read_text().strip() == datetime.now(timezone.utc).date().isoformat()


def mark_ran_today() -> None:
    LAST_RUN_MARKER.write_text(datetime.now(timezone.utc).date().isoformat())


def run_once() -> None:
    print(f"[스케쥴러] 동기화 시작 {datetime.now(timezone.utc).isoformat()}")
    diffs = sync_check.scan(
        str(STATE_PATH), sync_check.DEFAULT_DELAY, str(DIFF_PATH), WEBAPP_URL, ADMIN_TOKEN
    )
    if diffs:
        failed = sync_apply.run(
            str(DIFF_PATH), WEBAPP_URL, ADMIN_TOKEN, str(PROGRESS_PATH), sync_apply.DEFAULT_DELAY, None
        )
        sync_check.mark_failed(str(STATE_PATH), failed)
        if failed:
            print(f"[스케쥴러] 반영 실패 {len(failed)}건 — 다음 실행에서 다시 diff로 잡히도록 표시")
    else:
        print("[스케쥴러] diff 없음, 반영 단계 건너뜀")
    print(f"[스케쥴러] 동기화 완료 {datetime.now(timezone.utc).isoformat()}")


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[스케쥴러] 시작 — 요일(월=0 기준) {sorted(SYNC_WEEKDAYS)}, 시각(UTC) {SYNC_HOUR}시")
    while True:
        now = datetime.now(timezone.utc)
        if now.weekday() in SYNC_WEEKDAYS and now.hour == SYNC_HOUR and not already_ran_today():
            try:
                run_once()
            except Exception:
                traceback.print_exc()
            # 실패해도 마킹함 — 같은 시간대(3시대) 동안 계속 재시도하며 원본 사이트에
            # 부담 주지 않기 위함. 다음 예정 요일에 다시 시도된다.
            mark_ran_today()
        time.sleep(CHECK_INTERVAL_SEC)


if __name__ == "__main__":
    main()
