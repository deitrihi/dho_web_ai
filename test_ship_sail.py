# 선박 돛 계산 — 정제 규칙의 주돛·부돛 칸(draft_ship_schema)과 선박 빌드 계산(static/ship_sail.js, node로 부름)이 인게임 값과 맞는지 확인하는 테스트
import json
import shutil
import subprocess
import unittest
from pathlib import Path

import draft_ship_schema as ship
from schema_draft import Item

MODULE = (Path(__file__).parent / "static" / "ship_sail.js").resolve()
NODE = shutil.which("node")

# 공지 6척의 한국 DB 표시값(기본 재질 돛 %, 세로돛, 가로돛)
NOTICE_DB = {"특수 용선C3": (95, 203, 299), "특수 나폴리탄 갤리스": (95, 232, 104), "특수 용선C2": (95, 123, 246),
             "로얄 나폴리탄 갤리스": (95, 241, 109), "개량 개조 오스만 갤리온": (96, 258, 374),
             "개량 어드벤처·갤리": (103, 267, 215)}


def node(expr):
    script = f"const m = require({json.dumps(str(MODULE))}); process.stdout.write(JSON.stringify({expr}));"
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


def sail(k, d, frm, to, **parts):
    """parts: 주세로돛=…, 부세로돛=… 처럼 정제 칸(없으면 다시 적재하기 전과 같음)."""
    row = {k: d, **parts}
    return node(f"m.sailRange({json.dumps(row, ensure_ascii=False)}, {json.dumps(k)}, {frm}, {to})")


def ship_item(name, base_id, v, h):
    """기본 성능 표(세로돛·가로돛)와 기본 재질 링크만 있는 선박."""
    it = Item("ship", 1, name)
    it.attrs["기본 재질"] = ("재질", [{"category": "shipBaseMaterial", "item_id": base_id, "text": "재질"}])
    it.tables["기본 성능"].append((["세로돛", "가로돛"], [[{"text": str(v)}, {"text": str(h)}]]))
    return it


class SailRuleTest(unittest.TestCase):
    def test_notice_parts_match_db(self):
        # 대만 공지 주돛·부돛을 기본 재질 배율로 내림해 더하면 DB 표시값과 같아야 한다
        for name, (pct, v, h) in NOTICE_DB.items():
            for k, d in (("세로돛", v), ("가로돛", h)):
                self.assertEqual(sum(x * pct // 100 for x in ship.SAIL_PARTS[name][k]), d, name)
        self.assertEqual(sorted(ship.SAIL_PARTS), sorted(NOTICE_DB))

    def test_total_from_base_material(self):
        self.assertEqual(ship.sail_total(240, 100), 240)  # 100% 재질은 그대로
        # 오스만 투르크군 공용 96%에서 258 → 100% 재료로 270(사용자 인게임 확인)
        self.assertEqual(ship.sail_total(258, 96), 270)
        self.assertEqual(ship.sail_total(299, 95), 315)
        self.assertEqual(ship.sail_total(123, 95), 130)  # 부돛 0으로도 123이 나오는 5의 배수
        self.assertEqual(ship.sail_total(240, 95), 253)  # 5의 배수 후보가 없으면 부돛 0으로 240이 나오는 정수

    def test_columns(self):
        ship.BASE_SAIL_PCT[9] = {"세로돛": 96, "가로돛": 96}
        fields = {f.name: f for f in ship.SCHEMA["ship"][0]}
        cols = ("주세로돛", "부세로돛", "주가로돛", "부가로돛")
        it = ship_item("주돛 모르는 배", 9, 258, 299)
        self.assertEqual([fields[c].fn(it) for c in cols], [270, 0, ship.sail_total(299, 96), 0])
        known = ship_item("개량 개조 오스만 갤리온", 9, 258, 374)
        self.assertEqual([fields[c].fn(known) for c in cols], [165, 105, 200, 190])
        # 기본 재질 배율을 모르면 비운다
        self.assertIsNone(fields["주세로돛"].fn(ship_item("재질 모름", 404, 258, 299)))


@unittest.skipUnless(NODE, "node가 없음")
class ShipSailTest(unittest.TestCase):
    def test_db_parts_exact(self):
        self.assertEqual(sail("가로돛", 374, 96, 100, 주가로돛=200, 부가로돛=190), [390, 390])
        self.assertEqual(sail("세로돛", 203, 95, 100, 주세로돛=170, 부세로돛=45), [215, 215])
        # 다우(너도밤나무 세로 240 = 주 135 + 부 105, 인벤 글): 철 227
        self.assertEqual(sail("세로돛", 240, 100, 95, 주세로돛=135, 부세로돛=105), [227, 227])
        self.assertEqual(sail("세로돛", 258, 96, 100, 주세로돛=270, 부세로돛=0), [270, 270])

    def test_same_material_keeps_db_value(self):
        # 부돛 0으로 둔 배도 기본 재질에서는 DB 표시값 그대로
        self.assertEqual(sail("세로돛", 258, 96, 96, 주세로돛=270, 부세로돛=0), [258, 258])
        self.assertEqual(sail("세로돛", 123, 97, 97), [123, 123])

    def test_range_without_columns(self):
        # 정제를 다시 적재하기 전(칸 없음): 다우 세로 240 → 철 227~228
        self.assertEqual(sail("세로돛", 240, 100, 95), [227, 228])
        self.assertEqual(sail("세로돛", 240, 100, 105), [251, 252])
        self.assertEqual(sail("세로돛", 258, 96, 100), [270, 270])

    def test_falls_back_to_rounding_without_candidate(self):
        # 100% 재질인데 5의 배수가 아니면 나누는 후보가 없어 예전처럼 반올림한다
        self.assertEqual(sail("세로돛", 123, 100, 95), [117, 117])

    def test_no_value(self):
        self.assertIsNone(node('m.sailRange({"세로돛": null}, "세로돛", 100, 95)'))


if __name__ == "__main__":
    unittest.main()
