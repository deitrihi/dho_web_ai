# 선박 빌드 자동 강화 추천 계산(static/ship_enh_recommend.js)을 node로 불러 규칙별로 확인하는 테스트
import json
import shutil
import subprocess
import unittest
from pathlib import Path

MODULE = (Path(__file__).parent / "static" / "ship_enh_recommend.js").resolve()
NODE = shutil.which("node")


def run(args):
    script = f"const rec = require({json.dumps(str(MODULE))}); process.stdout.write(JSON.stringify(rec({json.dumps(args)})));"
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


def mat(id_, stats, tier=1, order=0):
    return {"id": id_, "stats": stats, "tier": tier, "cash": tier == 2 or id_.startswith("cash"), "order": order}


def empty_rows(n, per):
    return [{"free": dict(per), "cash": False} for _ in range(n)]


def picked(res, kind):
    return [i for row in res["slots"] for i in row[kind]]


def totals(res, pools):
    stats = {m["id"]: m["stats"] for ms in pools.values() for m in ms}
    tot = {}
    for row in res["slots"]:
        for ids in row.values():
            for i in ids:
                for k, v in stats[i].items():
                    tot[k] = tot.get(k, 0) + v
    return tot


@unittest.skipUnless(NODE, "node가 없음")
class ShipEnhRecommendTest(unittest.TestCase):
    def test_uses_sails_that_lower_another_target(self):
        # 대 라틴(세로 45·가로 −5)·대 스퀘어(가로 45·세로 −5)를 2개씩 써야 4줄로 세로·가로 80을 채운다
        per = {"돛": 1}
        pools = {"돛": [mat("latin", {"세로돛": 45, "가로돛": -5}, order=0),
                        mat("square", {"세로돛": -5, "가로돛": 45}, order=1),
                        mat("junk", {"세로돛": 30}, order=2)]}
        res = run({"need": {"세로돛": 80, "가로돛": 80}, "pools": pools, "perRow": per,
                   "rows": empty_rows(4, per), "base": 4})
        self.assertEqual(res["rows"], 4)
        self.assertEqual(sorted(picked(res, "돛")), ["latin", "latin", "square", "square"])
        self.assertEqual(res["left"], {})

    def test_full_target_does_not_drop_below_need(self):
        # 가로돛은 이미 찼다(필요량 0). 대 라틴의 가로 −5로 상한 밑이 되면 안 되므로 세로는 정크로 채운다
        per = {"돛": 1}
        pools = {"돛": [mat("latin", {"세로돛": 45, "가로돛": -5}, order=0), mat("junk", {"세로돛": 30}, order=1)]}
        res = run({"need": {"세로돛": 60, "가로돛": 0}, "pools": pools, "perRow": per,
                   "rows": empty_rows(2, per), "base": 2})
        self.assertEqual(picked(res, "돛"), ["junk", "junk"])

    def test_cash_from_base_plus_two(self):
        # 기본 1회: 3번째 줄부터 줄마다 캐시 1개. 일반 재료만으로는 2줄(장갑 8)이 모자라 3줄, 3번째 줄에 캐시
        per = {"일반": 2}
        pools = {"일반": [mat("normal", {"장갑": 2}, order=0), mat("cash", {"장갑": 3}, tier=2, order=1)]}
        res = run({"need": {"장갑": 12}, "pools": pools, "perRow": per, "rows": empty_rows(1, per), "base": 1})
        self.assertEqual(res["rows"], 3)
        self.assertEqual(res["cashRows"], 1)
        self.assertNotIn("cash", res["slots"][0]["일반"] + res["slots"][1]["일반"])
        self.assertEqual(res["slots"][2]["일반"].count("cash"), 1)
        self.assertGreaterEqual(totals(res, pools)["장갑"], 12)

    def test_no_cash_rows_when_cash_rule_off(self):
        # 재료 추천 '일반': 캐시 재료가 후보에 없고 캐시 줄 규칙도 끈다 — 기본을 넘는 줄도 캐시 없이, 캐시 부족 경고 없음
        per = {"일반": 2}
        pools = {"일반": [mat("normal", {"장갑": 2}, order=0)]}
        res = run({"need": {"장갑": 12}, "pools": pools, "perRow": per, "rows": empty_rows(1, per), "base": 1,
                   "cashRule": False})
        self.assertEqual(res["rows"], 3)
        self.assertEqual(res["cashRows"], 0)
        self.assertEqual(res["cashShort"], 0)
        self.assertEqual(picked(res, "일반"), ["normal"] * 6)
        self.assertEqual(res["left"], {})

    def test_normal_before_cash_within_base(self):
        # 기본 + 1번째 줄까지는 캐시가 더 좋아도 일반 재료로 채울 수 있으면 일반 재료
        per = {"일반": 2}
        pools = {"일반": [mat("normal", {"장갑": 2}, order=1), mat("cash", {"장갑": 5}, tier=2, order=0)]}
        res = run({"need": {"장갑": 8}, "pools": pools, "perRow": per, "rows": empty_rows(2, per), "base": 2})
        self.assertEqual(res["rows"], 2)
        self.assertNotIn("cash", picked(res, "일반"))

    def test_does_not_overfill_full_targets(self):
        # 조력 때문에 3줄이 필요하다. 세로돛은 1줄로 차므로 남은 돛 칸에 돛을 더 넣지 않고 비운다(목표 밖 포문도 비운다)
        per = {"돛": 1, "포문": 1, "일반": 2}
        pools = {"돛": [mat("junk", {"세로돛": 30})], "포문": [mat("gun", {"포실": 4})],
                 "일반": [mat("oar", {"조력": 2}), mat("cargo", {"창고": 4}, order=1)]}
        res = run({"need": {"세로돛": 30, "조력": 12}, "cap": {"세로돛": 145, "조력": 28}, "pools": pools,
                   "perRow": per, "rows": empty_rows(3, per), "base": 3})
        self.assertEqual(res["rows"], 3)
        self.assertEqual(picked(res, "돛"), ["junk"])
        self.assertEqual(picked(res, "일반"), ["oar"] * 6)
        self.assertEqual(picked(res, "포문"), [])

    def test_favorites_first(self):
        per = {"일반": 2}
        pools = {"일반": [mat("normal", {"장갑": 2}, order=0), mat("fav", {"장갑": 2}, tier=0, order=1)]}
        res = run({"need": {"장갑": 4}, "pools": pools, "perRow": per, "rows": empty_rows(2, per), "base": 2})
        self.assertEqual(picked(res, "일반"), ["fav"] * 2)

    def test_favorites_fill_free_slots_when_rows_are_fixed(self):
        # 다른 목표로 이미 14줄. 포실 50은 개량(8)보다 칸을 더 써도 즐겨찾기 범용(4) 13개로 채운다
        per = {"포문": 1}
        pools = {"포문": [mat("improved", {"포실": 8}, order=0), mat("fav", {"포실": 4}, tier=0, order=1)]}
        res = run({"need": {"포실": 50}, "pools": pools, "perRow": per, "rows": empty_rows(14, per), "base": 14})
        self.assertEqual(picked(res, "포문"), ["fav"] * 13)

    def test_material_order_over_count_when_rows_are_fixed(self):
        # 즐겨찾기가 아닌 재료끼리도 줄 수가 정해지면 개수가 아니라 설정한 재료 순서로 고른다
        per = {"포문": 1}
        for first, n in (("basic", 13), ("improved", 7)):
            stats = {"basic": {"포실": 4}, "improved": {"포실": 8}}
            pools = {"포문": [mat(first, stats[first], order=0),
                              mat(*[(k, v) for k, v in stats.items() if k != first][0], order=1)]}
            res = run({"need": {"포실": 50}, "pools": pools, "perRow": per, "rows": empty_rows(14, per), "base": 14})
            self.assertEqual(picked(res, "포문"), [first] * n)

    def test_favorites_do_not_add_rows(self):
        # 7줄로는 즐겨찾기만으로 못 채우므로 줄을 늘리지 않고 일반 재료를 섞는다
        per = {"포문": 1}
        pools = {"포문": [mat("improved", {"포실": 8}, order=0), mat("fav", {"포실": 4}, tier=0, order=1)]}
        res = run({"need": {"포실": 50}, "pools": pools, "perRow": per, "rows": [], "base": 7})
        self.assertEqual(res["rows"], 7)
        self.assertGreaterEqual(totals(res, pools)["포실"], 50)

    def test_kept_row_slots_and_kept_cash(self):
        # 직접 넣은 재료가 있는 줄은 빈 칸만 채운다. 3번째 줄에 직접 넣은 캐시가 있으면 그 줄은 캐시를 더 넣지 않는다
        per = {"일반": 2}
        pools = {"일반": [mat("normal", {"장갑": 2}), mat("cash", {"장갑": 3}, tier=2, order=1)]}
        rows = [{"free": {"일반": 2}, "cash": False}, {"free": {"일반": 1}, "cash": False},
                {"free": {"일반": 1}, "cash": True}]
        res = run({"need": {"장갑": 8}, "pools": pools, "perRow": per, "rows": rows, "base": 1})
        self.assertEqual(res["rows"], 3)
        self.assertEqual(res["cashRows"], 0)
        self.assertEqual([len(r["일반"]) for r in res["slots"]], [2, 1, 1])
        self.assertNotIn("cash", picked(res, "일반"))

    def test_no_row_cap_at_30(self):
        # 줄 30개를 넘어도 채운다(31줄부터 캐시 줄)
        per = {"일반": 2}
        pools = {"일반": [mat("normal", {"장갑": 1}), mat("cash", {"장갑": 1}, tier=2, order=1)]}
        res = run({"need": {"장갑": 64}, "pools": pools, "perRow": per, "rows": empty_rows(30, per), "base": 30})
        self.assertEqual(res["rows"], 32)
        self.assertEqual(res["left"], {})

    def test_unreachable(self):
        per = {"일반": 2}
        res = run({"need": {"조력": 4}, "pools": {"일반": [mat("a", {"장갑": 2})]}, "perRow": per,
                   "rows": empty_rows(1, per), "base": 1})
        self.assertEqual(res["unreachable"], ["조력"])
        self.assertEqual(res["rows"], 1)


if __name__ == "__main__":
    unittest.main()
