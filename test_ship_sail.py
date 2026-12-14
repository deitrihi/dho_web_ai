# 선박 빌드 돛 계산(static/ship_sail.js)을 node로 불러 인게임 값과 맞는지 확인하는 테스트
import json
import shutil
import subprocess
import unittest
from pathlib import Path

MODULE = (Path(__file__).parent / "static" / "ship_sail.js").resolve()
NODE = shutil.which("node")


def node(expr):
    script = f"const m = require({json.dumps(str(MODULE))}); process.stdout.write(JSON.stringify({expr}));"
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


def sail(name, k, d, frm, to):
    return node(f"m.sailRange({json.dumps(name)}, {json.dumps(k)}, {d}, {frm}, {to})")


@unittest.skipUnless(NODE, "node가 없음")
class ShipSailTest(unittest.TestCase):
    def test_game_values_inside_range(self):
        # 다우(너도밤나무 세로 240 = 주 135 + 부 105, 인벤 글): 철 227, 동 229, 티크 251
        self.assertEqual(sail("다우", "세로돛", 240, 100, 95), [227, 228])
        self.assertEqual(sail("다우", "세로돛", 240, 100, 96), [229, 230])
        self.assertEqual(sail("다우", "세로돛", 240, 100, 105), [251, 252])

    def test_100_percent_target_is_exact(self):
        # 오스만 투르크군 공용 96%에서 258 → 100% 재료로 270(사용자 인게임 확인). 예전 반올림은 269
        self.assertEqual(sail("주돛 모르는 배", "세로돛", 258, 96, 100), [270, 270])
        self.assertEqual(sail("주돛 모르는 배", "가로돛", 299, 95, 100), [315, 315])

    def test_known_parts_match_db(self):
        # 대만 공지 주돛·부돛을 기본 재질 배율로 내림해 더하면 DB 표시값과 같아야 한다
        db = {"특수 용선C3": (95, 203, 299), "특수 나폴리탄 갤리스": (95, 232, 104), "특수 용선C2": (95, 123, 246),
              "로얄 나폴리탄 갤리스": (95, 241, 109), "개량 개조 오스만 갤리온": (96, 258, 374),
              "개량 어드벤처·갤리": (103, 267, 215)}
        for name, (pct, v, h) in db.items():
            self.assertEqual(sail(name, "세로돛", v, pct, pct), [v, v], name)
            self.assertEqual(sail(name, "가로돛", h, pct, pct), [h, h], name)
        self.assertEqual(sorted(node("Object.keys(m.PARTS)")), sorted(db))

    def test_known_parts_exact_for_other_material(self):
        self.assertEqual(sail("개량 개조 오스만 갤리온", "가로돛", 374, 96, 100), [390, 390])
        self.assertEqual(sail("특수 용선C3", "세로돛", 203, 95, 100), [215, 215])

    def test_same_material_keeps_value(self):
        self.assertEqual(sail("아무 배", "세로돛", 123, 97, 97), [123, 123])

    def test_falls_back_to_rounding_without_candidate(self):
        # 100% 재질인데 5의 배수가 아니면 나누는 후보가 없어 예전처럼 반올림한다
        self.assertEqual(sail("아무 배", "세로돛", 123, 100, 95), [117, 117])

    def test_no_value(self):
        self.assertIsNone(sail("아무 배", "세로돛", "null", 100, 95))


if __name__ == "__main__":
    unittest.main()
