# 원본 동기화(sync_apply/sync_check)의 토큰 헤더·실패 항목 재시도 테스트 (DB·네트워크 불필요)
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sync_apply
import sync_check


class FakeResp:
    def __init__(self, status_code, url, text=""):
        self.status_code = status_code
        self.url = url
        self.text = text


class SyncApplyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.diff = self.tmp / "diff.json"
        self.diff.write_text(json.dumps([
            {"category": "quest", "item_id": 1, "url": "https://src/db/quest/1"},
            {"category": "city", "item_id": 2, "url": "https://src/db/city/2"},
        ]), encoding="utf-8")

    def test_import_sends_admin_token_and_returns_failed(self):
        seen_headers = []

        def fake_post(session, url, data=None, **kwargs):
            seen_headers.append(session.headers.get("Authorization"))
            if data["url"].endswith("/quest/1"):
                return FakeResp(200, "http://webapp/quest/1")
            return FakeResp(403, "http://webapp/import", "Forbidden")

        with mock.patch("requests.Session.post", fake_post), mock.patch("time.sleep"):
            failed = sync_apply.run(
                str(self.diff), "http://webapp", "tok", str(self.tmp / "p.sqlite3"), 0, None
            )
        self.assertEqual(seen_headers, ["Bearer tok", "Bearer tok"])
        self.assertEqual(failed, [("city", 2)])


class MarkFailedTest(unittest.TestCase):
    def test_failed_items_are_diffed_again(self):
        state = str(Path(tempfile.mkdtemp()) / "state.sqlite3")
        conn = sqlite3.connect(state)
        sync_check.init_state_db(conn)
        # 변경 항목(webapp에 이미 있음)과 신규 항목(webapp에 없음) 모두 스캔 시점에 state에 기록됨
        scanned = {"quest": {10: "t2", 11: "t1"}}
        sync_check.update_state(conn, scanned)
        conn.close()

        sync_check.mark_failed(state, [("quest", 10), ("quest", 11)])

        conn = sqlite3.connect(state)
        diffs = sync_check.diff_against_state(conn, scanned, {"quest": {10}})
        conn.close()
        self.assertEqual(sorted(i for _, i, _ in diffs), [10, 11])


if __name__ == "__main__":
    unittest.main()
