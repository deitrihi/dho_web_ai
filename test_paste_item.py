# HTML 붙여넣기로 항목 등록·수정하는 화면 테스트 — 채우기, 저장, 원본·수정 칸 구분 (DATABASE_URL의 Postgres 필요)
import html
import os
import re
import unittest
from unittest import mock

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

AUTH = {"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"}
GAME_ID = 899_999_998
MISSING_ID = 899_999_997  # 우리 DB에 없는 도시


def paste(money="56,000", guide="1. 첫 줄<br>\n2. 둘째 줄", kind="퀘스트", item_id=GAME_ID, extra=""):
    return f"""<div class="dhoinfoRead"><div class="readHeader"><h1><span class="infoType">{kind}</span>붙여넣기 시험 퀘스트</h1>
<p class="description">설명 &lt;script&gt;</p></div><div class="readBody"><table class="meta"><tbody>
<tr><th>분류</th><td>[<a href="/dho/quest">모험</a>] 일반</td>
<th>난이도</th><td><span class="starOn"></span><span class="starOn"></span><span class="starOff"></span></td></tr>
<tr><th>의뢰 장소</th><td><a href="/dho/city/{MISSING_ID}">없는 도시</a></td><th></th><td></td></tr>{extra}
<tr><th>공략</th><td>{guide}</td></tr></tbody></table><table class="meta"><tbody><tr><th>보상</th><td><table class="internal"><thead>
<tr><th>종류</th><th>내용</th></tr></thead><tbody><tr><td>두캇 </td><td><span class="sub">보상금 :</span> {money}<span class="unit">두캇</span></td></tr>
</tbody></table></td></tr></tbody></table></div><div class="readFooter">
<a href="/dho/index.php?mid=quest&amp;document_srl={item_id}">수정</a></div></div>"""


@unittest.skipUnless(os.environ.get("DATABASE_URL"), "DATABASE_URL 필요")
class PasteItem(unittest.TestCase):
    def setUp(self):
        self.db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        if not self.db.execute("SELECT to_regclass('refined.quest')").fetchone()[0]:
            self.skipTest("refined.quest 없음")
        self.clean()
        self.keys = {name: f"f{n}" for n, (name,) in enumerate(self.db.execute(
            "SELECT name FROM refined.fields WHERE category = 'quest' ORDER BY position"))}
        self.client = dho_webapp.app.test_client()
        patcher = mock.patch.object(dho_webapp, "run_pipeline_async")
        self.pipeline = patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.clean()
        self.db.close()

    def clean(self):
        for table in ("refined.overrides", "refined.search", "raw_attrs", "raw_tables", "items_core"):
            self.db.execute(f"DELETE FROM {table} WHERE category = 'quest' AND item_id = %s", (GAME_ID,))
        self.db.execute("DELETE FROM refined.backlinks WHERE source_category = 'quest' AND source_item_id = %s", (GAME_ID,))
        self.db.execute("DELETE FROM refined.quest WHERE item_id = %s", (GAME_ID,))
        if self.db.execute("SELECT to_regclass('refined.quest_route')").fetchone()[0]:
            self.db.execute("DELETE FROM refined.quest_route WHERE item_id = %s", (GAME_ID,))

    def fill(self, url, content, **data):
        r = self.client.post(url, headers=AUTH, data={"paste_html": content, "fill": "1", **data})
        return r, r.get_data(as_text=True)

    def form(self, page):
        """채운 화면의 저장용 폼 값 — 브라우저가 보낼 그대로."""
        body = page[page.rindex('<form method="post">'):]
        out = {}
        for tag in re.findall(r"<input[^>]*>", body):
            a = dict(re.findall(r'(\w+)="([^"]*)"', tag))
            if a.get("type") != "checkbox" and "name" in a:
                out[a["name"]] = html.unescape(a.get("value", ""))
        for attrs, text in re.findall(r"<textarea([^>]*)>(.*?)</textarea>", body, re.S):
            out[re.search(r' name="(\w+)"', attrs)[1]] = html.unescape(text).replace("\n", "\r\n")
        return out

    def register(self):
        _, page = self.fill("/quest/new", paste())
        r = self.client.post("/quest/new", headers=AUTH, data=self.form(page))
        self.assertEqual(r.status_code, 302, r.get_data(as_text=True)[-3000:])

    def row(self, *names):
        return self.db.execute(f"SELECT {', '.join(chr(34) + n + chr(34) for n in names)} FROM refined.quest WHERE item_id = %s",
                               (GAME_ID,)).fetchone()

    def overrides(self):
        return {f for (f,) in self.db.execute("SELECT field FROM refined.overrides WHERE category = 'quest' AND item_id = %s", (GAME_ID,))}

    def test_fill_does_not_save(self):
        r, page = self.fill("/quest/new", paste())
        self.assertEqual(r.status_code, 200)
        form = self.form(page)
        self.assertEqual((form["item_id"], form["name"], form["description"]), (str(GAME_ID), "붙여넣기 시험 퀘스트", "설명 <script>"))
        self.assertEqual([form[self.keys[k]] for k in ("계열", "종류", "난이도", "보상금", "공략")],
                         ["모험", "일반", "2", "56000", "1. 첫 줄\r\n2. 둘째 줄"])
        self.assertIn(f"없는 도시#{MISSING_ID}", page)
        self.assertNotIn("설명 <script>", page)
        self.assertIsNone(self.row("계열"))

    def test_save_new_keeps_raw(self):
        self.register()
        kind, level, places, money = self.row("계열", "난이도", "의뢰 장소", "보상금")
        self.assertEqual((kind, level, places[0]["item_id"], money), ("모험", 2, MISSING_ID, 56000))
        # 원본에서 나오는 칸은 수정으로 남기지 않는다. 난이도는 이 원본에서 만들 수 없어 남긴다
        self.assertEqual(self.overrides(), {"난이도"})
        self.assertEqual(self.db.execute("SELECT text FROM raw_attrs WHERE category = 'quest' AND item_id = %s AND label = '분류'",
                                         (GAME_ID,)).fetchone()[0], "[ 모험 ] 일반")
        self.assertEqual(self.client.get(f"/quest/{GAME_ID}", headers=AUTH).status_code, 200)
        self.pipeline.assert_called_once_with("quest")

    def test_edit_before_saving(self):
        _, page = self.fill("/quest/new", paste())
        r = self.client.post("/quest/new", headers=AUTH, data={**self.form(page), self.keys["보상금"]: "60000", self.keys["공략"]: ""})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.row("보상금", "공략"), (60000, None))
        self.assertEqual(self.overrides(), {"난이도", "보상금", "공략"})

    def test_existing_item_goes_to_edit(self):
        self.register()
        page = self.client.get("/quest/new", headers=AUTH).get_data(as_text=True)
        box = page[page.index("<details"):page.index("</details>")]
        self.assertIn('name="item_id"', box)  # 수정 화면이 새 항목 화면에서 넘어온 것을 아는 표시
        r, _ = self.fill("/quest/new", paste(), item_id="")
        self.assertEqual((r.status_code, r.location), (307, f"/quest/{GAME_ID}/edit"))
        _, page = self.fill(r.location, paste(), item_id="")
        self.assertIn("이미 등록된 항목이라", page)
        self.assertNotIn("내용이 바뀌는 표", page)  # 같은 내용

    def test_update_existing(self):
        self.register()
        r, page = self.fill(f"/quest/{GAME_ID}/edit", paste(money="70,000", extra='<tr><th>기한</th><td>30<span class="unit">일</span></td></tr>'))
        self.assertIn("바뀌는 칸: 기한(일), 보상금<", page)
        self.assertIn("내용이 바뀌는 표: 보상<", page)
        self.assertEqual(self.row("보상금")[0], 56000)  # 저장 전
        r = self.client.post(f"/quest/{GAME_ID}/edit", headers=AUTH, data=self.form(page))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.row("보상금", "기한(일)", "계열"), (70000, 30, "모험"))
        self.assertEqual(self.overrides(), {"난이도"})

    def test_user_edits_win(self):
        self.register()
        page = self.client.get(f"/quest/{GAME_ID}/edit", headers=AUTH).get_data(as_text=True)
        self.client.post(f"/quest/{GAME_ID}/edit", headers=AUTH, data={**self.form(page), self.keys["보상금"]: "99000"})
        self.assertEqual(self.overrides(), {"난이도", "보상금"})
        _, page = self.fill(f"/quest/{GAME_ID}/edit", paste(money="70,000"))
        self.assertIn("보상금(70000)", page)
        self.client.post(f"/quest/{GAME_ID}/edit", headers=AUTH, data=self.form(page))
        self.assertEqual(self.row("보상금")[0], 99000)

    def updated_at(self):
        return self.db.execute("SELECT updated_at FROM items_core WHERE category = 'quest' AND item_id = %s", (GAME_ID,)).fetchone()[0]

    def test_edit_records_time(self):
        """수정하면 최근 수정 시각이 남아 첫 화면에 나온다. 바뀐 것이 없으면 그대로. 정제 값은 최신이라 '원본이 더 최신' 안내는 없다."""
        self.register()
        url = f"/quest/{GAME_ID}/edit"
        self.assertNotIn("이후에 수정됐습니다", self.client.get(f"/quest/{GAME_ID}", headers=AUTH).get_data(as_text=True))
        form = self.form(self.client.get(url, headers=AUTH).get_data(as_text=True))
        pasted = self.form(self.fill(url, paste(money="70,000"))[1])
        for label, data, recorded in (("그대로 저장", form, False), ("칸", {**form, self.keys["보상금"]: "99000"}, True),
                                      ("칸 되돌리기", {**form, "revert" + self.keys["보상금"][1:]: "1"}, True),
                                      ("이름", {**form, self.keys["보상금"]: "99000", "name": "고친 이름"}, True),
                                      ("붙여넣기", pasted, True)):
            with self.subTest(label):
                self.db.execute("UPDATE items_core SET updated_at = NULL WHERE category = 'quest' AND item_id = %s", (GAME_ID,))
                self.assertEqual(self.client.post(url, headers=AUTH, data=data).status_code, 302)
                self.assertEqual(self.updated_at() is not None, recorded)
        self.assertIn(f'href="/quest/{GAME_ID}"', self.client.get("/", headers=AUTH).get_data(as_text=True))
        self.assertNotIn("이후에 수정됐습니다", self.client.get(f"/quest/{GAME_ID}", headers=AUTH).get_data(as_text=True))
        # 원본을 직접 고치면 정제를 다시 적재할 때까지 안내한다
        self.client.post(url + "?raw=1", headers=AUTH, data={"name": "고친 이름", "attr_label": "분류", "attr_text": "[ 모험 ] 일반"})
        self.assertIsNotNone(self.updated_at())
        self.assertIn("이후에 수정됐습니다", self.client.get(f"/quest/{GAME_ID}", headers=AUTH).get_data(as_text=True))

    def test_unreadable_value_keeps_current(self):
        self.register()
        _, page = self.fill(f"/quest/{GAME_ID}/edit", paste(money="많은"))
        self.assertIn("읽지 못한 칸: 보상금", page)
        self.client.post(f"/quest/{GAME_ID}/edit", headers=AUTH, data=self.form(page))
        self.assertEqual(self.row("보상금")[0], 56000)
        self.assertIn("보상금", self.overrides())  # 재적재 때 빈 값이 되지 않게

    def test_wrong_paste(self):
        self.register()
        for url, content, message in (("/quest/new", "글자", "HTML을 찾지 못했습니다"), ("/quest/new", "", "HTML을 붙여넣어 주세요"),
                                      ("/quest/new", paste().replace("mid=quest", "mid=ship"), "지금 화면은"),
                                      (f"/quest/{GAME_ID}/edit", paste(item_id=5), "다른 항목입니다")):
            r, page = self.fill(url, content)
            self.assertEqual(r.status_code, 200)
            self.assertIn(message, page)

    def test_large_paste(self):
        r, page = self.fill("/quest/new", paste(guide="가나다라 " * 60_000))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.post("/quest/new", headers=AUTH, data=self.form(page)).status_code, 302)


if __name__ == "__main__":
    unittest.main()
