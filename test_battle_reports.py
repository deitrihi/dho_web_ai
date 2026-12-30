# exp_bonus.json(경험치 보정 배율)과 battle_reports.json(해역별 전투보고 보상)의 단위 테스트 (DB 없음)
import json
import unittest
from pathlib import Path

HERE = Path(__file__).parent
BONUS = json.loads((HERE / "exp_bonus.json").read_text(encoding="utf-8"))
REPORTS = json.loads((HERE / "battle_reports.json").read_text(encoding="utf-8"))
# 1척당 값에 대한 격침 수 구간별 배수(엑셀 값에서 확인한 규칙, 소수점 버림)
FACTORS = {"1척당": 1, "50척": 100.5, "100척": 201, "150척": 300.5, "200척": 400, "최대": 599}


class DataTest(unittest.TestCase):
    def test_bonus(self):
        self.assertEqual(list(BONUS), ["이벤트", "펜던트", "세계 타롯", "멘토"])
        # 엑셀 식 '보상 × (이벤트 + 타롯) × 펜던트 × 멘토' — 보정이 없으면 보상 그대로
        self.assertEqual((BONUS["이벤트"]["없음"] + BONUS["세계 타롯"]["무"]) * BONUS["펜던트"]["없음"] * BONUS["멘토"]["없음"], 1)

    def test_seas_unique(self):
        self.assertEqual(len(REPORTS), 22)
        self.assertEqual(len({r["해역"] for r in REPORTS}), 22)

    def test_exp_follows_factors(self):
        for r in REPORTS:
            self.assertEqual(r["경험치"], {k: int(r["경험치"]["1척당"] * f) for k, f in FACTORS.items()}, r["해역"])

    def test_reward_columns_complete(self):
        for r in REPORTS:
            for kind in ("명성", "보수"):
                self.assertEqual(list(r[kind]), list(FACTORS), r["해역"])
                self.assertTrue(all(isinstance(v, int) for v in r[kind].values()), r["해역"])


if __name__ == "__main__":
    unittest.main()
