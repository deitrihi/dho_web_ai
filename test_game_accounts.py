# 설정 > 계정 관리(게임 계정·캐릭터) 추가/수정/삭제·조회 테스트 (DATABASE_URL의 Postgres 필요)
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


def make_user(sub):
    with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
        return conn.execute(
            "INSERT INTO users (google_sub, email, name) VALUES (%s, %s, %s) "
            "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id",
            (sub, f"{sub}@example.com", sub),
        ).fetchone()[0]


def q(sql, params=()):
    with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
        return conn.execute(sql, params).fetchall()


class GameAccountsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = make_user("test-sub-game-a")
        cls.b = make_user("test-sub-game-b")
        cls.emails = {"test-sub-game-a@example.com", "test-sub-game-b@example.com"}
        dho_webapp.ALLOWED_EMAILS.update(cls.emails)
        with dho_webapp.app.test_request_context(base_url=BASE):
            cls.nations = dho_webapp.game_nations(dho_webapp.get_db())

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-game-%'")  # 게임 계정·캐릭터는 CASCADE
        dho_webapp.ALLOWED_EMAILS.difference_update(cls.emails)

    def setUp(self):
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM game_accounts WHERE user_id IN (%s, %s)", (self.a, self.b))

    def client(self, user_id=None):
        c = dho_webapp.app.test_client()
        if user_id:
            with c.session_transaction(base_url=BASE) as s:
                s["user_id"] = user_id
        return c

    def post(self, c, path, **data):
        return c.post(path, data=data, base_url=BASE)

    def add_account(self, c, name="본계정", email="main@example.com"):
        self.assertEqual(self.post(c, "/settings/account/accounts", name=name, email=email).status_code, 302)
        return q("SELECT id FROM game_accounts WHERE name = %s ORDER BY id DESC LIMIT 1", (name,))[0][0]

    def add_character(self, c, account_id, server="헬레네", name="선장", nation=None):
        return self.post(c, "/settings/account/characters", account_id=str(account_id), server=server,
                         name=name, nation=nation or self.nations[0])

    def test_nations_from_db(self):
        self.assertIn("포르투갈", self.nations)
        self.assertEqual(len(self.nations), len(set(self.nations)))

    def test_account_character_crud(self):
        c = self.client(self.a)
        acc = self.add_account(c)
        self.assertEqual(q("SELECT user_id, email FROM game_accounts WHERE id = %s", (acc,)), [(self.a, "main@example.com")])

        self.assertEqual(self.add_character(c, acc, name="선장A").status_code, 302)
        ch = q("SELECT id FROM game_characters WHERE account_id = %s", (acc,))[0][0]
        r = self.post(c, f"/settings/account/characters/{ch}/edit", server="폴라리스", name="선장B", nation=self.nations[1])
        self.assertEqual(r.status_code, 302)
        self.assertEqual(q("SELECT server, name, nation FROM game_characters WHERE id = %s", (ch,)),
                         [("폴라리스", "선장B", self.nations[1])])

        self.assertEqual(self.post(c, f"/settings/account/accounts/{acc}/edit", name="부계정", email="sub@example.com").status_code, 302)
        self.assertEqual(q("SELECT name, email FROM game_accounts WHERE id = %s", (acc,)), [("부계정", "sub@example.com")])

        self.assertEqual(self.post(c, f"/settings/account/characters/{ch}/delete").status_code, 302)
        self.assertEqual(q("SELECT count(*) FROM game_characters WHERE id = %s", (ch,))[0][0], 0)

        # 계정을 지우면 캐릭터도 같이 지워진다
        self.add_character(c, acc, name="선장C")
        self.assertEqual(self.post(c, f"/settings/account/accounts/{acc}/delete").status_code, 302)
        self.assertEqual(q("SELECT count(*) FROM game_characters WHERE account_id = %s", (acc,))[0][0], 0)

    def test_invalid_input_rejected(self):
        c = self.client(self.a)
        self.assertEqual(self.post(c, "/settings/account/accounts", name="", email="a@example.com").status_code, 400)
        self.assertEqual(self.post(c, "/settings/account/accounts", name="계정", email="no-at").status_code, 400)
        acc = self.add_account(c)
        self.assertEqual(self.add_character(c, acc, server="없는서버").status_code, 400)
        self.assertEqual(self.add_character(c, acc, nation="없는국가").status_code, 400)
        self.assertEqual(self.add_character(c, acc, name="   ").status_code, 400)
        self.assertEqual(q("SELECT count(*) FROM game_characters WHERE account_id = %s", (acc,))[0][0], 0)

    def test_other_users_data_blocked(self):
        a, b = self.client(self.a), self.client(self.b)
        acc = self.add_account(a)
        self.add_character(a, acc)
        ch = q("SELECT id FROM game_characters WHERE account_id = %s", (acc,))[0][0]
        self.assertEqual(self.add_character(b, acc, name="남의계정").status_code, 404)
        self.assertEqual(self.post(b, f"/settings/account/accounts/{acc}/edit", name="x", email="x@example.com").status_code, 404)
        self.assertEqual(self.post(b, f"/settings/account/accounts/{acc}/delete").status_code, 404)
        self.assertEqual(self.post(b, f"/settings/account/characters/{ch}/edit", server="헬레네", name="x", nation=self.nations[0]).status_code, 404)
        self.assertEqual(self.post(b, f"/settings/account/characters/{ch}/delete").status_code, 404)
        self.assertEqual(q("SELECT name FROM game_characters WHERE id = %s", (ch,)), [("선장",)])
        # 다른 사용자 화면에는 안 보인다
        self.assertNotIn("main@example.com", b.get("/settings/account", base_url=BASE).get_data(as_text=True))

    def test_anonymous_post_forbidden(self):
        self.assertEqual(self.post(self.client(), "/settings/account/accounts", name="x", email="x@example.com").status_code, 403)

    def test_views_by_account_and_server(self):
        c = self.client(self.a)
        acc1 = self.add_account(c, name="계정하나", email="one@example.com")
        acc2 = self.add_account(c, name="계정둘", email="two@example.com")
        self.add_character(c, acc1, server="헬레네", name="헬레네캐릭")
        self.add_character(c, acc2, server="에이레네", name="에이레네캐릭")

        by_account = c.get("/settings/account", base_url=BASE).get_data(as_text=True)
        self.assertIn("계정하나", by_account)
        self.assertIn("one@example.com", by_account)
        self.assertLess(by_account.index("계정하나"), by_account.index("헬레네캐릭"))
        self.assertLess(by_account.index("헬레네캐릭"), by_account.index("계정둘"))
        self.assertLess(by_account.index("계정둘"), by_account.index("에이레네캐릭"))

        by_server = c.get("/settings/account?view=server", base_url=BASE).get_data(as_text=True)
        self.assertNotIn("계정 추가", by_server)
        self.assertLess(by_server.index("헬레네캐릭"), by_server.index("에이레네캐릭"))
        # 서버별 화면에서는 캐릭터 옆에 소속 계정이 나온다
        self.assertLess(by_server.index("헬레네캐릭"), by_server.index("계정하나"))

        # 서버별 화면에서 저장하면 서버별 화면으로 돌아온다
        r = self.post(c, "/settings/account/accounts", name="셋", email="three@example.com", view="server")
        self.assertEqual(r.headers["Location"], "/settings/account?view=server")


if __name__ == "__main__":
    unittest.main()
