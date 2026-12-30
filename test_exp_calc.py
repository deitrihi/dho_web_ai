# 레벨업 계산(static/exp_calc.js, node로 부름) — 전투보고 경험치 식, 보정, 3레벨 제한, 보고 척수 테스트
import json
import shutil
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).parent
MODULE = (HERE / "static" / "exp_calc.js").resolve()
NODE = shutil.which("node")
LEVELS = json.loads((HERE / "exp_table.json").read_text(encoding="utf-8"))
NONE = {"event": 1, "tarot": 0, "pendant": 1, "mentor": 1}


def js(expr):
    tables = json.dumps({"me": [r["캐릭터"] for r in LEVELS.values()], "aide": [r["부관"] for r in LEVELS.values()]})
    script = (f"const m = require({json.dumps(str(MODULE))}), {{me, aide}} = {tables}, none = {json.dumps(NONE)};"
              f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


@unittest.skipUnless(NODE, "node 없음")
class ExpCalcTest(unittest.TestCase):
    def test_battle_exp_matches_article(self):
        # 인벤 글의 흑해(1척당 105) 값과 샌프란시스코(1척당 120.75) 값
        self.assertEqual(js("[70, 83, 107, 165, 170, 192, 200].map((n) => m.battleExp(105, n))"),
                         [11077, 13125, 22470, 43260, 44572, 50347, 62895])
        self.assertEqual(js("[193, 200].map((n) => m.battleExp(120.75, n))"), [58201, 72329])

    def test_battle_exp_boundaries(self):
        self.assertEqual(js("[0, 1, 50, 51, 100, 101, 150, 151, 199].map((n) => m.battleExp(100, n))"),
                         [0, 100, 5000, 7700, 15050, 20200, 30000, 37700, 49700])

    def test_bonus(self):
        self.assertEqual(js("m.bonusExp(4000, none)"), 4000)
        # 게임 표시: 3배 이벤트 +200%에 50% 펜던트를 쓰면 +250%
        self.assertEqual(js("m.bonusExp(4000, {event: 3, tarot: 0, pendant: 1.5, mentor: 1})"), 14000)
        # 2배 이벤트 +100%에 바다 +100%를 쓰면 +200%
        self.assertEqual(js("m.bonusExp(4000, {event: 2, tarot: 0, pendant: 2, mentor: 1})"), 12000)
        self.assertEqual(js("m.bonusExp(4000, {event: 1, tarot: 0, pendant: 1.3, mentor: 1})"), 5200)
        self.assertEqual(js("m.bonusExp(4000, {event: 4, tarot: 0.2, pendant: 1.3, mentor: 1.8})"), 32400)

    def test_level_up(self):
        # 50·51·52레벨 필요 경험치 52,020 + 56,784 + 61,798 = 170,602
        self.assertEqual(js("m.needs(me, 50, 20)"), [52000, 108784, 170582])
        self.assertEqual(js("m.levelUp(me, 50, 20, 51999)"), {"level": 50, "up": 0, "current": 52019, "lost": 0})
        self.assertEqual(js("m.levelUp(me, 50, 20, 52001)"), {"level": 51, "up": 1, "current": 1, "lost": 0})
        self.assertEqual(js("m.levelUp(me, 50, 20, 170582)"), {"level": 53, "up": 3, "current": 0, "lost": 0})
        self.assertEqual(js("m.levelUp(me, 50, 20, 200000)"), {"level": 53, "up": 3, "current": 0, "lost": 29418})
        self.assertEqual(js("m.levelUp(aide, 50, 0, 200000).up"), 0)

    def test_level_cap(self):
        self.assertEqual(js("m.levelUp(me, 94, 0, 900000)"), {"level": 95, "up": 1, "current": 0, "lost": 51650})

    def test_no_loss_level(self):
        lv = js("m.noLossLevel(me, 62895)")
        self.assertEqual(js(f"[{lv - 1}, {lv}].map((n) => m.levelUp(me, n, 0, 62895).lost > 0)"), [True, False])
        self.assertIsNone(js("m.noLossLevel(me, 1e9)"))

    def test_ships_for(self):
        self.assertEqual(js("m.shipsFor(105, none, 15803)"), 101)  # 100척은 15,802
        self.assertEqual(js("m.shipsFor(105, none, 62895)"), 200)
        self.assertIsNone(js("m.shipsFor(105, none, 62896)"))

    def test_battle_plan(self):
        p = js("m.battlePlan(me, 20, 0, 50, 105, none)")
        self.assertEqual([g["ships"] for g in p["groups"]], [92, 101, 113, 138, 151, 157, 184, 200, 182, 120])
        self.assertEqual((p["level"], p["reports"], p["groups"][7]["count"]), (50, 11, 2))
        self.assertEqual(p["groups"][0], {"ships": 92, "count": 1, "from": 20, "to": 23})
        self.assertIsNone(js("m.plan(me, 1, 0, 5, () => ({gain: 0}))"))

    def test_plan_matches_one_by_one(self):
        # 한꺼번에 센 횟수·버린 경험치가 한 번씩 보고한 것과 같다
        out = js("""[[me, 1, 0, 60, 4000], [me, 10, 5, 95, 62895], [aide, 3, 100, 40, 999], [me, 50, 0, 51, 52020]].map(([t, lv, cur, goal, gain]) => {
          let s = {level: lv, current: cur}, n = 0, lost = 0;
          while (s.level < goal) { s = m.levelUp(t, s.level, s.current, gain); n++; lost += s.lost; }
          const p = m.plan(t, lv, cur, goal, () => ({gain}));
          return [[n, lost, s.level], [p.reports, p.lost, p.level]];
        })""")
        for one, planned in out:
            self.assertEqual(one, planned)

    def test_battle_plan_uses_fewest_reports(self):
        # 매번 200척씩 보고하는 것(가장 적은 횟수)보다 횟수가 늘지 않는다
        out = js("""[45, 105].flatMap((per) => [1, 4].flatMap((event) => [[me, 1, 40], [me, 45, 70], [aide, 5, 45]].map(([t, lv, goal]) => {
          const b = {...none, event}, gain = m.bonusExp(m.battleExp(per, 200), b);
          return m.battlePlan(t, lv, 0, goal, per, b).reports - m.plan(t, lv, 0, goal, () => ({gain})).reports;
        })))""")
        self.assertEqual(out, [0] * 12)


if __name__ == "__main__":
    unittest.main()
