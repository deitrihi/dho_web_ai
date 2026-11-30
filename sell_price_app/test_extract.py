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

    def test_learned_name_is_used_next_time(self):
        rows = extract.extract_rows(self.img, {})
        tile, wheat = rows[0].name_pixels, rows[1].name_pixels
        names = {}
        self.assertIsNone(extract.match_name(wheat, names))
        self.assertTrue(extract.learn_name(wheat, "밀", names))
        self.assertFalse(extract.learn_name(wheat, "밀", names))  # 같은 모양은 다시 넣지 않는다
        again = extract.extract_rows(self.img, {})
        self.assertEqual(extract.match_name(again[1].name_pixels, names), "밀")
        self.assertIsNone(extract.match_name(tile, names))  # 다른 품목은 기억한 이름으로 착각하지 않는다
        shifted = frozenset(p + 1 for p in wheat)  # 1px 어긋난 캡처
        self.assertEqual(extract.match_name(shifted, names), "밀")

    def test_corrected_name_replaces_wrong_memory(self):
        wheat = extract.extract_rows(self.img, {})[1].name_pixels
        names = {"보리": [sorted(wheat)]}
        self.assertTrue(extract.learn_name(wheat, "밀", names))
        self.assertEqual(names.keys(), {"밀"})
        self.assertFalse(extract.learn_name(frozenset({1, 2, 3}), "밀", names))  # 너무 적은 픽셀은 기억하지 않는다

    def test_faru_rows_with_misread_percent_sign_and_eight(self):
        """전체 OCR이 '%'를 '彊'로 읽은 줄(피혁)도 잡고, 사전의 8을 8로 읽는다(한때 6으로 잘못 학습됨)."""
        with Image.open(FIXTURE.with_name("faru_sell.png")) as img:
            rows = extract.extract_rows(img, extract.load_templates())
            self.assertEqual([(r.price, r.percent) for r in rows], [(54, 101), (541, 113), (814, 104), (2490, 106)])
            names = extract.load_name_templates()
            self.assertEqual([extract.match_name(r.name_pixels, names) for r in rows], ["닭", "피혁", "철광석", "머스켓총"])
            unknown = extract.extract_rows(img, {})
            self.assertTrue(all(r.price_guessed and r.pct_guessed for r in unknown))  # 사전 없으면 추정 표시

    def test_banner_tells_sell_screen_and_city(self):
        with Image.open(FIXTURE.with_name("banner_sell.png")) as sell, Image.open(FIXTURE.with_name("banner_city.png")) as city:
            self.assertTrue(extract.is_sell_screen(sell))
            self.assertFalse(extract.is_sell_screen(city))
            self.assertEqual(extract.read_city_name(city), "사그레스")

    def test_match_goods_fuzzy(self):
        self.assertEqual(extract.match_goods("쿠멘카 단일", GOODS)["item_id"], 1)
        self.assertIsNone(extract.match_goods("", GOODS))


if __name__ == "__main__":
    unittest.main()
