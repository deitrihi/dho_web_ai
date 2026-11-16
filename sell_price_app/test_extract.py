# 매각 화면 캡처(사그레스 표본)에서 품목·매각가·시세·100% 단가 추출과 숫자 모양 사전 학습 테스트 (Windows 한국어 OCR 필요)
import unittest
from pathlib import Path

from PIL import Image

import extract

FIXTURE = Path(__file__).with_name("fixtures") / "sagres_sell.png"
GOODS = [{"item_id": 1, "name": "쿠엔카 타일"}, {"item_id": 2, "name": "밀"}, {"item_id": 3, "name": "타일"}]


class ExtractTest(unittest.TestCase):
    def setUp(self):
        self.img = Image.open(FIXTURE)
        self.addCleanup(self.img.close)

    def check(self, rows):
        self.assertEqual([(r.price, r.percent, r.base_price) for r in rows], [(722, 74, 976), (21, 107, 20)])
        self.assertEqual(extract.match_goods(rows[0].name_ocr, GOODS)["name"], "쿠엔카 타일")
        self.assertIsNone(extract.match_goods(rows[1].name_ocr, GOODS))  # 한 글자 '밀'은 OCR이 못 읽어 사용자가 고른다

    def test_ocr_vote_without_templates(self):
        self.check(extract.extract_rows(self.img, {}))

    def test_saved_templates_read_without_ocr_vote(self):
        templates = extract.load_templates()
        rows = extract.extract_rows(self.img, templates)
        self.check(rows)
        self.assertTrue(all(k in templates for r in rows for k in r.price_keys + r.pct_keys))

    def test_learn_only_when_digit_count_matches(self):
        t = {}
        self.assertFalse(extract.learn(["a", "b"], 123, t))
        self.assertTrue(extract.learn(["a", "b"], 12, t))
        self.assertEqual(t, {"a": "1", "b": "2"})
        self.assertFalse(extract.learn(["a", "b"], 12, t))

    def test_match_goods_fuzzy(self):
        self.assertEqual(extract.match_goods("쿠멘카 단일", GOODS)["item_id"], 1)
        self.assertIsNone(extract.match_goods("", GOODS))


if __name__ == "__main__":
    unittest.main()
