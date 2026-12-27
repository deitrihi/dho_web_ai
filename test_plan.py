# 할 일 계획의 함께 진행할 캐릭터(목록·저장·공개 계획에서 숨김·복사) 테스트 (DATABASE_URL의 Postgres 필요)
import json
import os
import re
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

BASE = "https://dho.test"


def make_user(sub):
    with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
        conn.execute("DELETE FROM users WHERE google_sub = %s", (sub,))
        return conn.execute("INSERT INTO users (google_sub, email, name) VALUES (%s, %s, %s) RETURNING id",
                            (sub, f"{sub}@example.com", sub)).fetchone()[0]


def make_character(user_id, name):
    with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
        aid = conn.execute("INSERT INTO game_accounts (user_id, name, email) VALUES (%s, 'acc', 'a@b.c') RETURNING id",
                           (user_id,)).fetchone()[0]
        return conn.execute("INSERT INTO game_characters (account_id, server, name, nation) "
                            "VALUES (%s, '헬레네', %s, '포르투갈') RETURNING id", (aid, name)).fetchone()[0]


class PlanCharacterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.b, cls.c = (make_user(f"test-sub-plan-{x}") for x in "abc")
        cls.char_a, cls.char_b = make_character(cls.a, "계획캐릭A"), make_character(cls.b, "계획캐릭B")
        cls.emails = {f"test-sub-plan-{x}@example.com" for x in "abc"}
        dho_webapp.ALLOWED_EMAILS.update(cls.emails)

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-plan-%'")  # 캐릭터·계획은 CASCADE
        dho_webapp.ALLOWED_EMAILS.difference_update(cls.emails)

    def client(self, user_id):
        c = dho_webapp.app.test_client()
        with c.session_transaction(base_url=BASE) as s:
            s["user_id"] = user_id
        return c

    def html(self, c, path):
        r = c.get(path, base_url=BASE)
        self.assertEqual(r.status_code, 200)
        return r.get_data(as_text=True)

    def plan_data(self, html):
        return json.loads(re.search(r'id="plan-config">(.*?)</script>', html, re.S).group(1))["data"]

    def save(self, c):
        r = c.post("/plan/save", base_url=BASE, json={"id": None, "title": "t", "is_public": True, "data": {
            "v": 1, "targets": [], "manual": [{"id": "x", "text": "할 일"}], "order": ["m:x"], "done": ["m:x"],
            "characters": [self.char_a], "char_done": {str(self.char_a): ["m:x"]}}})
        self.assertEqual(r.status_code, 200)
        return r.get_json()["id"]

    def test_lists_only_my_characters(self):
        html = self.html(self.client(self.a), "/plan/new")
        self.assertIn(f'id="plan-character-{self.char_a}"', html)
        self.assertNotIn("계획캐릭B", html)

    def test_no_characters_message(self):
        self.assertIn("등록한 캐릭터가 없습니다", self.html(self.client(self.c), "/plan/new"))

    def test_owner_gets_saved_characters(self):
        c = self.client(self.a)
        data = self.plan_data(self.html(c, f"/plan/{self.save(c)}"))
        self.assertEqual(data["characters"], [self.char_a])
        self.assertEqual(data["char_done"], {str(self.char_a): ["m:x"]})

    def test_hidden_from_other_viewers(self):
        plan_id = self.save(self.client(self.a))
        html = self.html(self.client(self.b), f"/plan/{plan_id}")
        self.assertNotIn("characters", self.plan_data(html))
        self.assertNotIn("char_done", self.plan_data(html))
        self.assertNotIn("data-plan-characters", html)

    def test_public_site_shows_own_characters(self):
        c = self.client(self.a)
        html = self.html(c, f"/public/plan/{self.save(c)}")
        self.assertIn(f'id="plan-character-{self.char_a}"', html)
        self.assertEqual(self.plan_data(html)["characters"], [self.char_a])

    def test_public_site_hides_from_others_and_anonymous(self):
        plan_id = self.save(self.client(self.a))
        for c in (self.client(self.b), dho_webapp.app.test_client()):
            html = self.html(c, f"/public/plan/{plan_id}")
            self.assertNotIn("characters", self.plan_data(html))
            self.assertNotIn("data-plan-characters", html)
        self.assertNotIn("data-plan-characters", self.html(dho_webapp.app.test_client(), "/public/plan/new"))

    def test_public_site_no_characters_has_no_settings_link(self):
        html = self.html(self.client(self.c), "/public/plan/new")
        self.assertIn("등록한 캐릭터가 없습니다", html)
        self.assertNotIn("계정 관리</a>", html)

    def test_copy_drops_done_and_characters(self):
        c = self.client(self.a)
        r = c.post(f"/plan/{self.save(c)}/copy", base_url=BASE)
        data = self.plan_data(self.html(c, r.headers["Location"]))
        self.assertNotIn("characters", data)
        self.assertNotIn("done", data)
        self.assertNotIn("char_done", data)

    # ---- 한눈에 보기의 행동 체크 ----
    def route(self, c, plan_id="", data=None):
        data = data or {"targets": [], "manual": [{"id": "x", "text": "할 일"}, {"id": "y", "text": "둘째"}], "order": ["m:x", "m:y"]}
        r = c.post("/plan/route", base_url=BASE, data={"id": plan_id, "title": "t", "data": json.dumps(data)})
        self.assertEqual(r.status_code, 200)
        return r.get_data(as_text=True)

    def test_route_checks_for_draft_and_own_plan(self):
        c = self.client(self.a)
        html = self.route(c)
        self.assertIn('data-route-check="m:x#1"', html)
        self.assertIn('data-route-check="m:y#1"', html)
        self.assertIn("plan-route-config", self.route(c, self.save(c)))

    def test_route_has_no_checks_for_others_plan(self):
        html = self.route(self.client(self.b), self.save(self.client(self.a)))
        self.assertNotIn("data-route-check=", html)
        self.assertNotIn("plan-route-config", html)

    def test_route_get_reads_saved_plan(self):
        plan_id = self.save(self.client(self.a))
        self.assertIn("char_done", self.html(self.client(self.a), f"/plan/route?id={plan_id}"))
        html = self.html(self.client(self.b), f"/plan/route?id={plan_id}")
        self.assertNotIn("char_done", html)  # 남의 공개 계획에는 캐릭터 정보를 내보내지 않는다
        self.assertNotIn("characters", html)
        self.assertEqual(self.client(self.a).get("/plan/route", base_url=BASE).status_code, 302)

    def test_route_get_private_plan_404(self):
        c = self.client(self.a)
        r = c.post("/plan/save", base_url=BASE, json={"id": None, "title": "t", "data": {"targets": []}})
        self.assertEqual(self.client(self.b).get(f"/plan/route?id={r.get_json()['id']}", base_url=BASE).status_code, 404)

    # ---- 캐릭터 완료 기록 ----
    STEPS = ["quest:1", "discovery:1", "quest:2", "quest:3", "m:x"]

    def records(self, c, add=None, remove=None, char=None):
        char = str(char or self.char_a)
        r = c.post("/plan/records", base_url=BASE, json={
            "steps": self.STEPS, "add": {char: add} if add else {}, "remove": {char: remove} if remove else {}})
        return r.status_code, (r.get_json(silent=True) or {}).get("records", {}).get(char)

    def rows(self):
        with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
            return conn.execute("SELECT category, item_id FROM character_completions WHERE character_id = %s ORDER BY 1, 2",
                                (self.char_a,)).fetchall()

    def need_quests(self):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM character_completions WHERE character_id = %s", (self.char_a,))
            if not conn.execute("SELECT 1 FROM refined.quest WHERE item_id = 1 AND name = '가상 왕의 땅'").fetchone():
                self.skipTest("dev/fake_data.py의 가상 퀘스트 없음")

    def test_records_add_links_discovery_and_remove(self):
        self.need_quests()
        c = self.client(self.a)
        self.assertEqual(self.records(c, add=["quest:1", "discovery:1", "quest:2"]),
                         (200, {"quest:1": [], "discovery:1": [["quest:1", "가상 왕의 땅"]], "quest:2": []}))
        self.assertEqual(self.rows(), [("quest", 1), ("quest", 2)])  # 발견물은 퀘스트로 완료되므로 따로 남기지 않는다
        self.assertEqual(self.records(c, remove=["quest:1", "discovery:1", "quest:2"]), (200, {}))
        self.assertEqual(self.rows(), [])

    def test_records_rejects_others_and_bad_input(self):
        self.need_quests()
        self.assertEqual(self.records(self.client(self.b), add=["quest:1"], char=self.char_a)[0], 404)
        self.assertEqual(self.records(self.client(self.a), add=["m:x"])[0], 400)
        self.assertEqual(self.records(self.client(self.a), add=["quest:999999999"])[0], 400)
        self.assertEqual(dho_webapp.app.test_client().post("/public/plan/records", base_url=BASE, json={}).status_code, 401)
        self.assertEqual(self.rows(), [])

    def test_recorded_quest_is_done_in_new_plan(self):
        self.need_quests()
        c = self.client(self.a)
        self.records(c, add=["quest:2"])
        out = c.post("/plan/compute", base_url=BASE, json={"targets": [{"key": "quest:3"}]}).get_json()
        self.assertEqual(out["records"][str(self.char_a)], {"quest:2": []})
        # 한눈에 보기는 완료한 퀘스트와 그 선행을 뺀 남은 단계만 잇는다
        html = self.route(c, data={"targets": [{"key": "quest:3"}], "characters": [self.char_a], "char_done": {}, "done": []})
        self.assertIn('data-route-check="quest:3#1"', html)
        self.assertNotIn('data-route-check="quest:2#1"', html)
        self.assertNotIn('data-route-check="quest:1#1"', html)

    # ---- 도시에서 할 일 ----
    def test_city_todos_in_route(self):
        self.need_quests()  # 가상 도시도 같은 파일에 있다
        c = self.client(self.a)
        step = c.post("/plan/compute", base_url=BASE, json={"targets": [{"key": "city:2"}]}).get_json()["steps"][0]
        self.assertEqual((step["kind"], step["note"], step["deps"]), ("도시", None, []))
        data = {"targets": [{"key": "city:2"}], "order": ["city:2"], "done": ["t:a"],
                "todos": {"city:2": [{"id": "a", "text": "교역품 매각"}, {"id": "b", "text": "선원 보충"}]}}
        html = self.route(c, data=data)
        self.assertIn('data-route-check="t:b"', html)
        self.assertNotIn('data-route-check="t:a"', html)  # 끝낸 할 일은 뺀다
        self.assertIn('"todos": ["t:a", "t:b"]', html)
        self.assertIn('data-route-check="city:2#1"', self.route(c, data={"targets": [{"key": "city:2"}]}))

    def test_new_plan_links_start_empty(self):
        html = self.html(self.client(self.a), "/plan")
        self.assertIn('href="/plan/new?new=1"', html)


if __name__ == "__main__":
    unittest.main()
