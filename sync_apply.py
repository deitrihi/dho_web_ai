#!/usr/bin/env python3
"""sync_check.py가 만든 diff 목록(JSON)을 배포된 webapp의 `/import`(overwrite=1)로
하나씩 반영하는 스크립트.

`backfill_hidden_tabs.py`(숨은 탭 재수집 백필)와 동일한 배치 패턴을 그대로 따른다 —
진행상황을 로컬 sqlite에 기록해서 중단 후 재실행 시 이어가고, `/import`를 짧은 시간에
반복 호출해도 안전하도록(2026-08-20 Postgres 커넥션 고갈 사고 이후 webapp 쪽은 큐
기반으로 고쳐짐) `light_pipeline` 옵션을 쓴다. 다른 점은 대상 목록 출처뿐이다
(숨은 탭 재조사 대신 sync_check.py의 diff).

diff 건수가 적으면(기본 임계값 이하) 매 건 바로 전체 파이프라인(파생 테이블+임베딩+
Wiki.js)까지 처리한다. 건수가 많으면 light_pipeline=1로 파생 테이블만 갱신하고, 배치가
끝난 뒤 `{target}/admin/run-full-pipeline`을 한 번 호출해서 임베딩/Wiki.js까지 자동으로
마무리한다 — 무인 스케쥴 실행이므로 backfill_hidden_tabs.py처럼 "수동으로 한 번 더
실행하라"는 안내만 남기고 끝낼 수 없어서 자동 트리거로 바꿨다.

사용법
------
    python sync_apply.py run --diff diff.json --target http://webapp:5050 --admin-token $ADMIN_TOKEN
    python sync_apply.py run --diff diff.json --target http://webapp:5050 --admin-token $ADMIN_TOKEN --limit 20
"""
import argparse
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

DEFAULT_DELAY = 2.0  # backfill_hidden_tabs.py와 동일한 이유 — 대상 webapp이 매 건마다
# dho-archive.vercel.app을 requests+Playwright 두 번 왕복하므로, 그 위에 원본 사이트에
# 추가 부담을 얹지 않기 위함
REQUEST_TIMEOUT = 90
LIGHT_PIPELINE_THRESHOLD = 30  # 이보다 diff가 많으면 배치 모드(light_pipeline + 마지막에 전체 1회)
PROGRESS_DB_PATH = Path(__file__).parent / "sync_apply_progress.sqlite3"


def ensure_progress_table(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS sync_apply_progress (
            url TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            item_id INTEGER NOT NULL,
            status TEXT NOT NULL,
            error TEXT,
            done_at TEXT
        );
        """
    )
    conn.commit()


def load_diff(diff_path: str) -> list[tuple[str, int, str]]:
    with open(diff_path, encoding="utf-8") as f:
        items = json.load(f)
    return [(d["category"], d["item_id"], d["url"]) for d in items]


def trigger_full_pipeline(target: str, admin_token: str | None) -> None:
    print("[전체 파이프라인] light_pipeline 배치였으므로 임베딩/Wiki.js 일괄 반영 트리거")
    if not admin_token:
        print(
            "[경고] --admin-token이 없어서 자동 트리거를 건너뜀 — 대상 서버에서 수동으로 "
            "실행 필요: build_embeddings.py / build_wikijs_pages.py --all / build_wiki_chunks.py"
        )
        return
    try:
        resp = requests.post(
            f"{target}/admin/run-full-pipeline",
            headers={"Authorization": f"Bearer {admin_token}"},
            timeout=10,
        )
        if resp.status_code == 202:
            print("[전체 파이프라인] 트리거 성공 (webapp 백그라운드 큐에서 실행 중)")
        else:
            print(f"[경고] 트리거 실패 (HTTP {resp.status_code}): {resp.text[:300]}")
    except requests.RequestException as e:
        print(f"[경고] 트리거 요청 실패: {e}")


def run(
    diff_path: str,
    target: str,
    admin_token: str | None,
    progress_path: str,
    delay: float,
    limit: int | None,
) -> None:
    targets = load_diff(diff_path)
    print(f"[대상] diff 목록: {len(targets)}건")
    if not targets:
        print("[완료] 반영할 항목 없음")
        return []

    conn = sqlite3.connect(progress_path)
    ensure_progress_table(conn)
    done_urls = {
        url
        for url, status in conn.execute("SELECT url, status FROM sync_apply_progress")
        if status == "ok"
    }
    targets = [(c, i, u) for c, i, u in targets if u not in done_urls]
    if limit:
        targets = targets[:limit]
    print(f"[대상] 이번 실행에서 처리할 항목: {len(targets)}건")
    if not targets:
        print("[완료] 처리할 항목 없음 (이미 전부 반영됨)")
        conn.close()
        return []

    # 임계값은 diff.json 전체 건수가 아니라 이번에 실제로 처리할 건수 기준 — 이전 실행에서
    # 대부분 처리해서 몇 건만 남았다면 굳이 light_pipeline을 쓸 필요가 없음.
    light_pipeline = len(targets) > LIGHT_PIPELINE_THRESHOLD
    print(
        f"[모드] {'배치(light_pipeline)' if light_pipeline else '즉시(full)'} "
        f"({len(targets)}건, 임계값 {LIGHT_PIPELINE_THRESHOLD}건)"
    )

    session = requests.Session()
    # webapp은 허용 계정 또는 ADMIN_TOKEN 요청만 통과시킨다(gate_full_site) — 없으면 /import가 403.
    if admin_token:
        session.headers["Authorization"] = f"Bearer {admin_token}"
    n_ok = n_error = 0
    failed: list[tuple[str, int]] = []
    t_start = time.monotonic()
    for idx, (category, item_id, url) in enumerate(targets, 1):
        item_start = time.monotonic()
        try:
            resp = session.post(
                f"{target}/import",
                data={"url": url, "overwrite": "1", "light_pipeline": "1" if light_pipeline else "0"},
                timeout=REQUEST_TIMEOUT,
                allow_redirects=True,
            )
            # /import는 성공 시 /<category>/<item_id> 상세 페이지로 리다이렉트된다.
            # 에러/미처리 시엔 폼 페이지(/import)가 200으로 그대로 렌더링된다.
            ok = resp.status_code == 200 and "/import" not in resp.url
            error = None if ok else resp.text[:300]
        except requests.RequestException as e:
            ok = False
            error = str(e)[:300]

        elapsed = time.monotonic() - item_start
        status = "ok" if ok else "error"
        conn.execute(
            """INSERT INTO sync_apply_progress (url, category, item_id, status, error, done_at)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(url) DO UPDATE SET
                 status=excluded.status, error=excluded.error, done_at=excluded.done_at""",
            (url, category, item_id, status, error, datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()

        if ok:
            n_ok += 1
        else:
            n_error += 1
            failed.append((category, item_id))
            print(f"  [{idx}/{len(targets)}] ERROR {category}/{item_id} ({elapsed:.1f}s): {error}")

        if idx % 20 == 0 or idx == len(targets):
            avg = (time.monotonic() - t_start) / idx
            remaining = (len(targets) - idx) * avg
            print(
                f"  [{idx}/{len(targets)}] 진행 중 (성공 {n_ok}, 오류 {n_error}, "
                f"남은 예상 {remaining/60:.0f}분)"
            )

        time.sleep(delay)

    print(f"[완료] 성공 {n_ok}, 오류 {n_error}")
    conn.close()

    if light_pipeline:
        trigger_full_pipeline(target, admin_token)
    return failed


def main() -> None:
    parser = argparse.ArgumentParser(description="sync_check.py diff 목록을 /import(overwrite)로 반영")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="diff 반영 실행")
    p_run.add_argument("--diff", required=True, help="sync_check.py --out으로 만든 JSON 경로")
    p_run.add_argument("--target", required=True, help="webapp 베이스 URL (예: http://webapp:5050)")
    p_run.add_argument("--admin-token", default=None, help="/admin/run-full-pipeline 호출용 토큰")
    p_run.add_argument("--progress", default=str(PROGRESS_DB_PATH))
    p_run.add_argument("--delay", type=float, default=DEFAULT_DELAY)
    p_run.add_argument("--limit", type=int, default=None)

    args = parser.parse_args()
    if args.command == "run":
        run(args.diff, args.target, args.admin_token, args.progress, args.delay, args.limit)


if __name__ == "__main__":
    main()
