# quest_route.py 공략 → 정류지 파싱 테스트
import os
import unittest

from quest_route import parse_route


def link(category, item_id, text):
    return {"category": category, "item_id": item_id, "text": text}


HIHON, NANTES = link("city", 11617, "히혼"), link("city", 11615, "낭트")
CANARY = link("sea", 3141, "카나리아 앞바다")


class ParseRouteTest(unittest.TestCase):
    def test_groups_consecutive_same_place(self):
        text = ("1. 히혼 , 무뚝뚝한 소년과 대화\n2. 히혼 , 고상한 소녀와 대화\n"
                "3. 낭트 , 교역소주인과 대화 (라일락 1상자 사서간다)\n4. 히혼 , 고상한 소녀와 대화")
        stops = parse_route(text, [HIHON, NANTES])
        self.assertEqual([s["label"] for s in stops], ["히혼", "낭트", "히혼"])
        self.assertEqual([st["no"] for st in stops[0]["steps"]], [1, 2])
        self.assertEqual(stops[1]["steps"][0]["text"], "교역소주인과 대화 (라일락 1상자 사서간다)")
        self.assertEqual(stops[0]["place"], {"category": "city", "item_id": 11617, "name": "히혼"})

    def test_sea_coordinate_and_map_source_removed(self):
        text = "1. 카나리아 앞바다 , 밤 중에 인식 × 15586, 3616 + - 지도 출처 : 루아노"
        stop = parse_route(text, [CANARY])[0]
        self.assertEqual(stop["xy"], {"x": 15586, "y": 3616})
        self.assertEqual(stop["steps"][0]["text"], "밤 중에 인식")

    def test_city_step_does_not_keep_coordinate(self):
        stop = parse_route("1. 히혼 , 광장에서 탐색 × 100, 200", [HIHON])[0]
        self.assertIsNone(stop["xy"])

    def test_continuation_line_becomes_note(self):
        stops = parse_route("1. 히혼 , 대화\n※ 이벤트 대화 발생\n2. 낭트 , 대화", [HIHON, NANTES])
        self.assertEqual(stops[0]["steps"][0]["notes"], ["※ 이벤트 대화 발생"])

    def test_request_city(self):
        req = [{"category": "city", "item_id": 1, "name": "리스본"}]
        stop = parse_route("1. 의뢰도시 , 주점주인에게 보고", [], req)[0]
        self.assertEqual(stop["place"], req[0])
        many = req + [{"category": "city", "item_id": 2, "name": "세비야"}]
        stop = parse_route("1. 의뢰도시 , 보고", [], many)[0]
        self.assertIsNone(stop["place"])
        self.assertEqual(stop["label"], "의뢰 도시 (리스본 / 세비야)")

    def test_place_link_at_start_without_comma(self):
        brunei = link("city", 5, "브루나이")
        stop = parse_route("1. 브루나이에 입항하여 폐허를 클릭", [brunei])[0]
        self.assertEqual(stop["place"]["item_id"], 5)
        self.assertEqual(stop["steps"][0]["text"], "브루나이에 입항하여 폐허를 클릭")

    def test_unresolved_step_is_kept_without_place(self):
        stops = parse_route("1. 파루와 세비야 중간에서 생태조사(좌표 15811, 3400)", [])
        self.assertIsNone(stops[0]["place"])
        self.assertEqual(stops[0]["label"], "")

    def test_free_text_and_non_place_links(self):
        self.assertIsNone(parse_route("동 지중해에서 해적 토벌", [CANARY]))
        self.assertIsNone(parse_route(None, []))
        quest = link("quest", 9, "히혼")
        self.assertIsNone(parse_route("1. 히혼 , 대화", [quest])[0]["place"])

    def test_edited_coordinate_and_pasted_image_line(self):
        """웹앱 수정본 표기 'x:5680, y:4285'와 붙여넣은 이미지 줄(plan-quest-route-images.md)."""
        img = "![paste-1.png](https://wiki.example/dho/quest/1/paste-1.png)"
        text = f"1. 히혼 , 대화\n2. 카나리아 앞바다 , 생태 조사.  x:5680, y:4285\n{img}\n 지도 출처 : 루아노"
        stops = parse_route(text, [HIHON, CANARY])
        self.assertEqual(stops[1]["xy"], {"x": 5680, "y": 4285})
        self.assertEqual(stops[1]["steps"][0]["text"], "생태 조사.")
        self.assertEqual(stops[1]["steps"][0]["notes"], [img])
        self.assertEqual(parse_route("1. 카나리아 앞바다 , 조사 X:1, Y:2", [CANARY])[0]["xy"], {"x": 1, "y": 2})


@unittest.skipUnless(os.environ.get("DATABASE_URL"), "DATABASE_URL 필요(웹앱 import)")
class QuestMapTest(unittest.TestCase):
    """웹앱의 퀘스트 동선 지도 함수(DB 없이 도는 부분)."""

    @classmethod
    def setUpClass(cls):
        for k, v in {"GOOGLE_CLIENT_ID": "t", "GOOGLE_CLIENT_SECRET": "t", "SECRET_KEY": "t", "ADMIN_TOKEN": "t"}.items():
            os.environ.setdefault(k, v)
        import dho_webapp
        cls.w = dho_webapp

    def stop(self, name, xy, sea=False):
        return {"place": {"category": "city", "item_id": 0, "name": name}, "label": name, "map_xy": xy, "sea": sea}

    def test_sea_center_wraps(self):
        self.assertEqual(self.w._sea_center({"서": 15104, "동": 15872, "북": 3584, "남": 4096}), (15488, 3840))
        self.assertEqual(self.w._sea_center({"서": 16000, "동": 400, "북": 0, "남": 100}), (16392 % 16384, 50))

    def test_action_tags(self):
        self.assertEqual(self.w.quest_action_tags("관찰 후 생태조사, 다시 대화"), ["관찰", "생태조사", "대화"])

    def test_same_position_marks_merge_and_single_point_has_no_map(self):
        stops = [self.stop("런던", (16000, 2400)), self.stop("옥스포드", (16000, 2400))]
        self.assertIsNone(self.w.build_quest_map(stops))
        stops.insert(0, self.stop("리스본", (15784, 3044)))
        m = self.w.build_quest_map(stops)
        self.assertEqual([(k["label"], k["name"]) for k in m["marks"]], [("1", "리스본"), ("2·3", "런던 / 옥스포드")])

    def test_sea_point_leg_is_dashed(self):
        port = next(iter(self.w.SEA_PATH_NODE), None)
        if port is None:
            self.skipTest("sea_paths.json 없음")
        pieces = self.w.quest_leg_px(port, (port[0] + 40, port[1] + 40))
        self.assertEqual([d for d, _ in pieces], [True])


    def test_refresh_quest_route_uses_edited_text(self):
        """수정 화면 저장 때 그 퀘스트 동선을 수정본으로 다시 만든다(트랜잭션 롤백, DB 그대로)."""
        import psycopg
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            row = conn.execute("SELECT q.item_id, a.links_json FROM refined.quest q JOIN raw_attrs a "
                               "ON a.category = 'quest' AND a.item_id = q.item_id AND a.label = '공략' "
                               "WHERE a.links_json LIKE '%\"sea\"%' ORDER BY q.item_id LIMIT 1").fetchone()
            if row is None:
                self.skipTest("바다 링크가 있는 퀘스트 공략 없음")
            sea = next(l for l in __import__("json").loads(row[1]) if l["category"] == "sea")
            img = f"![p.png]({self.w.WIKIJS_PUBLIC_URL}/p.png)"
            conn.execute('UPDATE refined.quest SET "공략" = %s WHERE item_id = %s',
                         (f"1. {sea['text']} , 조사 x:10, y:20\n{img}", row[0]))
            self.w.refresh_quest_route(conn, row[0])
            [stops] = conn.execute("SELECT stops FROM refined.quest_route WHERE item_id = %s", (row[0],)).fetchone()
            self.assertEqual((stops[0]["place"]["item_id"], stops[0]["xy"]), (sea["item_id"], {"x": 10, "y": 20}))
            self.assertEqual(stops[0]["steps"][0]["notes"], [img])
            conn.execute('UPDATE refined.quest SET "공략" = NULL WHERE item_id = %s', (row[0],))
            self.w.refresh_quest_route(conn, row[0])  # 번호 단계가 없어지면 동선 행도 지운다
            self.assertIsNone(conn.execute("SELECT 1 FROM refined.quest_route WHERE item_id = %s", (row[0],)).fetchone())
            conn.rollback()


if __name__ == "__main__":
    unittest.main()
