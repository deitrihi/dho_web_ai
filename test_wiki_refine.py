# wiki_refine.py의 링크 후보 추출/링크 검증/사용자 작성 구역 분리 테스트
import unittest
from unittest import mock

import wiki_refine
from wiki_refine import RefineError, USER_CONTENT_MARKER

ITEMS = [
    {"name": "카라벨", "category": "ship", "item_id": 1, "label": "선박"},
    {"name": "라틴 카라벨", "category": "ship", "item_id": 2, "label": "선박"},
    {"name": "알렉산드리아", "category": "city", "item_id": 10, "label": "도시"},
    {"name": "알렉산드리아", "category": "discovery", "item_id": 11, "label": "발견물"},
    {"name": "폴", "category": "npc", "item_id": 20, "label": "NPC"},
    {"name": "후추", "category": "tradeGoods", "item_id": 30, "label": "교역품"},
    {"name": None, "category": "x", "item_id": 99, "label": "x"},
]


class FindLinkCandidatesTest(unittest.TestCase):
    def test_longer_name_hides_contained_name(self):
        c = wiki_refine.find_link_candidates("라틴 카라벨을 샀다", ITEMS)
        self.assertEqual([x["path"] for x in c], ["/dho/ship/2"])

    def test_short_name_kept_when_it_also_appears_alone(self):
        c = wiki_refine.find_link_candidates("라틴 카라벨과 카라벨 비교", ITEMS)
        self.assertEqual({x["path"] for x in c}, {"/dho/ship/1", "/dho/ship/2"})

    def test_same_name_in_several_categories_all_included(self):
        c = wiki_refine.find_link_candidates("알렉산드리아에서 후추 구매", ITEMS)
        self.assertEqual(
            [x["path"] for x in c],
            ["/dho/city/10", "/dho/discovery/11", "/dho/tradeGoods/30"],
        )

    def test_one_char_names_and_missing_names_ignored(self):
        self.assertEqual(wiki_refine.find_link_candidates("폴이 말했다", ITEMS), [])


class SanitizeLinksTest(unittest.TestCase):
    def test_unknown_dho_link_unwrapped(self):
        cands = [{"name": "후추", "label": "교역품", "path": "/dho/tradeGoods/30"}]
        refined = "[후추](/dho/tradeGoods/30)와 [육두구](/dho/tradeGoods/777), [외부](https://x.com)"
        self.assertEqual(
            wiki_refine.sanitize_links(refined, "", cands),
            "[후추](/dho/tradeGoods/30)와 육두구, [외부](https://x.com)",
        )

    def test_links_from_original_and_ko_prefix_kept(self):
        original = "[팬시](/dho/ship/5)"
        refined = "[팬시](/ko/dho/ship/5)"
        self.assertEqual(wiki_refine.sanitize_links(refined, original, []), refined)


class SplitUserContentTest(unittest.TestCase):
    def test_free_page_whole_content(self):
        self.assertEqual(wiki_refine.split_user_content("본문", "guides/a"), ("", "본문"))

    def test_free_page_ignores_marker_text(self):
        content = f"설명: `{USER_CONTENT_MARKER}` 마커를 쓰세요\n본문"
        self.assertEqual(wiki_refine.split_user_content(content, "guides"), ("", content))

    def test_marker_splits(self):
        content = f"자동\n{USER_CONTENT_MARKER}\n사용자"
        head, body = wiki_refine.split_user_content(content, "dho/ship/1")
        self.assertEqual(head, f"자동\n{USER_CONTENT_MARKER}")
        self.assertEqual(body, "\n사용자")

    def test_generated_page_without_marker_rejected(self):
        with self.assertRaises(RefineError):
            wiki_refine.split_user_content("자동", "dho/ship/1")

    def test_empty_body_rejected(self):
        with self.assertRaises(RefineError):
            wiki_refine.split_user_content(f"자동\n{USER_CONTENT_MARKER}\n  ", "dho/ship/1")


class RefineTest(unittest.TestCase):
    def test_keeps_head_and_sanitizes(self):
        content = f"자동 표\n{USER_CONTENT_MARKER}\n후추 많이 삼"
        with mock.patch.object(
            wiki_refine, "call_deepseek",
            return_value="[후추](/dho/tradeGoods/30)를 많이 샀다. [가짜](/dho/a/1)",
        ) as call:
            result = wiki_refine.refine(content, "dho/ship/1", ITEMS, "u", "k", "m")
        self.assertEqual(call.call_args.args[3], "\n후추 많이 삼")
        self.assertEqual(
            result["content"],
            f"자동 표\n{USER_CONTENT_MARKER}\n\n[후추](/dho/tradeGoods/30)를 많이 샀다. 가짜\n",
        )
        self.assertTrue(result["partial"])

    def test_strips_code_fence(self):
        resp = mock.Mock()
        resp.json.return_value = {"choices": [{"finish_reason": "stop", "message": {"content": "```markdown\n# 제목\n본문\n```"}}]}
        with mock.patch.object(wiki_refine.requests, "post", return_value=resp):
            self.assertEqual(wiki_refine.call_deepseek("u", "k", "m", "x", []), "# 제목\n본문")

    def test_truncated_response_rejected(self):
        resp = mock.Mock()
        resp.json.return_value = {"choices": [{"finish_reason": "length", "message": {"content": "앞부분"}}]}
        with mock.patch.object(wiki_refine.requests, "post", return_value=resp):
            with self.assertRaises(RefineError):
                wiki_refine.call_deepseek("u", "k", "m", "x", [])


if __name__ == "__main__":
    unittest.main()
