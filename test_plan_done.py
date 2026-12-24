# 할 일 계획 완료 상태(static/plan_done.js, node로 부름) — 캐릭터 완료 기록 읽기, 체크·해제, 선행 자동 체크 테스트
import json
import shutil
import subprocess
import unittest
from pathlib import Path

MODULE = (Path(__file__).parent / "static" / "plan_done.js").resolve()
NODE = shutil.which("node")

# 퀘스트 1 → 발견물 1 → 퀘스트 2 → 퀘스트 3, 기록이 없는 아이템 단계 item은 퀘스트 3의 선행
STEPS = [
    {"key": "quest:1", "deps": [], "record": True},
    {"key": "discovery:1", "deps": ["quest:1"], "record": True},
    {"key": "quest:2", "deps": ["discovery:1"], "record": True},
    {"key": "item:1", "deps": [], "record": False},
    {"key": "quest:3", "deps": ["quest:2", "item:1"], "record": True},
]
ORDER = [s["key"] for s in STEPS]


def run(data, records, body):
    """body는 p(완료 상태), sent(보낸 요청), done()을 쓰는 async 코드. 서버는 보낸 대로 기록한다고 본다."""
    script = f"""
const {{createPlanDone}} = require({json.dumps(str(MODULE))});
const ORDER = {json.dumps(ORDER)}, sent = [], errors = [];
let server = {json.dumps(records)}, fail = false;
const p = createPlanDone({{data: {json.dumps(data)}, onChange() {{}}, onError(m) {{ errors.push(m); }},
  async post(add, remove) {{
    if (fail) throw new Error("500");
    sent.push({{add, remove}});
    for (const [c, ks] of Object.entries(remove)) ks.forEach((k) => delete server[c][k]);
    for (const [c, ks] of Object.entries(add)) ks.forEach((k) => {{ server[c][k] = []; }});
    return structuredClone(server);
  }}}});
p.setSteps({json.dumps(STEPS)}, structuredClone(server));
const done = () => ORDER.filter(p.isDone);
(async () => {{ const out = await (async () => {{ {body} }})(); process.stdout.write(JSON.stringify(out)); }})();
"""
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(out.stdout)


@unittest.skipUnless(NODE, "node 없음")
class PlanDoneTest(unittest.TestCase):
    def test_no_character_keeps_plan_checks_only(self):
        out = run({"done": []}, {}, 'p.toggle("quest:2", true); await p.settled(); return [done(), sent];')
        self.assertEqual(out, [["quest:1", "discovery:1", "quest:2"], []])

    def test_record_checks_step_and_its_prerequisites(self):
        out = run({"characters": [7]}, {"7": {"quest:2": []}}, "return [done(), sent];")
        self.assertEqual(out, [["quest:1", "discovery:1", "quest:2"], []])  # 보이기만 하고 기록을 만들지 않는다

    def test_check_records_only_missing_prerequisites(self):
        out = run({"characters": [7]}, {"7": {"discovery:1": [["quest:9", "다른 퀘스트"]]}},
                  'p.toggle("quest:3", true); await p.settled(); return [done(), sent, p.dump(ORDER).char_done];')
        self.assertEqual(out[0], ORDER)
        self.assertEqual([sorted(out[1][0]["add"]["7"]), out[1][0]["remove"]], [["quest:2", "quest:3"], {}])  # 안 한 퀘스트 1은 남기지 않는다
        self.assertEqual(out[2], {"7": ["item:1"]})  # 기록이 없는 단계만 계획에 둔다

    def test_all_characters_must_finish(self):
        out = run({"characters": [7, 8]}, {"7": {"quest:3": []}, "8": {"quest:1": []}},
                  'const a = done(); p.toggle("quest:2", true); await p.settled(); return [a, done(), sent];')
        self.assertEqual(out[0], ["quest:1"])
        self.assertEqual(out[1], ["quest:1", "discovery:1", "quest:2"])
        self.assertEqual(list(out[2][0]["add"]), ["8"])

    def test_uncheck_removes_dependents(self):
        out = run({"characters": [7]}, {"7": {"quest:1": [], "discovery:1": [["quest:1", "가"]], "quest:2": [], "quest:3": []}},
                  'const why = p.toggle("quest:1", false); await p.settled(); return [why, done(), sent[0].remove["7"].sort()];')
        self.assertEqual(out, [None, ["item:1"][:0], ["discovery:1", "quest:1", "quest:2", "quest:3"]])

    def test_uncheck_blocked_by_other_source(self):
        out = run({"characters": [7]}, {"7": {"quest:1": [], "discovery:1": [["quest:1", "가"]], "quest:2": []}},
                  'const why = p.toggle("discovery:1", false); await p.settled(); return [why, done(), sent];')
        self.assertEqual(out[0], {"step": "discovery:1", "source": "가", "character": 7})
        self.assertEqual(out[1:], [["quest:1", "discovery:1", "quest:2"], []])  # 아무것도 바꾸지 않는다

    def test_plan_only_checks_move_to_records(self):
        # 완료 기록에 반영하기 전에 저장한 계획
        out = run({"characters": [7], "char_done": {"7": ["quest:1", "item:1"]}}, {"7": {}},
                  "await p.settled(); return [done(), sent, p.dump(ORDER).char_done];")
        self.assertEqual(out, [["quest:1", "item:1"], [{"add": {"7": ["quest:1"]}, "remove": {}}], {"7": ["item:1"]}])

    def test_inherit_only_for_first_character(self):
        out = run({"done": ["quest:1", "item:1"]}, {"7": {}, "8": {}},
                  "const a = p.inheritable(7); p.setCharacters([7], a); await p.settled(); const b = p.inheritable(8);"
                  "p.setCharacters([7, 8], b); await p.settled(); return [a, b, done(), sent.length];")
        self.assertEqual(out, [["quest:1", "item:1"], [], [], 1])

    def test_failed_save_reverts(self):
        out = run({"characters": [7]}, {"7": {}},
                  'fail = true; p.toggle("quest:1", true); const a = done(); await p.settled(); return [a, done(), errors.length];')
        self.assertEqual(out, [["quest:1"], [], 1])

    # ---- 도시에 적은 할 일 ----
    CITY = """p.setSteps([{key: "city:1", deps: [], record: false, todos: ["t:a", "t:b"]}], structuredClone(server));
              const K = ["city:1", "t:a", "t:b", "t:c"]; const on = () => K.filter(p.isDone);"""

    def test_city_done_when_all_todos_done(self):
        for data, records in (({}, {}), ({"characters": [7]}, {"7": {}})):
            out = run(data, records, self.CITY + """
                p.toggle("t:a", true); const a = on(); p.toggle("t:b", true); const b = on();
                p.toggle("t:a", false); const c = on(); p.toggle("city:1", true); const d = on();
                p.toggle("city:1", false); return [a, b, c, d, on(), sent];""")
            self.assertEqual(out, [["t:a"], ["city:1", "t:a", "t:b"], ["t:b"], ["city:1", "t:a", "t:b"], [], []])

    def test_city_todos_added_and_removed(self):
        for data, records in (({}, {}), ({"characters": [7]}, {"7": {}})):
            out = run(data, records, self.CITY + """
                p.toggle("city:1", true); p.setTodos("city:1", ["t:a", "t:b", "t:c"]); const a = on();
                p.setTodos("city:1", ["t:a", "t:b"]); const b = on(); p.setTodos("city:1", []); return [a, b, on()[0]];""")
            self.assertEqual(out, [["t:a", "t:b"], ["city:1", "t:a", "t:b"], "city:1"])


if __name__ == "__main__":
    unittest.main()
