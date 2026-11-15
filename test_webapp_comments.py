# 항목 페이지 댓글(item_comments 원본 + 위키 봇 사본) 작성/수정/삭제·동기화 테스트 (DATABASE_URL의 Postgres 필요, 위키는 가짜)
import os
import unittest
from unittest import mock

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg
from psycopg.rows import dict_row

import dho_webapp
import wiki_comments
from wiki_comments import CommentError


class FakeBot:
    """위키 GraphQL 대신 — 댓글을 메모리에 둔다. fail=코드면 모든 호출이 그 코드로 실패."""

    email = password = "x"

    def __init__(self):
        self.comments: dict[int, str] = {}
        self.next_id = 9000
        self.fail = None
        self.calls = []

    def _check(self, op):
        self.calls.append(op)
        if self.fail:
            raise CommentError(self.fail)

    def post_comment(self, page_id, content):
        self._check("post")
        self.next_id += 1
        self.comments[self.next_id] = content
        return self.next_id

    def update_comment(self, cid, content):
        self._check("update")
        self.comments[cid] = content
        return f"<p>{content}</p>"

    def delete_comment(self, cid):
        self._check("delete")
        del self.comments[cid]


class FakeWikiDb:
    def __init__(self, bot):
        self.bot = bot
        self.names = {}

    def page_id(self, category, item_id):
        return 1

    def comment_exists(self, cid):
        return cid in self.bot.comments

    def set_author(self, cid, name, email):
        self.names[cid] = wiki_comments.wiki_author_name(name)
        return f"<p>{self.bot.comments[cid]}</p>"


class WebappCommentsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = psycopg.connect(dho_webapp.DATABASE_URL, row_factory=dict_row, autocommit=True)
        item = cls.conn.execute("SELECT category, item_id FROM items_core ORDER BY category, item_id LIMIT 1").fetchone()
        cls.category, cls.item_id = item["category"], item["item_id"]
        cls.users = []
        for sub, name in [("test-comment-a", "작성자A"), ("test-comment-b", "다른사람B")]:
            cls.users.append(cls.conn.execute(
                "INSERT INTO users (google_sub, email, name) VALUES (%s, %s, %s) "
                "ON CONFLICT (google_sub) DO UPDATE SET name = EXCLUDED.name RETURNING id",
                (sub, f"{sub}@example.com", name),
            ).fetchone()["id"])
        # 기존 webapp(/public 밖)은 허용 계정 전용(plan-public-page.md)
        cls.emails = {"test-comment-a@example.com", "test-comment-b@example.com"}
        dho_webapp.ALLOWED_EMAILS.update(cls.emails)

    @classmethod
    def tearDownClass(cls):
        cls.conn.execute("DELETE FROM item_comments WHERE user_id = ANY(%s)", (cls.users,))
        cls.conn.execute("DELETE FROM users WHERE id = ANY(%s)", (cls.users,))
        dho_webapp.ALLOWED_EMAILS.difference_update(cls.emails)
        cls.conn.close()

    def setUp(self):
        self.conn.execute("DELETE FROM item_comments WHERE user_id = ANY(%s)", (self.users,))
        self.bot = FakeBot()
        self.wiki = FakeWikiDb(self.bot)
        patches = [
            mock.patch.object(dho_webapp, "wiki_comment_bot", self.bot),
            mock.patch.object(dho_webapp, "wiki_comment_db", self.wiki),
            mock.patch.object(dho_webapp, "WIKI_DATABASE_URL", "fake"),
            mock.patch.object(dho_webapp.wiki_comments, "fetch_comments", return_value=[]),
            # 항목 페이지의 백그라운드 재시도는 테스트에서 끈다(필요한 테스트에서 직접 호출)
            mock.patch.object(dho_webapp, "retry_comment_sync"),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        self.client = dho_webapp.app.test_client()

    def login(self, idx):
        with self.client.session_transaction() as s:
            s["user_id"] = self.users[idx]

    def url(self, suffix=""):
        return f"/{self.category}/{self.item_id}{suffix}"

    def rows(self):
        return self.conn.execute(
            "SELECT * FROM item_comments WHERE user_id = ANY(%s) ORDER BY id", (self.users,)
        ).fetchall()

    def test_create_saves_owner_and_mirrors_to_wiki(self):
        self.login(0)
        r = self.client.post(self.url("/comments"), data={"content": " 첫 댓글 "})
        self.assertEqual(r.status_code, 302)
        [row] = self.rows()
        self.assertEqual((row["user_id"], row["content"], row["wiki_synced"]), (self.users[0], "첫 댓글", True))
        self.assertEqual(self.bot.comments[row["wiki_comment_id"]], "첫 댓글")
        self.assertEqual(self.wiki.names[row["wiki_comment_id"]], "작성자A (webapp)")
        self.assertIn(f"#comment-{row['id']}", r.headers["Location"])

    def test_owner_edits_and_deletes_with_wiki_copy(self):
        self.login(0)
        self.client.post(self.url("/comments"), data={"content": "처음"})
        [row] = self.rows()
        self.client.post(self.url(f"/comments/{row['id']}/edit"), data={"content": "고친 내용"})
        [row] = self.rows()
        self.assertEqual((row["content"], row["wiki_synced"], row["render_html"]), ("고친 내용", True, "<p>고친 내용</p>"))
        self.assertEqual(self.bot.comments[row["wiki_comment_id"]], "고친 내용")
        self.client.post(self.url(f"/comments/{row['id']}/delete"))
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.bot.comments, {})

    def test_other_user_cannot_edit_or_delete(self):
        self.login(0)
        self.client.post(self.url("/comments"), data={"content": "내 댓글"})
        [row] = self.rows()
        self.login(1)
        self.assertEqual(self.client.post(self.url(f"/comments/{row['id']}/edit"), data={"content": "남이 고침"}).status_code, 403)
        self.assertEqual(self.client.post(self.url(f"/comments/{row['id']}/delete")).status_code, 403)
        self.assertEqual(self.rows()[0]["content"], "내 댓글")

    def test_anonymous_is_sent_to_login(self):
        r = self.client.post(self.url("/comments"), data={"content": "익명"})
        self.assertEqual(r.status_code, 403)  # 기존 webapp은 허용 계정 전용 — 게이트에서 막힘
        self.assertEqual(self.rows(), [])

    def test_too_short_rejected(self):
        self.login(0)
        r = self.client.post(self.url("/comments"), data={"content": "ㅋ"})
        self.assertIn("comment_error=too_short", r.headers["Location"])
        self.assertEqual(self.rows(), [])

    def test_wiki_failure_keeps_comment_then_retry_syncs(self):
        self.login(0)
        self.bot.fail = "unavailable"
        self.client.post(self.url("/comments"), data={"content": "위키 다운 중"})
        [row] = self.rows()
        self.assertFalse(row["wiki_synced"])
        self.assertIsNone(row["wiki_comment_id"])
        page = self.client.get(self.url()).get_data(as_text=True)
        self.assertIn("위키 미반영", page)
        self.assertIn("위키 다운 중", page)

        self.bot.fail = None
        dho_webapp.sync_comments([row["id"]])
        [row] = self.rows()
        self.assertTrue(row["wiki_synced"])
        self.assertEqual(self.bot.comments[row["wiki_comment_id"]], "위키 다운 중")

    def test_delete_while_wiki_down_hides_now_and_removes_later(self):
        self.login(0)
        self.client.post(self.url("/comments"), data={"content": "지울 댓글"})
        [row] = self.rows()
        self.bot.fail = "unavailable"
        self.client.post(self.url(f"/comments/{row['id']}/delete"))
        [pending] = self.rows()
        self.assertIsNotNone(pending["deleted_at"])
        self.assertNotIn("지울 댓글", self.client.get(self.url()).get_data(as_text=True))
        self.bot.fail = None
        dho_webapp.sync_comments([row["id"]])
        self.assertEqual(self.rows(), [])
        self.assertEqual(self.bot.comments, {})

    def test_wiki_copy_removed_on_wiki_is_reposted_on_edit(self):
        self.login(0)
        self.client.post(self.url("/comments"), data={"content": "원래"})
        [row] = self.rows()
        self.bot.comments.clear()  # 위키 관리자가 사본을 지움
        self.client.post(self.url(f"/comments/{row['id']}/edit"), data={"content": "다시 올림"})
        [row2] = self.rows()
        self.assertNotEqual(row2["wiki_comment_id"], row["wiki_comment_id"])
        self.assertEqual(self.bot.comments[row2["wiki_comment_id"]], "다시 올림")

    def test_page_shows_edit_buttons_only_for_owner_and_hides_bot_copy(self):
        self.login(0)
        self.client.post(self.url("/comments"), data={"content": "보이는 댓글"})
        [row] = self.rows()
        wiki_list = [{"id": row["wiki_comment_id"], "author": "작성자A (webapp)", "created": "",
                      "created_at": row["created_at"], "html": "<p>사본</p>"}]
        with mock.patch.object(dho_webapp.wiki_comments, "fetch_comments", return_value=wiki_list):
            page = self.client.get(self.url()).get_data(as_text=True)
            self.assertNotIn("<p>사본</p>", page)
            self.assertIn(f'id="comment-edit-{row["id"]}"', page)
            self.login(1)
            page = self.client.get(self.url()).get_data(as_text=True)
            self.assertNotIn(f'id="comment-edit-{row["id"]}"', page)
            self.assertIn("보이는 댓글", page)

    def test_refined_edit_form_offers_image_paste(self):
        """정보 수정 화면 설명·텍스트 칸에 붙여넣기 업로드 주소가 걸린다(plan-edit-paste-image.md)."""
        row = self.conn.execute(
            "SELECT c.category, i.item_id FROM refined.categories c "
            "JOIN refined.fields f ON f.category = c.category AND f.column_type = 'text' "
            "JOIN items_core i ON i.category = c.category ORDER BY c.category, i.item_id LIMIT 1").fetchone()
        self.login(0)
        page = self.client.get(f"/{row['category']}/{row['item_id']}/edit").get_data(as_text=True)
        upload = f'data-image-url="/{row["category"]}/{row["item_id"]}/comments/image"'
        self.assertIn(f'name="description" rows="3" class="form-control" {upload}', page)
        self.assertGreaterEqual(page.count(upload), 2)  # 설명 + 텍스트 칸
        self.assertIn("comment_paste_image.js", page)

    def test_unchanged_multiline_fields_with_crlf_are_not_saved(self):
        """브라우저처럼 여러 줄 칸을 CRLF로 보내도 손대지 않은 칸은 수정본으로 저장하지 않는다."""
        import html
        import re
        row = self.conn.execute(
            "SELECT q.item_id FROM refined.quest q WHERE position(chr(10) in q.\"진행\") > 0 "
            "AND NOT EXISTS (SELECT 1 FROM refined.overrides o WHERE o.category = 'quest' AND o.item_id = q.item_id) "
            "ORDER BY q.item_id LIMIT 1").fetchone()
        if row is None:
            self.skipTest("여러 줄 '진행'이 있는 퀘스트 없음")
        url = f"/quest/{row['item_id']}/edit"
        self.login(0)
        page = self.client.get(url).get_data(as_text=True)
        form = {}
        for m in re.finditer(r'<input[^>]*name="([^"]+)"[^>]*type="text"[^>]*value="([^"]*)"', page):
            form[m[1]] = html.unescape(m[2])
        for m in re.finditer(r'<textarea[^>]*name="([^"]+)"[^>]*>(.*?)</textarea>', page, re.S):
            form[m[1]] = html.unescape(m[2]).replace("\n", "\r\n")
        for m in re.finditer(r'<select[^>]*name="([^"]+)".*?</select>', page, re.S):
            sel = re.search(r'<option value="([^"]*)" selected', m[0])
            form[m[1]] = html.unescape(sel[1]) if sel else ""
        self.assertTrue(any("\r\n" in v for v in form.values()))
        try:
            r = self.client.post(url, data=form)
            self.assertEqual(r.status_code, 302)
            saved = self.conn.execute("SELECT field FROM refined.overrides WHERE category = 'quest' AND item_id = %s",
                                      (row["item_id"],)).fetchall()
            self.assertEqual(saved, [])
        finally:
            self.conn.execute("DELETE FROM refined.overrides WHERE category = 'quest' AND item_id = %s", (row["item_id"],))


class TextWithImagesTest(unittest.TestCase):
    def test_only_wiki_asset_images_become_img(self):
        wiki = dho_webapp.WIKIJS_PUBLIC_URL.rstrip("/")
        html = dho_webapp.render_text_with_images(
            f"앞 <b>\n![paste-1.png]({wiki}/dho/ship/1/paste-1.png)\n![x](https://evil.example/a.png) 뒤")
        self.assertEqual(html, (
            f'앞 &lt;b&gt;\n<img src="{wiki}/dho/ship/1/paste-1.png" alt="paste-1.png" loading="lazy" '
            'class="img-fluid rounded d-block my-1">\n![x](https://evil.example/a.png) 뒤'))

    def test_attribute_injection_is_escaped(self):
        wiki = dho_webapp.WIKIJS_PUBLIC_URL.rstrip("/")
        html = dho_webapp.render_text_with_images(f'![a" onerror="x]({wiki}/a.png)')
        self.assertIn('alt="a&#34; onerror=&#34;x"', html)

    def test_refined_text_value_renders_image(self):
        wiki = dho_webapp.WIKIJS_PUBLIC_URL.rstrip("/")
        self.assertIn("<img ", dho_webapp.refined_json(f"![p]({wiki}/p.png)"))
        self.assertEqual(dho_webapp.refined_json("<그냥 글자>"), "&lt;그냥 글자&gt;")


if __name__ == "__main__":
    unittest.main()
