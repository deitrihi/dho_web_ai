# 캐릭터 완료 체크 연결 규칙(completion.py) 단위 테스트 — DB 없이 실행
import unittest

import completion

# 앨범 1 → 보물지도 10 → 발견물 100, 퀘스트 20 → 발견물 100, 테마 5 → 레거시 50 → 발견물 101
PARENTS = {
    ("discovery", 100): [("treasureMap", 10), ("quest", 20)],
    ("treasureMap", 10): [("memorialAlbum", 1)],
    ("discovery", 101): [("legacy", 50)],
    ("legacy", 50): [("legacyTheme", 5)],
}


def parents(category, item_id):
    return PARENTS.get((category, item_id), [])


class SourcesTest(unittest.TestCase):
    def test_multi_level(self):
        self.assertEqual(completion.sources(parents, ("discovery", 100)),
                         [("treasureMap", 10), ("quest", 20), ("memorialAlbum", 1)])
        self.assertEqual(completion.sources(parents, ("discovery", 101)), [("legacy", 50), ("legacyTheme", 5)])

    def test_no_parents(self):
        self.assertEqual(completion.sources(parents, ("quest", 20)), [])

    def test_cycle_ends(self):
        cyc = {("a", 1): [("b", 2)], ("b", 2): [("a", 1)]}
        self.assertEqual(completion.sources(lambda c, i: cyc.get((c, i), []), ("a", 1)), [("b", 2)])


class StatusTest(unittest.TestCase):
    key = ("discovery", 100)
    srcs = [("treasureMap", 10), ("quest", 20), ("memorialAlbum", 1)]

    def test_not_done(self):
        s = completion.status(self.key, set(), self.srcs, [])
        self.assertFalse(s["done"])

    def test_explicit(self):
        s = completion.status(self.key, {self.key}, self.srcs, [])
        self.assertTrue(s["explicit"] and s["done"])
        self.assertEqual(s["via"], [])

    def test_via_source(self):
        # 앨범만 체크해도 그 보물지도의 발견물은 완료
        s = completion.status(self.key, {("memorialAlbum", 1)}, self.srcs, [])
        self.assertTrue(s["done"])
        self.assertFalse(s["explicit"])
        self.assertEqual(s["via"], [("memorialAlbum", 1)])

    def test_unrelated_done_does_not_count(self):
        s = completion.status(self.key, {("quest", 999)}, self.srcs, [])
        self.assertFalse(s["done"])

    def test_theme_parts(self):
        theme = ("legacyTheme", 5)
        parts = [("legacy", 50), ("legacy", 51)]
        self.assertFalse(completion.status(theme, {("legacy", 50)}, [], parts)["done"])
        s = completion.status(theme, {("legacy", 50), ("legacy", 51)}, [], parts)
        self.assertTrue(s["parts_done"] and s["done"])

    def test_empty_parts_not_done(self):
        self.assertFalse(completion.status(("legacyTheme", 6), set(), [], [])["done"])


class WithDepsTest(unittest.TestCase):
    def test_done_step_implies_its_prerequisites_only(self):
        deps = {"quest:3": ["quest:2"], "quest:2": ["quest:1"], "quest:4": ["quest:3"]}
        self.assertEqual(completion.with_deps(["quest:3"], deps), {"quest:3", "quest:2", "quest:1"})
        self.assertEqual(completion.with_deps(["m:x"], deps), {"m:x"})


class LabelTest(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(completion.label("aide"), "구조")
        self.assertEqual(completion.label("job"), "전직")
        self.assertEqual(completion.label("quest"), "완료")
        self.assertIn("aide", completion.CATEGORIES)
        self.assertIn("job", completion.CATEGORIES)


if __name__ == "__main__":
    unittest.main()
