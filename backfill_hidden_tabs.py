#!/usr/bin/env python3
"""
탭 UI 뒤에 숨은 표/속성이 빠져 있는 기존 항목을 배포된 webapp의 /import(덮어쓰기 모드)로
다시 받아 보완하는 스크립트.

배경
----
scrape_hidden_tabs.py가 탭을 전부 클릭하긴 했지만, 표 중복 판정을 "라벨+헤더"로만 했던
버그 때문에(2026-08-20 확인) equippedEffect처럼 탭마다 라벨/헤더가 같고 행만 다른
카테고리에서 대부분의 탭 데이터를 놓쳤다. dho_webapp.py의 /import는 이제(같은 날짜에)
행까지 포함한 정확한 중복 판정으로 이 문제를 해결했으므로, 영향받은 항목을 /import
(overwrite=1)로 다시 등록하면 보완된다.

이 스크립트는 로컬 dho_cache.sqlite3/dho_structured.sqlite3에서 영향받은 (category,
item_id, url) 목록을 뽑아(scrape_hidden_tabs.find_affected_items 재사용), 대상 webapp의
/import에 하나씩 overwrite=1&light_pipeline=1로 POST한다. 진행 상황은 dho_structured.sqlite3의
import_backfill_progress 테이블에 기록해서, 중간에 멈춰도 재실행 시 이어서 처리한다.

light_pipeline=1을 쓰는 이유: 처음 이 스크립트를 만들어 전체 실행을 돌렸을 때, /import가
저장마다 새 스레드+DB 커넥션을 열어 advisory lock을 기다리는 구조라 저장이 짧은 시간에
몰리자 Postgres max_connections를 넘겨 NAS 사이트 전체가 500 에러를 낸 사고가 있었다
(2026-08-20). dho_webapp.py 쪽은 큐 기반으로 고쳤지만, 그래도 임베딩/Wiki.js 문서·청크
생성은 카테고리·위키 전체를 스캔해서 느려서 3,365건을 연달아 돌리면 백그라운드 큐가
며칠치로 밀린다 — light_pipeline=1로 그 3단계를 건너뛰고, 배치가 끝난 뒤 대상 서버에서
한 번만 전체로 수동 실행하는 걸 권장한다(스크립트 종료 시 안내 출력).

사용법
------
    python backfill_hidden_tabs.py scan
    python backfill_hidden_tabs.py run --target http://192.168.0.200:5050
    python backfill_hidden_tabs.py run --target http://192.168.0.200:5050 --limit 20
    python backfill_hidden_tabs.py run --target http://192.168.0.200:5050 --retry-errors
"""
import argparse
import sys
import time
from datetime import datetime, timezone

import requests

# Windows 콘솔 기본 코드페이지(cp949)가 em dash(—) 등을 인코딩 못 해서 print()가
# UnicodeEncodeError로 죽는 문제 방지 (build_wikijs_pages.py와 동일한 처리).
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

from scrape_hidden_tabs import get_conn, find_affected_items

DEFAULT_DELAY = 2.0  # 요청 사이 대기(초) — 대상 webapp이 매 건마다 dho-archive.vercel.app을
# 2회(requests + Playwright) 왕복하므로, 그 위에 추가로 원본 사이트에 부담을 얹지 않기 위함
REQUEST_TIMEOUT = 90  # /import 한 건이 숨은 탭 8개를 다 클릭하면 서버 쪽에서 최대
# PER_ITEM_DEADLINE_SEC(45초) + 초기 fetch/렌더링 시간이 걸릴 수 있어 넉넉하게 잡음


def ensure_progress_table(conn) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS import_backfill_progress (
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


def run(target: str, limit: int | None, retry_errors: bool, delay: float) -> None:
    conn = get_conn()
    ensure_progress_table(conn)

    affected = find_affected_items(conn)
    print(f"[대상] 숨은 탭 보유 항목: {len(affected)}건")

    done_statuses = {"ok"} if not retry_errors else {"ok"}
    # error였던 항목은 --retry-errors를 줘야 재시도 대상에 들어간다(기본은 재시도 안 함
    # — 계속 실패하는 항목을 매 실행마다 다시 붙잡고 있지 않기 위함).
    done_urls = {
        url for url, status in conn.execute("SELECT url, status FROM import_backfill_progress")
        if status in done_statuses
    }

    targets = [(c, i, u) for c, i, u in affected if u not in done_urls]
    if limit:
        targets = targets[:limit]
    print(f"[대상] 이번 실행에서 처리할 항목: {len(targets)}건 (대상: {target})")

    session = requests.Session()
    n_ok = n_error = 0
    t_start = time.monotonic()
    for idx, (category, item_id, url) in enumerate(targets, 1):
        item_start = time.monotonic()
        try:
            resp = session.post(
                f"{target}/import",
                # light_pipeline: 임베딩/Wiki.js 문서·청크는 카테고리·위키 전체를 스캔해서
                # 느리다 — 3,365건을 연달아 돌리면 이 3단계가 며칠치로 밀리므로 백필
                # 동안은 건너뛰고, 끝난 뒤 한 번만 전체로 수동 실행한다.
                data={"url": url, "overwrite": "1", "light_pipeline": "1"},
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
            """INSERT INTO import_backfill_progress (url, category, item_id, status, error, done_at)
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
            print(f"  [{idx}/{len(targets)}] ERROR {category}/{item_id} ({elapsed:.1f}s): {error}")

        if idx % 20 == 0 or idx == len(targets):
            avg = (time.monotonic() - t_start) / idx
            remaining = (len(targets) - idx) * avg
            print(
                f"  [{idx}/{len(targets)}] 진행 중 (성공 {n_ok}, 오류 {n_error}, "
                f"건당 평균 {avg:.1f}초, 남은 예상 {remaining/60:.0f}분)"
            )

        time.sleep(delay)

    print(f"[완료] 성공 {n_ok}, 오류 {n_error}")
    print(
        "[안내] light_pipeline로 돌렸으므로 임베딩/Wiki.js 문서·청크는 아직 안 갱신됨 — "
        "대상 서버에서 한 번만 전체로 실행할 것: "
        "build_embeddings.py / build_wikijs_pages.py --all / build_wiki_chunks.py"
    )
    conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="숨은 탭 데이터 보완 백필 (/import overwrite)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("scan", help="대상 개수만 확인")

    p_run = sub.add_parser("run", help="실제 백필 실행")
    p_run.add_argument("--target", required=True, help="webapp 베이스 URL (예: http://192.168.0.200:5050)")
    p_run.add_argument("--limit", type=int, default=None)
    p_run.add_argument("--retry-errors", action="store_true")
    p_run.add_argument("--delay", type=float, default=DEFAULT_DELAY)

    args = parser.parse_args()

    if args.command == "scan":
        conn = get_conn()
        affected = find_affected_items(conn)
        print(f"숨은 탭 보유 항목: {len(affected)}건")
        conn.close()
    elif args.command == "run":
        run(args.target, args.limit, args.retry_errors, args.delay)


if __name__ == "__main__":
    main()
