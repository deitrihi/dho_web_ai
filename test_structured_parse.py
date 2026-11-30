# 원본 HTML 파서(build_structured_db) 테스트 — 선박 스킬 표의 밀린 머리글 바로잡기
import unittest

from build_structured_db import extract_detail, fix_shifted_headers


def ship_skill_html(headers, row):
    th = "".join(f"<th>{h}</th>" for h in headers)
    td = "".join(f"<td>{c}</td>" for c in row)
    return (f'<main><h1>배</h1><div class="flex gap-4"><div>선박 스킬</div><div><table><thead><tr>{th}</tr></thead>'
            f"<tbody><tr>{td}</tr></tbody></table></div></div></main>")


class ShipSkillHeaderTest(unittest.TestCase):
    def test_shifted_shapes(self):
        cases = {
            ("돛", "선박 재료 2", "c5"): ["스킬", "선박 재료 1", "선박 재료 2"],
            ("돛", "포문", "선박 재료 2", "c5"): ["스킬", "돛", "선박 재료 1", "선박 재료 2"],
            ("돛", "선박 재료 1", "선박 재료 2", "c5"): ["스킬", "포문", "선박 재료 1", "선박 재료 2"],
            ("돛", "포문", "선박 재료 1", "선박 재료 2", "c5"): ["스킬", "돛", "포문", "선박 재료 1", "선박 재료 2"],
        }
        for shifted, fixed in cases.items():
            self.assertEqual(fix_shifted_headers("선박 스킬", list(shifted)), fixed)

    def test_leaves_other_tables_and_fixed_headers(self):
        self.assertEqual(fix_shifted_headers("선박 스킬", ["스킬", "돛", "선박 재료 1"]), ["스킬", "돛", "선박 재료 1"])
        self.assertEqual(fix_shifted_headers("획득 방법", ["돛", "c5"]), ["돛", "c5"])
        self.assertEqual(fix_shifted_headers("선박 스킬", ["돛", "기타", "c5"]), ["돛", "기타", "c5"])

    def test_extract_detail_applies_fix(self):
        d = extract_detail(ship_skill_html(["돛", "포문", "선박 재료 2", "c5"], ["급가속", "대 개프세일", "오물방지 도장", ""]))
        table = d["tables"][0]
        self.assertEqual(table["headers"], ["스킬", "돛", "선박 재료 1", "선박 재료 2"])
        self.assertEqual([c["text"] for c in table["rows"][0]], ["급가속", "대 개프세일", "오물방지 도장", ""])


if __name__ == "__main__":
    unittest.main()
