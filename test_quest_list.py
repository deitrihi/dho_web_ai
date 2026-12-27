# 퀘스트 목록 열(필요 스킬을 액션·패시브·언어로 나눔)과 스킬 필터, 선행 원문 배치 테스트 (DATABASE_URL의 Postgres 필요)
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


class QuestListTest(unittest.TestCase):
    def _layout(self, text):
        choose, entries = dho_webapp.prereq_layout(text)
        return choose, [([text[s:e] for s, e in en["head"]], [text[s:e] for s, e in en["chain"]]) for en in entries]

    def test_prereq_layout_splits_glued_first_chain(self):
        # quest/17677 — 첫 연계 퀘스트가 '>' 뒤에 붙어 있다
        text = ("[ 해양생물 ] 2 마카로니펭귄 < 모험 | 세바르드 섬 주변의 생물 ( 4 생태 조사 3) - 리우데자네이루 > "
                "모험 | 지도에 없는 섬 ( 9 인식 8) - 튀니스\n모험 | 세바르드 섬 주변의 생물 ( 4 생태 조사 3) - 리우데자네이루")
        self.assertEqual(self._layout(text), (False, [(
            ["[ 해양생물 ] 2 마카로니펭귄 < 모험 | 세바르드 섬 주변의 생물 ( 4 생태 조사 3) - 리우데자네이루 >"],
            ["모험 | 지도에 없는 섬 ( 9 인식 8) - 튀니스", "모험 | 세바르드 섬 주변의 생물 ( 4 생태 조사 3) - 리우데자네이루"])]))

    def test_prereq_layout_choose_quest_heads_and_more_heads(self):
        text = ("택일, [퀘스트] 공통 | 교역품에 대해서 ( 1 ) - 런던 , ?…\n"
                "[퀘스트] 해양 | 초급군인전공수료시험 ( 1 ) - 런던 , ?… 해양 | 보이는 적 ( 1 ) - 런던 , ?…\n"
                "해양 | 초급군인전공수료시험 ( 1 ) - 런던 , ?…\n"
                "[ 대형생물 ] 5 퓨마 <[퀘스트] 모험 | 미지의 위험 ( 6 ) - 런던 >\n<[퀘스트] 모험 | 금색의 포식자 ( 8 ) - 포르토벨로 >\n"
                "[ 항구-마을 ] 1 피렌체 <입항 : 피렌체 ( 피사 피렌체 ) >")
        choose, entries = self._layout(text)
        self.assertTrue(choose)
        self.assertEqual(entries, [
            (["[퀘스트] 공통 | 교역품에 대해서 ( 1 ) - 런던 , ?…"], []),
            (["[퀘스트] 해양 | 초급군인전공수료시험 ( 1 ) - 런던 , ?…"],
             ["해양 | 보이는 적 ( 1 ) - 런던 , ?…", "해양 | 초급군인전공수료시험 ( 1 ) - 런던 , ?…"]),
            (["[ 대형생물 ] 5 퓨마 <[퀘스트] 모험 | 미지의 위험 ( 6 ) - 런던 >",
              "<[퀘스트] 모험 | 금색의 포식자 ( 8 ) - 포르토벨로 >"], []),
            (["[ 항구-마을 ] 1 피렌체 <입항 : 피렌체 ( 피사 피렌체 ) >"], []),
        ])

    def test_prereq_html_links_and_stars(self):
        text = "[ 해양생물 ] 2 마카로니펭귄 < 모험 | 세바르드 ( 4 생태 조사 3) - 리우 > 모험 | 세바르드 ( 4 ) - 리우"
        targets = [{"name": "마카로니펭귄", "item_id": 1, "category": "discovery"},
                   {"name": "세바르드", "item_id": 2, "category": "quest"},
                   {"name": "리우", "item_id": 3, "category": "city"},
                   {"name": "세바르드", "item_id": 2, "category": "quest"},
                   {"name": "리우", "item_id": 3, "category": "city"}]
        with dho_webapp.app.test_request_context(base_url=BASE):
            html = str(dho_webapp.prereq_html(text, targets))
        self.assertEqual(html.count("<a "), 6)  # 대상 5 + 스킬 '생태 조사'
        self.assertIn('/skill/', html)
        self.assertIn("[해양생물] ★2 ", html)
        self.assertIn('(★4 <a href="/skill/2283">생태 조사</a> 3)', html)
        self.assertIn("<ol", html)
        self.assertEqual(html.count("<li>"), 1)

    def _get(self, **args):
        r = dho_webapp.app.test_client().get("/quest", query_string=args, base_url=BASE,
                                             headers={"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"})
        self.assertEqual(r.status_code, 200)
        html = r.get_data(as_text=True)
        table = html[html.index('<div class="table-responsive">'):]
        clean = lambda x: " ".join(re.sub(r"<[^>]+>", "", x).split())
        head = [clean(x) for x in re.findall(r"<th\b[^>]*>(.*?)</th>", table.split("</thead>")[0], re.S)]
        rows = [dict(zip(head, re.findall(r"<td\b[^>]*>(.*?)</td>", tr, re.S)))
                for tr in re.findall(r"<tr>(.*?)</tr>", table.split("<tbody>")[1].split("</tbody>")[0], re.S)]
        return html, head, rows

    def test_quest_list_columns(self):
        _, head, _ = self._get()
        for gone in ("보상금", "선금", "보고 경험치", "보고 명성", "난이도", "기한(일)", "보상 호칭", "보상 테크닉",
                     "선행 발견/퀘스트", "필요 스킬"):
            self.assertNotIn(gone, head)
        i = head.index("액션 스킬")
        self.assertEqual(head[i:i + 3], ["액션 스킬", "패시브 스킬", "언어"])

    def test_skill_filter_and_parts(self):
        # 고른 액션·패시브 스킬이 각자 자기 열에 나오고, 언어는 언어 열에만 있다
        with psycopg.connect(dho_webapp.DATABASE_URL) as conn:
            skills = conn.execute('SELECT item_id, "계열", "행동력", "자동효과" FROM refined.skill').fetchall()
            pair = conn.execute(
                """SELECT (a->'스킬'->>'item_id')::int, (p->'스킬'->>'item_id')::int
                   FROM refined.quest q, jsonb_array_elements(q."필요 스킬") a, jsonb_array_elements(q."필요 스킬") p,
                        refined.skill sa, refined.skill sp
                   WHERE sa.item_id = (a->'스킬'->>'item_id')::int AND sp.item_id = (p->'스킬'->>'item_id')::int
                     AND sa."행동력" IS NOT NULL AND sp."자동효과" AND sp."계열" <> '언어' LIMIT 1""").fetchone()
        if not pair:
            self.skipTest("액션·패시브 스킬이 함께 필요한 퀘스트 없음")
        html, _, rows = self._get(**{"액션 스킬": pair[0], "패시브 스킬": pair[1]})
        self.assertTrue(rows)
        want = {i: "언어" if line == "언어" else "액션 스킬" if act is not None else "패시브 스킬" if auto else None
                for i, line, act, auto in skills}
        for row in rows:
            for col in ("액션 스킬", "패시브 스킬", "언어"):
                for sid in re.findall(r'/skill/(\d+)', row[col]):
                    self.assertEqual(want[int(sid)], col)
            self.assertIn(f"/skill/{pair[0]}\"", row["액션 스킬"])
            self.assertIn(f"/skill/{pair[1]}\"", row["패시브 스킬"])
        self.assertNotIn('name="난이도_min"', html)
        self.assertIn('name="액션 스킬"', html)


if __name__ == "__main__":
    unittest.main()
