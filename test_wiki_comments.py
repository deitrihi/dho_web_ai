# wiki_comments.py의 위키 댓글 조회/작성(GraphQL 응답 처리) 테스트
import unittest
from unittest import mock

import wiki_comments
from wiki_comments import BotClient, CommentError


def resp(data):
    r = mock.Mock()
    r.json.return_value = data
    r.raise_for_status.return_value = None
    return r


LOGIN_OK = {"data": {"authentication": {"login": {"responseResult": {"succeeded": True}, "jwt": "tok"}}}}


def created(succeeded=True, message="", cid=7):
    return {"data": {"comments": {"create": {"responseResult": {"succeeded": succeeded, "message": message},
                                             "id": cid if succeeded else None}}}}


class HelpersTest(unittest.TestCase):
    def test_format_time_converts_utc_to_kst(self):
        self.assertEqual(wiki_comments.format_time("2026-11-08T15:30:00.000Z"), "2026-11-09 00:30")

    def test_format_time_bad_input_returned_as_is(self):
        self.assertEqual(wiki_comments.format_time("nope"), "nope")

    def test_validate_content(self):
        self.assertEqual(wiki_comments.validate_content("  hi \n"), "hi")
        with self.assertRaises(CommentError) as c:
            wiki_comments.validate_content("   ")
        self.assertEqual(c.exception.code, "empty")
        with self.assertRaises(CommentError) as c:
            wiki_comments.validate_content("x" * 2001)
        self.assertEqual(c.exception.code, "too_long")


class FetchCommentsTest(unittest.TestCase):
    @mock.patch("wiki_comments.requests.post")
    def test_maps_fields_and_path(self, post):
        post.return_value = resp({"data": {"comments": {"list": [
            {"id": 1, "render": "<p>a</p>", "authorName": "홍길동", "createdAt": "2026-11-08T00:00:00Z"},
        ]}}})
        out = wiki_comments.fetch_comments("http://w", "ship", 4086537)
        self.assertEqual(out, [{"id": 1, "author": "홍길동", "created": "2026-11-08 09:00", "html": "<p>a</p>"}])
        self.assertEqual(post.call_args.kwargs["json"]["variables"], {"locale": "ko", "path": "dho/ship/4086537"})
        self.assertNotIn("Authorization", post.call_args.kwargs["headers"])

    @mock.patch("wiki_comments.requests.post")
    def test_graphql_error_raises_unavailable(self, post):
        post.return_value = resp({"errors": [{"message": "Forbidden"}], "data": {"comments": {"list": None}}})
        with self.assertRaises(CommentError) as c:
            wiki_comments.fetch_comments("http://w", "ship", 1)
        self.assertEqual(c.exception.code, "unavailable")

    @mock.patch("wiki_comments.requests.post", side_effect=wiki_comments.requests.ConnectionError("down"))
    def test_connection_error_raises_unavailable(self, _post):
        with self.assertRaises(CommentError) as c:
            wiki_comments.fetch_comments("http://w", "ship", 1)
        self.assertEqual(c.exception.code, "unavailable")


class PostCommentTest(unittest.TestCase):
    @mock.patch("wiki_comments.requests.post")
    def test_success_returns_id_and_reuses_token(self, post):
        post.side_effect = [resp(LOGIN_OK), resp(created()), resp(created(cid=8))]
        bot = BotClient("http://w", "bot@x", "pw")
        self.assertEqual(bot.post_comment(42, " 안녕 "), 7)
        create_call = post.call_args_list[1]
        self.assertEqual(create_call.kwargs["json"]["variables"], {"pageId": 42, "content": "안녕"})
        self.assertEqual(create_call.kwargs["headers"], {"Authorization": "Bearer tok"})
        self.assertEqual(bot.post_comment(42, "또"), 8)
        self.assertEqual(post.call_count, 3)  # 두 번째는 로그인 없이

    @mock.patch("wiki_comments.requests.post")
    def test_min_delay_rejection_is_rate(self, post):
        msg = "Your administrator has set a time limit before you can post another comment. Try again later."
        post.side_effect = [resp(LOGIN_OK), resp(created(False, msg))]
        with self.assertRaises(CommentError) as c:
            BotClient("http://w", "bot@x", "pw").post_comment(42, "hi")
        self.assertEqual(c.exception.code, "rate")

    @mock.patch("wiki_comments.requests.post")
    def test_not_configured(self, post):
        with self.assertRaises(CommentError) as c:
            BotClient("http://w", None, None).post_comment(42, "hi")
        self.assertEqual(c.exception.code, "not_configured")
        post.assert_not_called()

    @mock.patch("wiki_comments.requests.post")
    def test_empty_content_rejected_before_any_request(self, post):
        with self.assertRaises(CommentError) as c:
            BotClient("http://w", "bot@x", "pw").post_comment(42, "  ")
        self.assertEqual(c.exception.code, "empty")
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
