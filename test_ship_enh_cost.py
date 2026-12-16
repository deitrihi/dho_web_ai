# 선박 빌드 강화 비용(static/ship_enh_cost.js, node로 부름) — 특수조선 강화 허가증 장수가 사용자가 알려 준 규칙과 맞는지 확인하는 테스트
import json
import shutil
import subprocess
import unittest
from pathlib import Path

MODULE = (Path(__file__).parent / "static" / "ship_enh_cost.js").resolve()
NODE = shutil.which("node")


def node(expr):
    script = f"const m = require({json.dumps(str(MODULE))}); process.stdout.write(JSON.stringify({expr}));"
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


@unittest.skipUnless(NODE, "node가 없어 건너뜀")
class PermitTest(unittest.TestCase):
    def test_per_round(self):
        # 소형 1씩, 중형 2씩, 대형 3씩 늘고 10장에서 멈춘다
        got = node('["소형2", "중형", "대형1"].map((s) => [1, 2, 3, 4, 5, 6, 10, 11].map((n) => m.permits(s, n)))')
        self.assertEqual(got, [[1, 2, 3, 4, 5, 6, 10, 10], [2, 4, 6, 8, 10, 10, 10, 10], [3, 6, 9, 10, 10, 10, 10, 10]])

    def test_cost_sum_and_ducats(self):
        # 중간부터 시작(앞 3회 묶음) 뒤 강화 4~6만 센다 → 대형 10+10+10, 두캇은 0
        self.assertEqual(node('m.cost("대형", [4, 5, 6])'), {"permits": 30, "ducats": 0})
        self.assertEqual(node('m.cost("소형", [1, 2, 3])'), {"permits": 6, "ducats": 0})
        self.assertEqual(node('m.cost("중형", [])'), {"permits": 0, "ducats": 0})

    def test_unknown_size(self):
        self.assertEqual(node('m.permits("", 3)'), 0)


if __name__ == "__main__":
    unittest.main()
