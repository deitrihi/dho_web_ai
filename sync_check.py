#!/usr/bin/env python3
"""원본 사이트(dho-archive.vercel.app)를 목록 `.data` 엔드포인트로 전수 스캔해서
신규/변경 항목(diff)을 찾는 스크립트.

상세 페이지(33,496건)를 전부 다시 받는 대신, 카테고리별 목록 페이지의 `.data`
엔드포인트(React Router 7 single-fetch, `turbo_stream.py`가 디코드)에 이미 항목별
`updated_at`이 포함돼 있는 걸 이용한다. 카테고리당 페이지 50건 고정이라 전체 스캔은
약 670개 요청(상세 전수 대비 약 50배 절감)이면 끝난다. 자세한 배경은
`plan-data-sync.md`/`context-notes-data-sync.md` 참고.

이 스크립트는 무엇이 바뀌었는지"만" 찾는다 — 실제 반영(원본 재수집 + DB 갱신)은
`sync_apply.py`가 이 스크립트가 만든 diff 목록(JSON)을 받아서 처리한다.

첫 실행(상태 파일이 비어있을 때)은 diff를 만들지 않고 현재 상태를 기준선으로만 저장한다
(안 그러면 기존 33,496건 전부가 "변경"으로 잡혀서 불필요하게 재수집하게 됨).

사용법
------
    python sync_check.py scan                          # 전체 스캔 + 상태 갱신 + diff 출력
    python sync_check.py scan --out diff.json           # diff 목록을 JSON 파일로도 저장
    python sync_check.py scan --state /data/sync_state.sqlite3 --delay 0.5
"""
import argparse
import json
import re
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

import turbo_stream as ts

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")

BASE_URL = "https://dho-archive.vercel.app"
STATE_DB_PATH = Path(__file__).parent / "sync_state.sqlite3"
USER_AGENT = "Mozilla/5.0 (compatible; dho-local-archiver/0.1; personal research use)"
DEFAULT_DELAY = 0.5  # 목록 .data 요청은 상세 페이지보다 훨씬 가벼워서 scraper.py(0.8~1초)보다 짧게 잡음
TIMEOUT = 15
MAX_RETRIES = 3
PAGE_SIZE = 50  # 서버가 강제하는 값 (pageSize/limit/perPage 파라미터로 못 늘림, 실측 확인)

session = requests.Session()
session.headers.update({"User-Agent": USER_AGENT})


def init_state_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS item_state (
            category TEXT NOT NULL,
            item_id INTEGER NOT NULL,
            updated_at TEXT NOT NULL,
            checked_at TEXT NOT NULL,
            PRIMARY KEY (category, item_id)
        );
        """
    )
    conn.commit()


def fetch_json(url: str, delay: float) -> list:
    last_err = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = session.get(url, timeout=TIMEOUT)
            resp.raise_for_status()
            resp.encoding = "utf-8"
            data = json.loads(resp.text)
            time.sleep(delay)
            return data
        except (requests.RequestException, json.JSONDecodeError) as e:
            last_err = e
            wait = 2 * attempt
            print(f"  [경고] {url} 요청 실패 ({attempt}/{MAX_RETRIES}): {e} -> {wait}초 대기 후 재시도")
            time.sleep(wait)
    raise RuntimeError(f"{url} 요청이 {MAX_RETRIES}회 모두 실패했습니다: {last_err}")


def discover_categories(delay: float) -> list[str]:
    """원본 사이트 홈에서 카테고리 슬러그 목록을 뽑는다 (scraper.py의
    discover_categories()와 동일한 방식, 로컬 DB 저장 없이 목록만 돌려줌)."""
    resp = session.get(BASE_URL + "/", timeout=TIMEOUT)
    resp.raise_for_status()
    resp.encoding = "utf-8"
    time.sleep(delay)
    soup = BeautifulSoup(resp.text, "html.parser")
    slugs = set()
    for a in soup.find_all("a", href=True):
        m = re.search(r"^/db/([a-zA-Z]+)$", a["href"])
        if m:
            slugs.add(m.group(1))
    return sorted(slugs)


def scan_category(category: str, delay: float) -> dict[int, str]:
    """카테고리 전체 페이지를 순회하며 {item_id: updated_at}을 돌려준다."""
    entities: dict[int, str] = {}
    page = 1
    total = None
    while True:
        url = f"{BASE_URL}/db/{category}.data?page={page}"
        arr = fetch_json(url, delay)
        data = ts.find_list_data(arr)
        if total is None:
            total = data.get("total", 0)
        rows = ts.extract_rows(data)
        if not rows:
            break
        for entity in rows:
            entities[entity["id"]] = entity.get("updated_at")
        if page * PAGE_SIZE >= total:
            break
        page += 1
    return entities


def scan_all(categories: list[str], delay: float) -> dict[str, dict[int, str]]:
    result = {}
    for idx, category in enumerate(categories, 1):
        entities = scan_category(category, delay)
        print(f"  [{idx}/{len(categories)}] {category}: {len(entities)}건")
        result[category] = entities
    return result


def fetch_known_items(target: str, admin_token: str) -> dict[str, set[int]]:
    """webapp의 items_core에 이미 있는 (category, item_id)를 전부 가져온다. 로컬
    `item_state`에 없는 항목(첫 실행이거나, 상태 볼륨이 유실된 뒤 재기동한 경우)을
    "진짜 신규(diff)"와 "이미 있는데 로컬 상태만 없음(diff 아님, 기준선만 채움)"으로
    구분하는 데 쓴다 — 이게 없으면 첫 실행이 기존 33,540건을 전부 diff로 오인해서
    불필요하게 재수집하거나(2026-09-10 첫 시도), 반대로 원본과의 기존 격차를 diff
    0건으로 놓치게 된다(실제로 첫 배포 때 33,593건 중 53건 격차를 이렇게 놓쳤음)."""
    resp = requests.get(
        f"{target}/admin/known-items",
        headers={"Authorization": f"Bearer {admin_token}"},
        timeout=30,
    )
    resp.raise_for_status()
    return {category: set(ids) for category, ids in resp.json().items()}


def diff_against_state(
    conn: sqlite3.Connection,
    scanned: dict[str, dict[int, str]],
    known_items: dict[str, set[int]],
) -> list[tuple[str, int, str]]:
    diffs = []
    for category, entities in scanned.items():
        known_state = dict(
            conn.execute(
                "SELECT item_id, updated_at FROM item_state WHERE category = ?", (category,)
            ).fetchall()
        )
        known_ids = known_items.get(category, set())
        for item_id, updated_at in entities.items():
            if item_id in known_state:
                is_diff = known_state[item_id] != updated_at
            else:
                # 로컬 상태엔 없음 — webapp에 이미 있으면 diff 아님(기준선만 채움),
                # 없으면 진짜 신규라 diff.
                is_diff = item_id not in known_ids
            if is_diff:
                url = f"{BASE_URL}/db/{category}/{item_id}"
                diffs.append((category, item_id, url))
    return diffs


def update_state(conn: sqlite3.Connection, scanned: dict[str, dict[int, str]]) -> None:
    now = datetime.now(timezone.utc).isoformat()
    for category, entities in scanned.items():
        for item_id, updated_at in entities.items():
            conn.execute(
                """INSERT INTO item_state (category, item_id, updated_at, checked_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(category, item_id) DO UPDATE SET
                     updated_at=excluded.updated_at, checked_at=excluded.checked_at""",
                (category, item_id, updated_at, now),
            )
    conn.commit()


def mark_failed(state_path: str, failed: list[tuple[str, int]]) -> None:
    """반영에 실패한 항목의 updated_at을 비워서 다음 스캔에서 다시 diff로 잡히게 한다.
    (scan()은 반영 결과와 무관하게 state를 최신값으로 갱신하므로, 이걸 안 하면 실패 항목이 묻힌다.
    행을 지우면 webapp에 이미 있는 '변경' 항목은 diff에서 빠지므로 지우지 않고 값만 비운다.)"""
    if not failed:
        return
    conn = sqlite3.connect(state_path)
    conn.executemany(
        "UPDATE item_state SET updated_at = '' WHERE category = ? AND item_id = ?", failed
    )
    conn.commit()
    conn.close()


def scan(
    state_path: str, delay: float, out_path: str | None, target: str, admin_token: str
) -> list[tuple[str, int, str]]:
    conn = sqlite3.connect(state_path)
    init_state_db(conn)

    known_items = fetch_known_items(target, admin_token)
    known_total = sum(len(v) for v in known_items.values())
    print(f"[기준] webapp에 이미 있는 항목: {known_total}건")

    categories = discover_categories(delay)
    print(f"[카테고리] {len(categories)}개 발견")

    scanned = scan_all(categories, delay)
    total_items = sum(len(v) for v in scanned.values())
    print(f"[스캔 완료] 총 {total_items}건")

    diffs = diff_against_state(conn, scanned, known_items)
    print(f"[diff] 신규/변경 항목: {len(diffs)}건")

    update_state(conn, scanned)
    conn.close()

    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(
                [{"category": c, "item_id": i, "url": u} for c, i, u in diffs],
                f, ensure_ascii=False, indent=2,
            )
        print(f"[출력] diff 목록 저장: {out_path}")

    return diffs


def main() -> None:
    parser = argparse.ArgumentParser(description="원본 사이트 목록 .data 엔드포인트로 신규/변경 항목 스캔")
    sub = parser.add_subparsers(dest="command", required=True)

    p_scan = sub.add_parser("scan", help="전체 카테고리 스캔 + diff 산출")
    p_scan.add_argument("--state", default=str(STATE_DB_PATH))
    p_scan.add_argument("--delay", type=float, default=DEFAULT_DELAY)
    p_scan.add_argument("--out", default=None, help="diff 목록을 JSON으로 저장할 경로")
    p_scan.add_argument("--target", required=True, help="webapp 베이스 URL (예: http://webapp:5050)")
    p_scan.add_argument("--admin-token", required=True, help="/admin/known-items 호출용 토큰")

    args = parser.parse_args()
    if args.command == "scan":
        scan(args.state, args.delay, args.out, args.target, args.admin_token)


if __name__ == "__main__":
    main()
