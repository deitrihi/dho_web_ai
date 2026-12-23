# 필드 지도 그림 주소와 위키 문서의 이미지 교체 테스트 (DATABASE_URL의 Postgres 필요)
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import psycopg
from psycopg.rows import dict_row

os.environ.setdefault("WIKI_ADMIN_EMAIL", "x")
os.environ.setdefault("WIKI_ADMIN_PASS", "x")

import build_wikijs_pages
import dho_webapp
import field_map

FIELD = 11785  # 브리튼 섬 남쪽 해안
MINE = 1522440  # 킴벌리 광산 — 깃발이 없는 지도


class FieldMapPageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for i in (FIELD, MINE):
            (Path(tmp.name) / field_map.layout(i)["file"]).write_bytes(b"png")
        patch = mock.patch.object(field_map, "IMAGE_DIR", Path(tmp.name))
        patch.start()
        self.addCleanup(patch.stop)

    def test_svg_open_without_login(self):
        client = dho_webapp.app.test_client()
        r = client.get(f"/field-maps/{FIELD}.svg")
        self.assertEqual((r.status_code, r.mimetype), (200, "image/svg+xml"))
        self.assertIn("data:image/png;base64,cG5n", r.text)
        self.assertIn("(솔즈베리 평원)", r.text)
        self.assertEqual(client.get("/field-maps/1.svg").status_code, 404)

    def test_wiki_image_lines(self):
        old = {"src": "https://x.invalid/a.png", "alt": "공략", "caption": "공략"}
        with mock.patch.object(build_wikijs_pages, "WEBAPP_PUBLIC_URL", "https://w.invalid"):
            self.assertEqual(build_wikijs_pages.image_lines([old | {"field_id": FIELD}, old]), [
                f"  ![브리튼 섬 남쪽 해안 지도](https://w.invalid/field-maps/{FIELD}.svg)",
                '  ![공략](https://x.invalid/a.png "공략")',
                "  표식 정보 참조: [대항온인포](https://dhoinfo.com)"])
            self.assertEqual(build_wikijs_pages.image_lines([old | {"field_id": MINE}]), [
                f"  ![킴벌리 광산 지도](https://w.invalid/field-maps/{MINE}.svg)"])
        with mock.patch.object(build_wikijs_pages, "WEBAPP_PUBLIC_URL", ""):
            self.assertEqual(build_wikijs_pages.image_lines([old | {"field_id": FIELD}]),
                             ['  ![공략](https://x.invalid/a.png "공략")'])

    def test_attach_image_fields(self):
        """필드 지도와 같은 파일인 이미지에만 field_id가 붙는다."""
        with psycopg.connect(dho_webapp.DATABASE_URL, row_factory=dict_row) as db:
            db.execute("INSERT INTO raw_attrs (category, item_id, position, label, text, images_json) "
                       "VALUES ('field', %s, 0, '이미지', '', %s)", (FIELD, json.dumps([{"src": "https://x.invalid/test.png"}])))
            rows = [{"images": [{"src": "https://x.invalid/test.png"}, {"src": "https://x.invalid/other.png"}]}, {}]
            dho_webapp.attach_image_fields(db, rows)
            db.rollback()
        self.assertEqual([i.get("field_id") for i in rows[0]["images"]], [FIELD, None])


if __name__ == "__main__":
    unittest.main()
