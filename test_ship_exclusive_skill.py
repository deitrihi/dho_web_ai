# 선박 빌드 전용함 스킬(static/ship_exclusive_skill.js, node로 부름) — 선박 크기·추진 방식 제한을 확인하는 테스트
import json
import shutil
import subprocess
import unittest
from pathlib import Path

MODULE = (Path(__file__).parent / "static" / "ship_exclusive_skill.js").resolve()
NODE = shutil.which("node")


def blocked(*args):
    script = f"const m = require({json.dumps(str(MODULE))}); process.stdout.write(m.blockedBy(...{json.dumps(args)}));"
    return subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", check=True).stdout


@unittest.skipUnless(NODE, "node가 없어 건너뜀")
class ExclusiveSkillTest(unittest.TestCase):
    def test_size_and_drive(self):
        self.assertEqual(blocked("급가속", "중형1", "범선"), "")
        self.assertEqual(blocked("급가속", "대형2", "범선"), "소형·중형 범선만")
        self.assertEqual(blocked("급가속", "소형1", "갤리"), "소형·중형 범선만")
        self.assertEqual(blocked("사령탑", "대형1", "범선"), "")
        self.assertEqual(blocked("사령탑", "대형1", "갤리"), "대형 범선만")

    def test_one_condition(self):
        self.assertEqual(blocked("부관실", "소형2", "갤리"), "중형·대형만")
        self.assertEqual(blocked("부관실", "중형", "갤리"), "")
        self.assertEqual(blocked("노 젓기보조", "대형1", "범선"), "갤리만")  # 띄어쓰기는 무시
        self.assertEqual(blocked("노 젓기보조", "대형1", "갤리"), "")

    def test_limits_from_source_table(self):
        # 원본 '제외 선박': 집중장전 '소형선', 장갑열화탄 '소형선, 갤리선, 증기선', 증기기관 '소형, 중형, 갤리선'
        self.assertEqual(blocked("집중장전", "소형2", "범선"), "중형·대형만")
        self.assertEqual(blocked("집중장전", "대형1", "갤리"), "")
        self.assertEqual(blocked("장갑열화탄", "소형1", "범선"), "중형·대형 범선만")
        self.assertEqual(blocked("장갑열화탄", "대형2", "증기선"), "중형·대형 범선만")
        self.assertEqual(blocked("증기기관", "대형2", "증기선"), "")
        self.assertEqual(blocked("증기기관", "대형2", "범선"), "")
        self.assertEqual(blocked("증기기관", "대형2", "갤리"), "대형 범선·증기선만")

    def test_no_limit_or_unknown_ship(self):
        self.assertEqual(blocked("조리실", "소형1", "갤리"), "")
        self.assertEqual(blocked("사령탑", None, None), "")


if __name__ == "__main__":
    unittest.main()
