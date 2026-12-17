# 외부 개발자용 JSON API(/api/v1)와 API 키 발급·폐기 테스트 (DATABASE_URL의 Postgres 필요)
import os
import re
import unittest

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

BASE = "https://dho.test"
TEST_KEY_NAME = "test-api-key"


def q(sql, args=()):
    with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
        return conn.execute(sql, args).fetchall()


def make_user(sub, email):
    with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
        return conn.execute(
            "INSERT INTO users (google_sub, email, name) VALUES (%s, %s, %s) "
            "ON CONFLICT (google_sub) DO UPDATE SET email = EXCLUDED.email RETURNING id",
            (sub, email, sub),
        ).fetchone()[0]


def make_key(name=TEST_KEY_NAME):
    key = dho_webapp.API_KEY_PREFIX + "test-" + os.urandom(8).hex()
    with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
        conn.execute("INSERT INTO api_keys (name, key_hash, key_prefix) VALUES (%s, %s, %s)",
                     (name, dho_webapp.hash_api_key(key), key[:10]))
    return key


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.key = make_key()
        cls.editor = make_user("test-sub-api-editor", "api-editor@example.com")
        cls.viewer = make_user("test-sub-api-viewer", "api-viewer@example.com")
        dho_webapp.ALLOWED_EMAILS.add("api-editor@example.com")
        cls.recipe = q("SELECT item_id FROM items_core WHERE category = 'recipe' ORDER BY item_id LIMIT 1 OFFSET 50")[0][0]
        cls.ships = [r[0] for r in q("SELECT item_id FROM items_core WHERE category = 'ship' ORDER BY item_id LIMIT 2")]
        cls.quests = [r[0] for r in q("SELECT item_id FROM refined.quest_route ORDER BY item_id LIMIT 2")]

    @classmethod
    def tearDownClass(cls):
        dho_webapp.ALLOWED_EMAILS.discard("api-editor@example.com")
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("DELETE FROM api_keys WHERE name LIKE 'test-api-%'")
            conn.execute("DELETE FROM users WHERE google_sub LIKE 'test-sub-api-%'")

    def get(self, path, key=None):
        c = dho_webapp.app.test_client()
        return c.get("/api/v1" + path, base_url=BASE, headers={"Authorization": f"Bearer {key or self.key}"})

    def ok(self, path):
        r = self.get(path)
        self.assertEqual(r.status_code, 200, (path, r.get_data(as_text=True)[:300]))
        self.assertEqual(r.mimetype, "application/json")
        return r.get_json()

    def test_requires_valid_key(self):
        c = dho_webapp.app.test_client()
        for headers in ({}, {"Authorization": "Bearer nope"}, {"Authorization": "Bearer test-admin-token"}):
            r = c.get("/api/v1/categories", base_url=BASE, headers=headers)
            self.assertEqual(r.status_code, 401, headers)  # 로그인 리다이렉트가 아니라 401 JSON
            self.assertIn("error", r.get_json())

    def test_revoked_key_rejected_and_last_used_set(self):
        key = make_key("test-api-revoke")
        self.assertEqual(self.get("/categories", key).status_code, 200)
        [(used,)] = q("SELECT last_used_at FROM api_keys WHERE key_hash = %s", (dho_webapp.hash_api_key(key),))
        self.assertIsNotNone(used)
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("UPDATE api_keys SET revoked_at = now() WHERE key_hash = %s", (dho_webapp.hash_api_key(key),))
        self.assertEqual(self.get("/categories", key).status_code, 401)

    def test_chat_scope_key_rejected(self):
        key = make_key("test-api-chat-scope")
        with psycopg.connect(dho_webapp.DATABASE_URL, autocommit=True) as conn:
            conn.execute("UPDATE api_keys SET scope = 'chat' WHERE key_hash = %s", (dho_webapp.hash_api_key(key),))
        self.assertEqual(self.get("/categories", key).status_code, 403)

    def test_categories_and_items(self):
        cats = {c["category"]: c for c in self.ok("/categories")["categories"]}
        self.assertGreater(cats["recipe"]["count"], 0)
        page = self.ok("/categories/recipe/items?per_page=500&page=2")
        self.assertEqual(page["per_page"], dho_webapp.API_PER_PAGE_MAX)
        self.assertEqual(len(page["items"]), dho_webapp.API_PER_PAGE_MAX)
        self.assertEqual(page["total"], cats["recipe"]["count"])
        name = page["items"][0]["name"]
        found = self.ok(f"/categories/recipe/items?q={name}")
        self.assertIn(name, [i["name"] for i in found["items"]])
        self.assertEqual(self.get("/categories/nope/items").status_code, 404)

    def test_item_detail(self):
        item = self.ok(f"/items/recipe/{self.recipe}")
        self.assertEqual(item["item_id"], self.recipe)
        self.assertTrue(item["refined"])
        self.assertEqual(item["fields"]["item_id"], self.recipe)
        self.assertTrue(item["attrs"] or item["tables"])
        self.assertIn("backlinks", item)
        r = self.get("/items/recipe/999999999")
        self.assertEqual((r.status_code, "error" in r.get_json()), (404, True))

    def test_search(self):
        self.assertEqual(self.get("/search").status_code, 400)
        res = self.ok("/search?q=" + q("SELECT name FROM items_core WHERE category = 'ship' AND item_id = %s",
                                          (self.ships[0],))[0][0])
        self.assertGreater(res["total"], 0)

    def test_compare(self):
        data = self.ok(f"/compare?items=ship:{self.ships[0]},ship:{self.ships[1]}")
        self.assertEqual([i["item_id"] for i in data["items"]], self.ships)
        row = data["sections"][0]["rows"][0]
        self.assertIsInstance(row["max"], list)  # set → 목록
        self.assertEqual(len(row["cells"]), 2)

    def test_recipe_produce_matches_page_and_does_not_save_ends(self):
        city = self.ok(f"/recipes/{self.recipe}/produce")["start_options"][0]
        r = self.get(f"/recipes/{self.recipe}/produce?count=3&start={city}")
        data = r.get_json()
        self.assertEqual((data["count"], data["start"]), (3, city))
        self.assertTrue(data["tree"])
        self.assertNotIn("hidden_have", data)
        self.assertTrue(all(re.fullmatch(r"[A-Za-z]+:\d+", k) for k in data["recipe"]["yields"]))  # 튜플 키 → "카테고리:id"
        self.assertIsNone(r.headers.get("Set-Cookie"))  # 화면과 달리 출발 도시를 쿠키에 남기지 않는다
        self.assertEqual(self.get("/recipes/999999999/produce").status_code, 404)

    def test_produce_cart(self):
        data = self.ok(f"/produce?items={self.recipe}&count_{self.recipe}=2")
        self.assertEqual([(e["recipe"]["item_id"], e["count"]) for e in data["entries"]], [(self.recipe, 2)])
        self.assertIn("route", data)

    def test_quest_route_and_combo(self):
        guide = self.ok(f"/quests/{self.quests[0]}/route")
        self.assertEqual(guide["quest"]["item_id"], self.quests[0])
        self.assertIn("stops", guide)
        self.assertEqual(self.get("/quests/999999999/route").status_code, 404)
        combo = self.ok(f"/quests/route?items={self.quests[0]},{self.quests[1]}&return=1")
        self.assertEqual([g["quest"]["item_id"] for g in combo["guides"]], self.quests)
        self.assertTrue(combo["back"])

    def test_docs_open_without_login(self):
        r = dho_webapp.app.test_client().get("/api/docs", base_url=BASE)
        self.assertEqual(r.status_code, 200)
        self.assertIn("/api/v1", r.get_data(as_text=True))

    def test_key_issue_and_revoke_from_settings(self):
        viewer = self.client(self.viewer)
        self.assertEqual(viewer.get("/settings/api-keys", base_url=BASE).status_code, 302)  # 허용 계정 전용
        self.assertEqual(viewer.post("/settings/api-keys", data={"name": "test-api-x"}, base_url=BASE).status_code, 403)
        editor = self.client(self.editor)
        r = editor.post("/settings/api-keys", data={"name": "test-api-issued"}, base_url=BASE)
        self.assertEqual(r.status_code, 302)
        page = editor.get("/settings/api-keys", base_url=BASE).get_data(as_text=True)
        key = re.search(r"(dho_[A-Za-z0-9_-]{40,})", page).group(1)
        self.assertEqual(self.get("/categories", key).status_code, 200)
        self.assertNotIn(key, editor.get("/settings/api-keys", base_url=BASE).get_data(as_text=True))  # 한 번만 보여준다
        [(key_id,)] = q("SELECT id FROM api_keys WHERE name = 'test-api-issued'")
        editor.post(f"/settings/api-keys/{key_id}/revoke", base_url=BASE)
        self.assertEqual(self.get("/categories", key).status_code, 401)
        # 챗봇 키는 발급자가 대화 주인
        editor.post("/settings/api-keys", data={"name": "test-api-chat-issued", "scope": "chat"}, base_url=BASE)
        self.assertEqual(q("SELECT scope, created_by FROM api_keys WHERE name = 'test-api-chat-issued'"), [("chat", self.editor)])
        self.assertEqual(editor.post("/settings/api-keys", data={"name": "test-api-bad", "scope": "x"}, base_url=BASE).status_code, 400)

    def client(self, user_id):
        c = dho_webapp.app.test_client()
        with c.session_transaction(base_url=BASE) as s:
            s["user_id"] = user_id
        return c


if __name__ == "__main__":
    unittest.main()
