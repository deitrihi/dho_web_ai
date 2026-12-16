# 캐릭터별 완료 체크(저장·권한·연결 완료 표시) 테스트 (DATABASE_URL의 Postgres와 정제 데이터 필요)
import os
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

BASE = "https://dho.test"


def q(sql, params=()):
    with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
        return conn.execute(sql, params).fetchall()


def make_character(sub, name):
    with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
        uid = conn.execute(
            "INSERT INTO users (google_sub, email, name) VALUES (%s, %s, %s) "
            "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id",
            (sub, f"{sub}@example.com", sub),
        ).fetchone()[0]
        conn.execute("DELETE FROM game_accounts WHERE user_id = %s", (uid,))
        aid = conn.execute("INSERT INTO game_accounts (user_id, name, email) VALUES (%s, 'acc', 'a@b.c') RETURNING id",
                           (uid,)).fetchone()[0]
        cid = conn.execute("INSERT INTO game_characters (account_id, server, name, nation) "
                           "VALUES (%s, '헬레네', %s, '포르투갈') RETURNING id", (aid, name)).fetchone()[0]
        return uid, cid


class CompletionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a, cls.char_a = make_character("test-sub-done-a", "캐릭A")
        cls.b, cls.char_b = make_character("test-sub-done-b", "캐릭B")
        cls.emails = {"test-sub-done-a@example.com", "test-sub-done-b@example.com"}
        dho_webapp.ALLOWED_EMAILS.update(cls.emails)
        cls.quest, cls.disc = q('SELECT item_id, "발견물" FROM refined.quest WHERE "발견물" IS NOT NULL ORDER BY item_id LIMIT 1')[0]
        cls.quest_name = q("SELECT name FROM items_core WHERE category = 'quest' AND item_id = %s", (cls.quest,))[0][0]
        cls.theme, = q('SELECT "테마" FROM refined.legacy GROUP BY 1 HAVING count(*) >= 2 ORDER BY 1 LIMIT 1')[0]
        cls.legacies = [r[0] for r in q('SELECT item_id FROM refined.legacy WHERE "테마" = %s ORDER BY item_id', (cls.theme,))]
        cls.album, cls.tmap = q(
            "SELECT a.item_id, (e->'아이템'->>'item_id')::int FROM refined.\"memorialAlbum\" a, jsonb_array_elements(a.\"항목\") e "
            "WHERE e->'아이템'->>'category' = 'treasureMap' ORDER BY 1, 2 LIMIT 1")[0]
        cls.rescue_aide, = q('SELECT item_id FROM refined.aide WHERE "구조" ORDER BY item_id LIMIT 1')[0]
        cls.plain_aide, = q('SELECT item_id FROM refined.aide WHERE NOT "구조" ORDER BY item_id LIMIT 1')[0]
        cls.job, = q("SELECT item_id FROM refined.job ORDER BY item_id LIMIT 1")[0]

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-done-%'")  # 계정·캐릭터·완료는 CASCADE
        dho_webapp.ALLOWED_EMAILS.difference_update(cls.emails)

    def setUp(self):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM character_completions WHERE character_id IN (%s, %s)", (self.char_a, self.char_b))

    def client(self, user_id=None):
        c = dho_webapp.app.test_client()
        if user_id:
            with c.session_transaction(base_url=BASE) as s:
                s["user_id"] = user_id
        return c

    def toggle(self, c, category, item_id, done, character_id=None):
        return c.post("/completions", base_url=BASE, json={
            "character_id": character_id or self.char_a, "category": category, "item_id": item_id, "done": done})

    def page(self, c, category, item_id):
        r = c.get(f"/{category}/{item_id}", base_url=BASE)
        self.assertEqual(r.status_code, 200)
        return r.get_data(as_text=True)

    def checkbox(self, html):
        """캐릭A 체크박스 태그."""
        start = html.index(f'id="completion-{self.char_a}"')
        return html[html.rindex("<input", 0, start):html.index(">", start)]

    def test_anonymous_blocked(self):
        c = self.client()
        self.assertNotIn("completion-modal", c.get(f"/quest/{self.quest}", base_url=BASE).get_data(as_text=True))
        self.assertEqual(self.toggle(c, "quest", self.quest, True).status_code, 403)  # gate_full_site가 먼저 막는다

    def test_no_button_on_other_category(self):
        html = self.page(self.client(self.a), "city", q("SELECT item_id FROM items_core WHERE category = 'city' LIMIT 1")[0][0])
        self.assertNotIn("completion-modal", html)

    def test_quest_check_and_discovery_follows(self):
        c = self.client(self.a)
        self.assertIn("data-completion-count>0/1<", self.page(c, "quest", self.quest))
        self.assertEqual(self.toggle(c, "quest", self.quest, True).status_code, 204)
        self.toggle(c, "quest", self.quest, True)  # 두 번 체크해도 한 줄
        self.assertEqual(q("SELECT count(*) FROM character_completions WHERE character_id = %s", (self.char_a,))[0][0], 1)
        self.assertIn("data-completion-count>1/1<", self.page(c, "quest", self.quest))

        html = self.page(c, "discovery", self.disc)
        self.assertIn("data-completion-count>1/1<", html)
        self.assertIn(self.quest_name, html)
        self.assertIn("disabled", self.checkbox(html))  # 출처로 완료 — 여기서는 못 푼다

        # 해제하면 발견물도 같이 풀린다
        self.toggle(c, "quest", self.quest, False)
        html = self.page(c, "discovery", self.disc)
        self.assertIn("data-completion-count>0/1<", html)
        self.assertNotIn("disabled", self.checkbox(html))

    def test_discovery_check_does_not_complete_quest(self):
        c = self.client(self.a)
        self.toggle(c, "discovery", self.disc, True)
        self.assertIn("data-completion-count>0/1<", self.page(c, "quest", self.quest))

    def test_theme_to_legacy_and_all_legacies_to_theme(self):
        c = self.client(self.a)
        self.toggle(c, "legacyTheme", self.theme, True)
        self.assertIn("data-completion-count>1/1<", self.page(c, "legacy", self.legacies[0]))
        disc = q('SELECT "발견물" FROM refined.legacy WHERE item_id = %s', (self.legacies[0],))[0][0]
        self.assertIn("data-completion-count>1/1<", self.page(c, "discovery", disc))  # 테마 → 레거시 → 발견물

        self.toggle(c, "legacyTheme", self.theme, False)
        for lid in self.legacies[:-1]:
            self.toggle(c, "legacy", lid, True)
        self.assertIn("data-completion-count>0/1<", self.page(c, "legacyTheme", self.theme))
        self.toggle(c, "legacy", self.legacies[-1], True)
        html = self.page(c, "legacyTheme", self.theme)
        self.assertIn("data-completion-count>1/1<", html)
        self.assertIn(f"레거시 {len(self.legacies)}개를 모두 완료", html)

    def test_album_to_treasure_map(self):
        c = self.client(self.a)
        self.toggle(c, "memorialAlbum", self.album, True)
        self.assertIn("data-completion-count>1/1<", self.page(c, "treasureMap", self.tmap))

    def test_aide_rescue(self):
        # 구조 칸이 예인 부관만 '구조' 버튼(plan-rescue-jobchange.md)
        c = self.client(self.a)
        html = self.page(c, "aide", self.rescue_aide)
        self.assertIn("data-completion-count>0/1<", html)
        self.assertIn("구조 캐릭터</h2>", html)
        self.assertEqual(self.toggle(c, "aide", self.rescue_aide, True).status_code, 204)
        self.assertIn("data-completion-count>1/1<", self.page(c, "aide", self.rescue_aide))
        self.toggle(c, "aide", self.rescue_aide, False)
        self.assertIn("data-completion-count>0/1<", self.page(c, "aide", self.rescue_aide))

    def test_aide_not_rescue_has_no_button(self):
        c = self.client(self.a)
        self.assertNotIn("completion-modal", self.page(c, "aide", self.plain_aide))
        self.assertEqual(self.toggle(c, "aide", self.plain_aide, True).status_code, 404)
        self.assertEqual(q("SELECT count(*) FROM character_completions WHERE character_id = %s", (self.char_a,))[0][0], 0)

    def test_job_change(self):
        c = self.client(self.a)
        html = self.page(c, "job", self.job)
        self.assertIn("전직 캐릭터</h2>", html)
        self.assertEqual(self.toggle(c, "job", self.job, True).status_code, 204)
        self.assertIn("data-completion-count>1/1<", self.page(c, "job", self.job))
        # 다른 카테고리 완료와 섞이지 않는다
        self.assertIn("data-completion-count>0/1<", self.page(c, "quest", self.quest))

    def test_other_users_character_404(self):
        c = self.client(self.b)
        self.assertEqual(self.toggle(c, "quest", self.quest, True, character_id=self.char_a).status_code, 404)
        self.assertEqual(q("SELECT count(*) FROM character_completions WHERE character_id = %s", (self.char_a,))[0][0], 0)
        # 남의 캐릭터는 목록에도 없다
        self.assertNotIn("캐릭A", self.page(c, "quest", self.quest))

    def test_bad_input(self):
        c = self.client(self.a)
        self.assertEqual(self.toggle(c, "city", self.quest, True).status_code, 400)
        self.assertEqual(self.toggle(c, "quest", self.quest, "yes").status_code, 400)
        self.assertEqual(self.toggle(c, "quest", 999999999, True).status_code, 404)

    def test_no_characters_message(self):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            uid = conn.execute("INSERT INTO users (google_sub, email, name) VALUES ('test-sub-done-c', 'test-sub-done-c@example.com', 'c') "
                               "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id").fetchone()[0]
        dho_webapp.ALLOWED_EMAILS.add("test-sub-done-c@example.com")
        try:
            html = self.page(self.client(uid), "quest", self.quest)
            self.assertIn("등록한 캐릭터가 없습니다", html)
        finally:
            dho_webapp.ALLOWED_EMAILS.discard("test-sub-done-c@example.com")


if __name__ == "__main__":
    unittest.main()
