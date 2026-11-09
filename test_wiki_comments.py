# wiki_comments.py의 위키 댓글 조회/작성(GraphQL 응답 처리) 테스트
import unittest
from datetime import datetime, timezone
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
        with self.assertRaises(CommentError) as c:
            wiki_comments.validate_content(" ㅋ ")  # Wiki.js가 2자 미만을 거절
        self.assertEqual(c.exception.code, "too_short")

    def test_wiki_author_name_marks_webapp(self):
        self.assertEqual(wiki_comments.wiki_author_name("홍길동"), "홍길동 (webapp)")

    def test_parse_time_accepts_datetime(self):
        naive = datetime(2026, 11, 8, 1, 2)
        self.assertEqual(wiki_comments.parse_time(naive), naive.replace(tzinfo=timezone.utc))


def t(hour):
    return datetime(2026, 11, 9, hour, tzinfo=timezone.utc)


class MergeCommentsTest(unittest.TestCase):
    def row(self, cid, user_id, hour, synced=True, render="<p>r</p>"):
        return {"id": cid, "user_id": user_id, "author": f"u{user_id}", "created_at": t(hour),
                "content": "원문", "render_html": render, "wiki_synced": synced}

    def wiki(self, cid, hour):
        return {"id": cid, "author": "위키사람", "created": "", "created_at": t(hour), "html": "<p>w</p>"}

    def test_merges_by_time_and_hides_mirrored_copies(self):
        out = wiki_comments.merge_comments(
            [self.row(1, 10, 3), self.row(2, 20, 1)],
            [self.wiki(100, 2), self.wiki(101, 3)],  # 101은 webapp 1번의 봇 사본
            {101}, user_id=10,
        )
        self.assertEqual([(c["kind"], c["id"]) for c in out], [("webapp", 2), ("wiki", 100), ("webapp", 1)])
        self.assertEqual([c["mine"] for c in out], [False, False, True])

    def test_unsynced_comment_shows_text_not_stale_render(self):
        out = wiki_comments.merge_comments([self.row(1, 10, 1, synced=False)], None, set(), None)
        self.assertIsNone(out[0]["html"])
        self.assertEqual(out[0]["text"], "원문")
        self.assertFalse(out[0]["mine"])  # 비로그인


class FetchCommentsTest(unittest.TestCase):
    @mock.patch("wiki_comments.requests.post")
    def test_maps_fields_and_path(self, post):
        post.return_value = resp({"data": {"comments": {"list": [
            {"id": 1, "render": "<p>a</p>", "authorName": "홍길동", "createdAt": "2026-11-08T00:00:00Z"},
        ]}}})
        out = wiki_comments.fetch_comments("http://w", "ship", 4086537)
        self.assertEqual(out, [{"id": 1, "author": "홍길동", "created": "2026-11-08 09:00",
                                "created_at": datetime(2026, 11, 8, tzinfo=timezone.utc), "html": "<p>a</p>"}])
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
        self.assertEqual(bot.post_comment(42, "또요"), 8)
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


class UpdateDeleteCommentTest(unittest.TestCase):
    @mock.patch("wiki_comments.requests.post")
    def test_update_returns_render(self, post):
        post.side_effect = [resp(LOGIN_OK), resp({"data": {"comments": {"update": {
            "responseResult": {"succeeded": True}, "render": "<p>new</p>"}}}})]
        self.assertEqual(BotClient("http://w", "bot@x", "pw").update_comment(5, " new "), "<p>new</p>")
        self.assertEqual(post.call_args.kwargs["json"]["variables"], {"id": 5, "content": "new"})

    @mock.patch("wiki_comments.requests.post")
    def test_delete_forbidden_is_failed(self, post):
        post.side_effect = [resp(LOGIN_OK), resp({"data": {"comments": {"delete": {
            "responseResult": {"succeeded": False, "message": "Forbidden"}}}}})]
        with self.assertRaises(CommentError) as c:
            BotClient("http://w", "bot@x", "pw").delete_comment(5)
        self.assertEqual(c.exception.code, "failed")


class ImageHelpersTest(unittest.TestCase):
    def test_folder_slugs_follow_wiki_folder_rules(self):
        self.assertEqual(wiki_comments.folder_slugs("ship", 4086537), ["dho", "ship", "4086537"])
        self.assertEqual(wiki_comments.folder_slugs("tradeGoods", 5), ["dho", "tradegoods", "5_"])

    def test_image_file_name(self):
        from datetime import datetime, timezone
        now = datetime(2026, 11, 8, 14, 3, 4, 56000, tzinfo=timezone.utc)
        self.assertEqual(wiki_comments.image_file_name("image/jpeg", now), "paste-20261108-230304-056.jpg")
        with self.assertRaises(CommentError) as c:
            wiki_comments.image_file_name("image/svg+xml")
        self.assertEqual(c.exception.code, "image_type")


def folders(*pairs):
    return resp({"data": {"assets": {"folders": [{"id": i, "slug": s} for i, s in pairs]}}})


class UploadImageTest(unittest.TestCase):
    @mock.patch("wiki_comments.requests.post")
    def test_creates_missing_folder_and_returns_absolute_markdown(self, post):
        ok = mock.Mock(ok=True)
        post.side_effect = [
            resp(LOGIN_OK),
            folders((1, "dho")),                      # dho 있음
            folders((2, "ship")),                     # ship 있음
            folders(),                                # 4086537 없음
            resp({"data": {"assets": {"createFolder": {"responseResult": {"succeeded": True}}}}}),
            folders((9, "4086537")),
            ok,                                       # /u 업로드
        ]
        md = BotClient("http://w", "bot@x", "pw").upload_image("ship", 4086537, b"PNG", "image/png", "https://wiki.example/")
        self.assertRegex(md, r"^!\[(paste-[\d-]+\.png)\]\(https://wiki\.example/dho/ship/4086537/\1\)$")
        upload = post.call_args_list[-1]
        self.assertEqual(upload.args[0], "http://w/u")
        self.assertEqual(upload.kwargs["files"][0], ("mediaUpload", (None, '{"folderId":9}')))
        self.assertEqual(upload.kwargs["headers"], {"Authorization": "Bearer tok"})

    @mock.patch("wiki_comments.requests.post")
    def test_rejects_large_and_svg_before_request(self, post):
        bot = BotClient("http://w", "bot@x", "pw")
        for data, mime, code in [(b"x" * (wiki_comments.MAX_IMAGE_BYTES + 1), "image/png", "image_too_large"),
                                 (b"<svg/>", "image/svg+xml", "image_type"), (b"", "image/png", "image_empty")]:
            with self.assertRaises(CommentError) as c:
                bot.upload_image("ship", 1, data, mime, "https://w")
            self.assertEqual(c.exception.code, code)
        post.assert_not_called()

    @mock.patch("wiki_comments.requests.post")
    def test_upload_http_error(self, post):
        post.side_effect = [resp(LOGIN_OK), folders((1, "dho")), folders((2, "ship")), folders((3, "10")),
                            mock.Mock(ok=False, status_code=403, text="Forbidden")]
        with self.assertRaises(CommentError) as c:
            BotClient("http://w", "bot@x", "pw").upload_image("ship", 10, b"x", "image/png", "https://w")
        self.assertEqual(c.exception.code, "upload_failed")


if __name__ == "__main__":
    unittest.main()
