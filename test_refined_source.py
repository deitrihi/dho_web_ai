# 정제 데이터 수정 흐름 테스트 — 수정 화면 저장 → overrides·정제 행 반영 → 재적재 후에도 유지 → 되돌리기 (DATABASE_URL의 Postgres 필요)
import os
import unittest
from html.parser import HTMLParser

os.environ.setdefault("GOOGLE_CLIENT_ID", "test-client.apps.googleusercontent.com")
os.environ.setdefault("GOOGLE_CLIENT_SECRET", "test-secret")
os.environ.setdefault("SECRET_KEY", "test-secret-key")
os.environ.setdefault("ALLOWED_EMAILS", "Editor@Example.com")
os.environ.setdefault("ADMIN_TOKEN", "test-admin-token")

import psycopg

import dho_webapp

AUTH = {"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"}
CATEGORY = "aide"


class FormScraper(HTMLParser):
    """수정 화면의 입력값(input/textarea/select)을 브라우저가 보내는 그대로 모은다."""

    def __init__(self):
        super().__init__()
        self.data, self.labels = {}, {}
        self._textarea = self._select = None
        self._label_for = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "input" and a.get("name") and a.get("type") != "checkbox":
            self.data[a["name"]] = a.get("value", "")
        elif tag == "textarea":
            self._textarea = a["name"]
            self.data[self._textarea] = ""
        elif tag == "select":
            self._select = a.get("name")  # name 없는 select(시세 계산기 등)는 폼으로 보내지 않는다
        elif tag == "option" and self._select and ("selected" in a or self._select not in self.data):
            self.data[self._select] = a.get("value", "")
        elif tag == "label" and a.get("for"):
            self._label_for = a["for"]

    def handle_endtag(self, tag):
        if tag == "textarea":
            self._textarea = None
        elif tag == "select":
            self._select = None
        elif tag == "label":
            self._label_for = None

    def handle_data(self, data):
        if self._textarea:
            self.data[self._textarea] += data
        if self._label_for and data.strip() and self._label_for not in self.labels:
            self.labels[self._label_for] = data.strip()


@unittest.skipUnless(os.environ.get("DATABASE_URL"), "DATABASE_URL 필요")
class RefinedEditFlow(unittest.TestCase):
    def setUp(self):
        self.db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        if not self.db.execute("SELECT to_regclass('refined.aide')").fetchone()[0]:
            self.skipTest("refined.aide 없음")
        self.item_id = self.db.execute('SELECT item_id FROM refined.aide WHERE "스킬" IS NOT NULL ORDER BY item_id LIMIT 1').fetchone()[0]
        self.client = dho_webapp.app.test_client()
        self.url = f"/{CATEGORY}/{self.item_id}/edit"
        self.before = self.db.execute('SELECT "성별", "스킬" FROM refined.aide WHERE item_id = %s', (self.item_id,)).fetchone()

    def tearDown(self):
        if hasattr(self, "before"):
            self.db.execute("DELETE FROM refined.overrides WHERE category = %s AND item_id = %s", (CATEGORY, self.item_id))
            self.db.execute('UPDATE refined.aide SET "성별" = %s, "스킬" = %s WHERE item_id = %s',
                            (self.before[0], psycopg.types.json.Jsonb(self.before[1]), self.item_id))
        self.db.close()

    def form(self):
        r = self.client.get(self.url, headers=AUTH)
        self.assertEqual(r.status_code, 200)
        scraper = FormScraper()
        scraper.feed(r.get_data(as_text=True))
        return scraper

    def field_key(self, scraper, label):
        return next(k for k, v in scraper.labels.items() if v == label)

    def test_unchanged_save_writes_nothing(self):
        s = self.form()
        r = self.client.post(self.url, headers=AUTH, data=s.data)
        self.assertEqual(r.status_code, 302)
        n = self.db.execute("SELECT count(*) FROM refined.overrides WHERE category = %s AND item_id = %s",
                            (CATEGORY, self.item_id)).fetchone()[0]
        self.assertEqual(n, 0, "아무것도 안 고치고 저장하면 수정 기록이 생기면 안 됨")

    def test_edit_persists_and_survives_rebuild_and_reverts(self):
        s = self.form()
        gender_key = self.field_key(s, "성별")
        skill_key = self.field_key(s, "스킬")
        new_gender = "여성" if self.before[0] != "여성" else "남성"
        s.data[gender_key] = new_gender
        lines = s.data[skill_key].splitlines()
        cols = lines[1].split("\t")
        header = lines[0].split("\t")
        cols[header.index("모험")] = "77"  # 첫 행 스킬의 필요 모험 레벨
        lines[1] = "\t".join(cols)
        s.data[skill_key] = "\n".join(lines)
        r = self.client.post(self.url, headers=AUTH, data=s.data)
        self.assertEqual(r.status_code, 302, r.get_data(as_text=True)[:500])

        row = self.db.execute('SELECT "성별", "스킬" FROM refined.aide WHERE item_id = %s', (self.item_id,)).fetchone()
        self.assertEqual(row[0], new_gender)
        self.assertEqual(row[1][0]["필요 레벨"]["모험"], 77)
        fields = {f for (f,) in self.db.execute("SELECT field FROM refined.overrides WHERE category = %s AND item_id = %s",
                                                (CATEGORY, self.item_id))}
        self.assertEqual(fields, {"성별", "스킬"})

        # 재적재(원본에서 다시 만듦)해도 사용자 수정은 남는다
        import build_refined_person
        build_refined_person.main()
        row = self.db.execute('SELECT "성별", "스킬" FROM refined.aide WHERE item_id = %s', (self.item_id,)).fetchone()
        self.assertEqual(row[0], new_gender)
        self.assertEqual(row[1][0]["필요 레벨"]["모험"], 77)

        # 상세 화면에 '수정됨' 표시
        self.assertIn("수정됨", self.client.get(f"/{CATEGORY}/{self.item_id}", headers=AUTH).get_data(as_text=True))

        # 되돌리기 → overrides에서 빠지고, 재적재하면 원본 값
        s = self.form()
        s.data["revert" + gender_key[1:]] = "1"
        self.assertEqual(self.client.post(self.url, headers=AUTH, data=s.data).status_code, 302)
        build_refined_person.main()
        row = self.db.execute('SELECT "성별" FROM refined.aide WHERE item_id = %s', (self.item_id,)).fetchone()
        self.assertEqual(row[0], self.before[0])

    def test_bad_input_shows_error_and_saves_nothing(self):
        s = self.form()
        s.data[self.field_key(s, "직업")] = "없는직업이름xyz"
        r = self.client.post(self.url, headers=AUTH, data=s.data)
        self.assertEqual(r.status_code, 200)
        self.assertIn("찾을 수 없음", r.get_data(as_text=True))
        n = self.db.execute("SELECT count(*) FROM refined.overrides WHERE category = %s AND item_id = %s",
                            (CATEGORY, self.item_id)).fetchone()[0]
        self.assertEqual(n, 0)

    def test_compare_uses_refined_and_edits(self):
        """비교 화면도 정제 데이터 — 웹앱에서 고친 값이 비교에 바로 보인다."""
        s = self.form()
        new_gender = "여성" if self.before[0] != "여성" else "남성"
        s.data[self.field_key(s, "성별")] = new_gender
        self.assertEqual(self.client.post(self.url, headers=AUTH, data=s.data).status_code, 302)
        with dho_webapp.app.test_request_context("/compare"):
            item = dho_webapp.load_compare_item(dho_webapp.get_db(), CATEGORY, self.item_id)
        self.assertTrue(item.get("refined"))
        self.assertIn({"label": "성별", "text": new_gender}, [{"label": a["label"], "text": a["text"]} for a in item["attrs"]])
        self.assertEqual(self.client.get(f"/compare?items={CATEGORY}:{self.item_id}", headers=AUTH).status_code, 200)

    def test_produce_uses_refined_recipe(self):
        """생산 계산·레시피 계획도 정제 레시피 — 재료 수량을 고치면(정제 행) 계산에 바로 반영된다."""
        rid, materials = self.db.execute(
            'SELECT item_id, "재료" FROM refined.recipe WHERE jsonb_array_length("재료") > 0 '
            "AND (\"재료\"->0->'아이템') ? 'item_id' ORDER BY item_id LIMIT 1").fetchone()
        changed = [dict(materials[0], 수량=987)] + materials[1:]
        try:
            self.db.execute('UPDATE refined.recipe SET "재료" = %s WHERE item_id = %s',
                            (psycopg.types.json.Jsonb(changed), rid))
            with dho_webapp.app.test_request_context("/"):
                tree = dho_webapp.build_produce_tree(dho_webapp.get_db(), rid, 2, {}, set(),
                                                     {"given": {}, "left": {}, "shown": set()}, {})
            self.assertEqual(tree[0]["qty"], 987)
            self.assertEqual(tree[0]["total"], 1974)
            page = self.client.get(f"/recipe/{rid}", headers=AUTH).get_data(as_text=True)
            self.assertEqual(page.count('id="recipe-plan"'), 1)
            self.assertIn('data-per="987"', page)
            self.assertEqual(self.client.get(f"/recipe/{rid}/produce?count=2", headers=AUTH).status_code, 200)
        finally:
            self.db.execute('UPDATE refined.recipe SET "재료" = %s WHERE item_id = %s',
                            (psycopg.types.json.Jsonb(materials), rid))

    def test_search_and_backlinks_follow_edit(self):
        """검색 글자·역링크도 정제 데이터 — 직업을 바꾸면 새 직업의 '참조하는 곳'에 나오고 옛 직업에서는 빠진다."""
        if not self.db.execute("SELECT to_regclass('refined.backlinks')").fetchone()[0]:
            self.skipTest("refined.backlinks 없음(refined_index.py 실행 필요)")
        old_job = self.db.execute('SELECT "직업" FROM refined.aide WHERE item_id = %s', (self.item_id,)).fetchone()[0]
        new_id, new_name = self.db.execute(
            "SELECT item_id, name FROM items_core WHERE category = 'job' AND item_id IS DISTINCT FROM %s AND name IN "
            "(SELECT name FROM items_core WHERE category = 'job' GROUP BY name HAVING count(*) = 1) ORDER BY item_id LIMIT 1",
            (old_job,)).fetchone()
        self.addCleanup(self._refresh_index)
        s = self.form()
        s.data[self.field_key(s, "직업")] = new_name
        self.assertEqual(self.client.post(self.url, headers=AUTH, data=s.data).status_code, 302)

        def linked(job_id):
            return self.db.execute(
                "SELECT count(*) FROM refined.backlinks WHERE target_category = 'job' AND target_item_id = %s "
                "AND source_category = %s AND source_item_id = %s", (job_id, CATEGORY, self.item_id)).fetchone()[0]
        self.assertEqual(linked(new_id), 1)
        if old_job is not None:
            self.assertEqual(linked(old_job), 0, "사용자가 고친 칸 자리의 원본 링크는 역링크에서 빠져야 함")
        text = self.db.execute("SELECT search_text FROM refined.search WHERE category = %s AND item_id = %s",
                               (CATEGORY, self.item_id)).fetchone()[0]
        self.assertIn(f"직업 {new_name}", text)
        page = self.client.get(f"/job/{new_id}", headers=AUTH).get_data(as_text=True)
        self.assertIn(f"/{CATEGORY}/{self.item_id}", page)

    def test_wiki_markdown_uses_refined(self):
        """위키 페이지 마크다운도 정제 데이터(상세와 같은 배치) — 고친 값이 위키 내용에 들어간다."""
        os.environ.setdefault("WIKI_ADMIN_EMAIL", "x")
        os.environ.setdefault("WIKI_ADMIN_PASS", "x")
        import build_wikijs_pages
        from psycopg.rows import dict_row
        s = self.form()
        new_gender = "여성" if self.before[0] != "여성" else "남성"
        s.data[self.field_key(s, "성별")] = new_gender
        self.assertEqual(self.client.post(self.url, headers=AUTH, data=s.data).status_code, 302)
        with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as db:
            md = build_wikijs_pages.build_markdown(db, CATEGORY, self.item_id, "이름", None)
        self.assertIn(f"- **성별**: {new_gender}", md)

    def _refresh_index(self):
        """tearDown이 정제 행을 되돌린 뒤 검색 글자·역링크도 되돌린다(addCleanup은 tearDown 다음에 돈다)."""
        import refined_index
        from psycopg.rows import dict_row
        with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as db:
            refined_index.refresh_item(db, CATEGORY, self.item_id)

    def test_raw_edit_still_available(self):
        r = self.client.get(self.url + "?raw=1", headers=AUTH)
        self.assertEqual(r.status_code, 200)
        self.assertIn('name="attr_label"', r.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
