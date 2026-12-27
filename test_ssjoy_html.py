# 붙여넣은 ssjoy HTML 읽기 테스트(가상 항목) — 원본 형식 변환, 정제 규칙 적용, 기존 원본과 합치기
import unittest

import ssjoy_html

EQUIPMENT = """<main><div class="dhoinfoUrl">/dho/equipment/899999001</div><div class="dhoinfoRead">
	<div class="readHeader"><h1><span class="infoType">장비품</span>시험용 모자</h1>
		<p class="description">첫 줄<br>
둘째 줄<br>
<br>
넷째 줄 &lt;b&gt;</p></div>
	<div class="readBody">
	<table class="meta"><tbody><tr><th>
	분류 </th><td>머리</td><th>
	내구도 </th><td>100</td></tr>
	<tr><th>스킬</th><td><a href="/dho/skill/11">사교</a> +2, <a href="https://www.ssjoy.org/dho/skill/12">항해기…</a> +1</td>
	<th>장비효과</th><td><a href="/dho/equippedEffect/21">행동력 감소 억제</a> <span class="star sub">6</span></td></tr>
	<tr><th>특징</th><td>거래 불가</td><th></th><td></td></tr></tbody></table>
	<table class="meta"><tbody>
	<tr><th>필요</th><td><table class="internal"><thead><tr><th>종류</th><th>내용</th></tr></thead><tbody>
	<tr><td class="item">명성 </td><td>1,200</td></tr></tbody></table></td></tr>
	<tr><th>획득 방법 <span class="tooltip infoHelp" tooltip="연동된 정보"><img src="x.png"></span></th>
	<td><ul class="tab"><li><span>거래</span></li><li><span>아이템 사용</span></li></ul><dl class="divider">
	<dt>거래</dt><dd><table class="internal"><thead><tr><th>지역</th><th>도시</th><th>거래</th></tr></thead><tbody>
	<tr><td rowspan="2">북부</td><td><a href="/dho/31">가항</a></td><td>150,000<span class="unit">두캇</span></td></tr>
	<tr><td><a href="/dho/city/32">나항</a></td><td>150,000<span class="unit">두캇</span></td></tr></tbody></table></dd>
	<dt>아이템 사용</dt><dd><table class="internal"><thead><tr><th>아이템</th></tr></thead><tbody>
	<tr><td><a href="/dho/consumable/41">시험 상자</a></td></tr></tbody></table></dd></dl></td></tr></tbody></table>
	<table class="meta"><tbody><tr class="author"><th>정보 등록</th><td>등록한 회원</td><th>최근 수정일</th><td>2026-01-01</td></tr></tbody></table>
	</div>
	<div class="readFooter"><a href="/dho/index.php?mid=equipment&amp;document_srl=899999001&amp;act=x">수정</a></div>
</div><div class="history">등록한 회원</div></main>"""
NAMES = {("skill", 12): "항해기술", ("city", 31): "가항"}


def page(body, kind="선박"):
    return (f'<div class="dhoinfoRead"><div class="readHeader"><h1><span class="infoType">{kind}</span>시험</h1></div>'
            f'<div class="readBody"><table class="meta"><tbody>{body}</tbody></table></div></div>')


def attr(label, value):
    return next(a["text"] for a in ssjoy_html.parse(page(f"<tr><th>{label}</th><td>{value}</td></tr>"))["attrs"])


class Parse(unittest.TestCase):
    def test_equipment(self):
        p = ssjoy_html.parse(EQUIPMENT, NAMES)
        self.assertEqual((p["kind"], p["category"], p["item_id"], p["title"]), ("장비품", "equipment", 899999001, "시험용 모자"))
        self.assertEqual(p["description"], "첫 줄\n둘째 줄\n\n넷째 줄 <b>")
        self.assertNotIn("등록한 회원", str(p["attrs"]) + str(p["tables"]))
        v, unread = ssjoy_html.refine("equipment", 899999001, p["title"], p)
        self.assertEqual(unread, {})
        self.assertEqual((v["장비 부위"], v["내구도"], v["거래 불가"], v["필요 명성"]), ("머리", 100, True, 1200))
        self.assertEqual([(s["스킬"]["item_id"], s["스킬"]["name"], s["수치"]) for s in v["스킬 보너스"]],
                         [(11, "사교", 2), (12, "항해기술", 1)])  # 줄여 쓴 이름은 우리 DB 이름으로
        self.assertEqual(v["장비효과"][0]["수치"], 6)
        # 합친 칸(rowspan)은 행마다 풀고, 번호만 있는 도시 링크는 우리 DB에서 카테고리를 찾는다
        self.assertEqual([(a["종류"], a["출처"][0]["category"], a["출처"][0]["item_id"], a["상세"]) for a in v["획득처"]],
                         [("거래 답례", "city", 31, {"지역": "북부", "거래": "150,000 두캇"}),
                          ("거래 답례", "city", 32, {"지역": "북부", "거래": "150,000 두캇"}),
                          ("아이템 사용", "consumable", 41, {})])

    def test_reparse_kept_html(self):
        p = ssjoy_html.parse(EQUIPMENT, NAMES)
        self.assertEqual({**ssjoy_html.parse(p["html"], NAMES), "html": ""}, {**p, "html": ""})

    def test_text_shapes(self):
        tip = '<span class="tooltip infoHelp questionSign"></span>'
        self.assertEqual(attr("분류", '[<a href="/dho/quest">모험</a>] 일반'), "[ 모험 ] 일반")
        self.assertEqual(attr("분류", f'교역용 (<a href="/dho/ship">대형2</a> {tip} , <a href="/dho/ship">범선</a>)'), "교역용 ( 대형2 ?, 범선 )")
        self.assertEqual(attr("선박 건조", f'<span class="sub">건조 일수 :</span> 45<span class="unit">일</span>, <span class="sub">투자 {tip} :</span> 2,000'),
                         "건조 일수 : 45 일 , 투자 ?: 2,000")
        self.assertEqual(attr("난이도", '<span class="starOn"></span><span class="starOn"></span><span class="starOff"></span>'), "2")
        self.assertEqual(attr("공략", '1. 탐색<table class="map"><tr><td>지명</td></tr></table><div>지도 출처 : 가</div>'), "1. 탐색\n지도 출처 : 가")

    def test_two_row_header(self):
        p = ssjoy_html.parse(page("""<tr><th>선박 스킬</th><td><table class="internal"><thead>
            <tr><th rowspan="2">선박 스킬</th><th colspan="4">선박 재료</th></tr>
            <tr><th>돛</th><th>포문</th><th>선박 재료 1</th><th>선박 재료 2</th></tr></thead><tbody>
            <tr><td><a href="/dho/shipSkill/1">가</a></td><td></td><td></td><td><a href="/dho/shipMaterial/2">나</a></td><td></td></tr>
            </tbody></table></td></tr>"""))
        self.assertEqual(p["tables"][0]["headers"], ["스킬", "돛", "포문", "선박 재료 1", "선박 재료 2"])
        v, _ = ssjoy_html.refine("ship", 1, "시험", p)
        self.assertEqual(v["선박 스킬"][0]["필요 재료"][0]["item_id"], 2)

    def test_errors(self):
        for text in ("그냥 글자", "<div>다른 HTML</div>", '<div class="dhoinfoRead"></div>'):
            with self.assertRaises(ssjoy_html.PasteError):
                ssjoy_html.parse(text)
        p = ssjoy_html.parse(page("<tr><th>내구도</th><td>많음</td></tr>", "장비품"))
        values, unread = ssjoy_html.refine("equipment", 1, "시험", p)
        self.assertIn("내구도", unread)
        self.assertNotIn("내구도", values)


class Merge(unittest.TestCase):
    def test_merge(self):
        a = lambda label, text, position, images=(): {"label": label, "text": text, "links": [], "images": list(images), "position": position}
        old = {"attrs": [a("분류", "머리", 0), a("보고시 명성 ?", "1", 1, ["그림"]), a("메모", "우리만", 2)], "tables": []}
        new = {"attrs": [a("보고시 명성", "2", 0), a("내구도", "10", 5)], "tables": [{"label": "필요", "headers": [], "rows": [], "position": 6}]}
        out = ssjoy_html.merge(old, new)
        self.assertEqual([(x["label"], x["text"], x["images"]) for x in out["attrs"]],
                         [("분류", "머리", []), ("보고시 명성 ?", "2", ["그림"]), ("메모", "우리만", []), ("내구도", "10", [])])
        self.assertEqual(len(out["tables"]), 1)


if __name__ == "__main__":
    unittest.main()
