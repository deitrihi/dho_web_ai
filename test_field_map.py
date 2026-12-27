# field_map(필드 지도 연결 자료와 이름표 배치)의 단위 테스트 (DB 없음)
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import field_map

MAPS = json.loads((Path(__file__).parent / "field_maps.json").read_text(encoding="utf-8"))


class DataTest(unittest.TestCase):
    def test_all_fields_linked_once(self):
        self.assertEqual(len(MAPS), 173)
        self.assertEqual(len(field_map.FILES), 173)

    def test_flags_near_land(self):
        for m in MAPS.values():
            x, y, w, h = m["box"]
            for fx, fy, name, *_ in m["flags"]:
                self.assertTrue(name)
                self.assertTrue(x - 25 <= fx <= x + w + 25 and y - 25 <= fy <= y + h + 25, (m["name"], name))

    def test_every_map_with_flags_has_one_entrance(self):
        for m in MAPS.values():
            if m["flags"]:
                self.assertEqual([f[2] for f in m["flags"]].count("입구"), 1, m["name"])


class LayoutTest(unittest.TestCase):
    def test_labels_inside_view(self):
        for field_id in MAPS:
            m = field_map.layout(int(field_id))
            vx, vy, side, _ = m["view"]
            for f in m["flags"]:
                x, y, w, h = f["box"]
                self.assertTrue(vx <= x + 1e-6 and x + w <= vx + side + 1e-6, (field_id, f["lines"]))
                self.assertTrue(vy <= y + 1e-6 and y + h <= vy + side + 1e-6, (field_id, f["lines"]))

    def test_labels_do_not_overlap(self):
        for field_id in MAPS:
            m = field_map.layout(int(field_id))
            boxes = [f["box"] for f in m["flags"]]
            icons = [(f["x"] - m["icon"] / 2, f["y"] - m["icon"] / 2, m["icon"], m["icon"]) for f in m["flags"]]
            for i, a in enumerate(boxes):
                for b in boxes[:i] + icons:
                    self.assertEqual(field_map._overlap(a, b), 0, MAPS[field_id]["name"])

    def test_kinds(self):
        flags = {f["lines"][0]: f for f in field_map.layout(11785)["flags"]}
        self.assertEqual(flags["입구"]["kind"], "entrance")
        self.assertEqual(flags["폐허"]["kind"], "object")
        self.assertEqual(flags["뒤집힌 바위"]["kind"], "exit")
        self.assertEqual(flags["뒤집힌 바위"]["lines"], ["뒤집힌 바위", "(솔즈베리 평원)"])


class FieldMapTest(unittest.TestCase):
    def test_needs_link_and_file(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(field_map, "IMAGE_DIR", Path(d)):
            self.assertIsNone(field_map.field_map("field", 11785))  # 그림 파일이 아직 없으면 예전 화면 그대로
            (Path(d) / MAPS["11785"]["file"]).touch()
            self.assertIsNotNone(field_map.field_map("field", 11785))
            self.assertIsNone(field_map.field_map("city", 11785))
            self.assertIsNone(field_map.field_map("field", 1))


if __name__ == "__main__":
    unittest.main()
