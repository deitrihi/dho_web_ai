# quest_route.py 공략 → 정류지 파싱 테스트
import os
import unittest

from quest_route import parse_route


def link(category, item_id, name):
    return {"category": category, "item_id": item_id, "name": name}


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

    def test_sea_coordinate_on_next_line(self):
        text = ("1. 카나리아 앞바다 , 반도의 북쪽에서 인식.\n"
                "- 15594, 4152 근처 × 15594, 4152 + - 지도 출처 : 루아노")
        stop = parse_route(text, [CANARY])[0]
        self.assertEqual(stop["xy"], {"x": 15594, "y": 4152})
        self.assertEqual(stop["steps"][0]["notes"], ["- 15594, 4152 근처"])

    def test_city_note_coordinate_only_for_single_step_stop(self):
        """도시 단계 아래 줄 좌표는 단계가 하나인 정류지에만 — 여러 단계를 묶은 도시 정류지는 옮기지 않는다."""
        stop = parse_route("1. 스톡홀름을 나와서 북쪽에서 조우\n- 스톡홀름의 북쪽 880,1944부근",
                           [link("city", 11600, "스톡홀름")])[0]
        self.assertEqual(stop["xy"], {"x": 880, "y": 1944})
        stop = parse_route("1. 히혼 , 대화\n2. 히혼 , 광장에서 탐색\n× 100, 200", [HIHON])[0]
        self.assertIsNone(stop["xy"])

    def test_city_step_keeps_coordinate_as_point_from_city(self):
        """'고어에서 정서쪽 … (좌표 3193, 4111 부근)' — 도시 이름과 좌표를 같이 남기고, 도시 안 단계와는 합치지 않는다."""
        goa = link("city", 11682, "고어")
        text = "1. 고어 , 총독과 대화\n2. 고어에서 정서쪽 방향에서 포착 후 전투 (좌표 3193, 4111 부근)\n3. 고어 , 보고"
        stops = parse_route(text, [goa])
        self.assertEqual([(s["place"], s["xy"]) for s in stops],
                         [(goa, None), (goa, {"x": 3193, "y": 4111}), (goa, None)])

    def test_continuation_line_becomes_note(self):
        stops = parse_route("1. 히혼 , 대화\n※ 이벤트 대화 발생\n2. 낭트 , 대화", [HIHON, NANTES])
        self.assertEqual(stops[0]["steps"][0]["notes"], ["※ 이벤트 대화 발생"])

    def test_sub_numbered_steps(self):
        # '1-1.', '1-2.'처럼 가지 번호가 붙은 단계도 단계로 읽는다(예전에는 버려져 공략이 2.부터 보였다)
        stops = parse_route("1-1. 히혼 , 마스터와 대화\n1 - 2) 히혼 , 사무원과 대화\n2. 낭트 , 대화", [HIHON, NANTES])
        self.assertEqual([s["label"] for s in stops], ["히혼", "낭트"])
        self.assertEqual([(st["no"], st.get("sub")) for st in stops[0]["steps"]], [(1, 1), (1, 2)])
        self.assertNotIn("sub", stops[1]["steps"][0])
        self.assertIsNone(parse_route("3-4개 구입한다", [HIHON]))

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

    def test_free_text_and_unknown_place(self):
        self.assertIsNone(parse_route("동 지중해에서 해적 토벌", [CANARY]))
        self.assertIsNone(parse_route(None, []))
        self.assertIsNone(parse_route("1. 히혼 , 대화", [NANTES])[0]["place"])

    def test_place_by_refined_name_ignoring_spaces(self):
        """원본 링크 없이 정제 장소 이름으로 정하고, 공백 차이는 무시한다(퀘스트 17497)."""
        marseille, church = link("city", 11632, "마르세이유"), link("field", 12020, "마르세이유 교회 (서쪽)")
        stops = parse_route("1. 마르세이유, 마르세이유 교회(서쪽), 사제와 대화\n2. 마르세이유 교회(서쪽), 기도",
                            [marseille, church])
        self.assertEqual(stops[0]["place"], marseille)
        self.assertEqual(stops[0]["steps"][0]["text"], "마르세이유 교회(서쪽), 사제와 대화")
        self.assertEqual((stops[1]["place"], stops[1]["label"]), (church, "마르세이유 교회(서쪽)"))

    def test_prefix_picks_longest_name(self):
        marseille, church = link("city", 11632, "마르세이유"), link("field", 12020, "마르세이유 교회 (서쪽)")
        stop = parse_route("1. 마르세이유 교회(서쪽)에서 사제와 대화", [marseille, church])[0]
        self.assertEqual((stop["place"], stop["label"]), (church, "마르세이유 교회(서쪽)"))

    def test_period_separates_place_and_action(self):
        """'플리머스. 플리머스 항구관리와 대화'(1943161), '포항 저택 (서쪽) . 왼쪽 창문 앞에서 탐색'(18318)."""
        plymouth, house = link("city", 11612, "플리머스"), link("field", 12179, "포항 저택 (서쪽)")
        stop = parse_route("1. 플리머스. 플리머스 항구관리와 대화", [plymouth])[0]
        self.assertEqual((stop["place"], stop["steps"][0]["text"]), (plymouth, "플리머스 항구관리와 대화"))
        stop = parse_route("1. 포항 저택 (서쪽) . 왼쪽 창문 앞에서 탐색", [house])[0]
        self.assertEqual((stop["place"], stop["steps"][0]["text"]), (house, "왼쪽 창문 앞에서 탐색"))

    def test_departure_step_follows_previous_city(self):
        """'항구 출항하자마자 인식'(1943161)은 앞 도시 플리머스를 나온 직후 — 별도 정류지, 다음 도시 단계와 합치지 않는다."""
        plymouth = link("city", 11612, "플리머스")
        text = "1. 플리머스. 항구관리와 대화\n2. 항구 출항하자마자 인식\n3. 출항 후 조사\n4. 플리머스 , 보고"
        stops = parse_route(text, [plymouth])
        self.assertEqual([(s["label"], s.get("depart", False)) for s in stops],
                         [("플리머스", False), ("플리머스 출항 후", True), ("플리머스", False)])
        self.assertEqual(stops[1]["place"], plymouth)
        self.assertEqual([st["no"] for st in stops[1]["steps"]], [2, 3])
        self.assertIsNone(parse_route("1. 출항 후 연습선과 해전", [plymouth])[0]["place"])  # 앞 도시 없음
        stop = parse_route("1. 플리머스 , 대화\n2. 출항 후 인식 × 1, 2", [plymouth])[1]  # 좌표가 있으면 바다 지점
        self.assertEqual((stop["place"], stop["label"], stop["xy"]), (None, "플리머스 출항 후", {"x": 1, "y": 2}))

    def test_coordinates_written_in_text(self):
        """괄호·'좌표'·'근처' 표기 좌표도 바다 지점 좌표로 읽고, 글자는 그대로 둔다."""
        cases = {"1. 출항 후 남쪽에서 조우, 승리한다. (14459, 6070 근처)": (14459, 6070),
                 "1. 콴탄 해적과 해전발생(4435,4645 근처)": (4435, 4645),
                 "1. 북쪽으로 이동해 인식 (6410 5680 근처)": (6410, 5680),
                 "1. 사이(좌표 725, 3365 주변)에서 토벌": (725, 3365),
                 "1. 초계선 클릭 (좌표: 13600,4000)": (13600, 4000),
                 "1. 대서양 , 지정 좌표=15788,2792": (15788, 2792),
                 "1. 이오니아 해 , 좌표 (767, 3153) 인식": (767, 3153),
                 "1. 내려가면 515, 2164 근처에서 포착": (515, 2164),
                 "1. 포착 후 전투 (좌표 3193, 4111 부근, 갤리온 4척)": (3193, 4111),
                 "1. 함대와 전투를한다. (201, 3173)": (201, 3173)}
        for text, (x, y) in cases.items():
            self.assertEqual(parse_route(text, [CANARY])[0]["xy"], {"x": x, "y": y}, text)
        self.assertEqual(parse_route("1. 함대와 전투 (14459, 6070 근처)", [])[0]["steps"][0]["text"],
                         "함대와 전투 (14459, 6070 근처)")
        for text in ["1. 관리와 다시 대화 (200,000 두캇 필요)", "1. 프랑 4성, 92000, 6장", "1. 보상 (1,500)",
                     "1. 시대한정(18세기 : 1, 2, 3)", "1. 발전도 75,000 이상"]:
            self.assertIsNone(parse_route(text, [])[0]["xy"], text)

    def test_duplicate_name_is_not_resolved(self):
        places = [link("field", 875711, "포세이돈 신전"), link("dungeon", 875732, "포세이돈 신전")]
        self.assertIsNone(parse_route("1. 포세이돈 신전 , 조사", places)[0]["place"])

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


    def test_rank_purchases_by_start_buy_dest_distance(self):
        """구입처는 (출발 → 구입처 + 구입처 → 목적지) 거리순, 좌표 없는 곳은 뒤. 출발 후보가 여럿이면 합이 짧은 곳."""
        city = lambda n, i: {"category": "city", "item_id": i, "name": n}
        dist = lambda a, b: abs(a[0] - b[0])
        item = {"category": "tradeGoods", "item_id": 1, "name": "로즈마리"}
        opts = [{"place": city("먼곳", 1), "xy": (100, 0), "price": 10, "seller": "교역소주인", "cond": False},
                {"place": city("미상", 2), "xy": None, "price": 1, "seller": "교역소주인", "cond": False},
                {"place": city("중간", 3), "xy": (5, 0), "price": 99, "seller": "교역소주인", "cond": False}]
        starts = [{"place": city("멀리 출발", 4), "xy": (50, 0)}, {"place": city("출발", 5), "xy": (0, 0)}]
        start, rows = self.w.rank_quest_purchases(starts, (10, 0), [{"수량": 7, "아이템": item}],
                                                  {("tradeGoods", 1): opts}, dist)
        self.assertEqual(start["place"]["name"], "출발")
        self.assertEqual([o["place"]["name"] for o in rows[0]["options"]], ["중간", "먼곳", "미상"])
        self.assertEqual(rows[0]["qty"], 7)

    def test_auto_stops_start_buy_deliver(self):
        city = lambda n, i: {"category": "city", "item_id": i, "name": n}
        item = {"category": "tradeGoods", "item_id": 2660, "name": "로즈마리"}
        npc = {"category": "cityNpc", "item_id": 18927, "name": "다빈치"}
        buy = [{"item": item, "qty": 7, "options": [
            {"place": city("발렌시아", 11628), "xy": (1, 1), "price": 268, "seller": "교역소주인", "cond": False}]}]
        stops = self.w.auto_quest_stops({"place": city("사그레스", 1801042)}, buy, city("마르세이유", 11632), npc, "설명")
        self.assertEqual([s["label"] for s in stops], ["사그레스", "발렌시아", "마르세이유"])
        self.assertEqual(stops[1]["steps"][0]["text"], "교역소주인에게서 로즈마리 7개 구입 (268두캇 × 7 = 1,876두캇)")
        self.assertEqual(stops[2]["steps"][0]["text"], "다빈치에게 로즈마리 7개 전달")
        self.assertEqual(stops[2]["steps"][0]["refs"], [npc])
        self.assertEqual([st["no"] for s in stops for st in s["steps"]], [1, 2, 3])
        # 출발지에서 사면 한 정류지로 합친다
        buy[0]["options"][0]["place"] = city("사그레스", 1801042)
        stops = self.w.auto_quest_stops({"place": city("사그레스", 1801042)}, buy, city("마르세이유", 11632), None, None)
        self.assertEqual(len(stops), 2)
        self.assertEqual(stops[1]["steps"][0]["text"], "로즈마리 7개 전달 (받는 사람은 퀘스트 설명 참고)")
        # 두캇 판매처가 없는 아이템은 정류지 없이 수주 단계 메모로
        buy[0]["options"] = []
        stops = self.w.auto_quest_stops({"place": city("사그레스", 1801042)}, buy, city("마르세이유", 11632), None, None)
        self.assertEqual([s["label"] for s in stops], ["사그레스", "마르세이유"])
        self.assertIn("두캇 판매처가 없어", stops[0]["steps"][0]["notes"][0])

    def test_start_nearest_to_dest_when_nothing_to_buy(self):
        city = lambda n, i: {"category": "city", "item_id": i, "name": n}
        item = {"category": "consumable", "item_id": 1, "name": "신약"}
        starts = [{"place": city("먼곳", 1), "xy": (100, 0)}, {"place": city("가까운곳", 2), "xy": (8, 0)}]
        start, _ = self.w.rank_quest_purchases(starts, (10, 0), [{"수량": 1, "아이템": item}], {},
                                               lambda a, b: abs(a[0] - b[0]))
        self.assertEqual(start["place"]["name"], "가까운곳")

    def test_quest_route_page_auto_guide(self):
        """공략 없는 로즈마리 납품(1806067): 사그레스 → 발렌시아 → 마르세이유 다빈치."""
        with self.w.app.test_request_context():
            db = self.w.get_db()
            quest = db.execute('SELECT q.*, ic.description FROM refined.quest q JOIN items_core ic '
                               "ON ic.category = 'quest' AND ic.item_id = q.item_id WHERE q.item_id = 1806067").fetchone()
            if quest is None or quest["공략"]:
                self.skipTest("로즈마리 납품 퀘스트 없음 또는 공략이 생김")
            purchases, stops, mode = self.w.quest_guide_extras(db, quest, quest["description"], [])
        self.assertEqual(mode, "auto")
        self.assertEqual([s["label"] for s in stops], ["사그레스", "발렌시아", "마르세이유"])
        self.assertEqual(stops[-1]["steps"][0]["refs"][0]["name"], "다빈치")
        self.assertEqual(purchases[0]["options"][0]["place"]["name"], "발렌시아")

    def test_supplement_stops_renumber(self):
        city = lambda n, i: {"category": "city", "item_id": i, "name": n}
        head = [{"place": city("세비야", 1), "label": "세비야", "steps": [{"no": 1, "text": "퀘스트 수주"}]},
                {"place": city("팔마", 2), "label": "팔마", "steps": [{"no": 2, "text": "구입"}]}]
        route = [{"place": city("바르셀로나", 3), "label": "바르셀로나", "steps": [{"no": 1, "text": "전달"}]}]
        stops = self.w.supplement_quest_stops(head, route)
        self.assertEqual([(st["no"], st.get("auto")) for s in stops for st in s["steps"]],
                         [(1, True), (2, True), (3, None)])
        self.assertEqual(route[0]["steps"][0]["no"], 1)  # 원본은 그대로

    def test_simple_delivery_guide_is_supplemented(self):
        """공략이 '바르셀로나 교역소주인에게 올리브 전달' 한 줄(364043) → 세비야 수주 → 구입 → 공략 전달 단계.
        구입 안내가 있는 공략은 보충하지 않는다."""
        with self.w.app.test_request_context():
            db = self.w.get_db()
            quest = db.execute('SELECT q.*, ic.description FROM refined.quest q JOIN items_core ic '
                               "ON ic.category = 'quest' AND ic.item_id = q.item_id WHERE q.item_id = 364043").fetchone()
            row = db.execute("SELECT stops FROM refined.quest_route WHERE item_id = 364043").fetchone()
            if quest is None or row is None or len(row["stops"]) != 1:
                self.skipTest("올리브 납품(364043) 공략이 바뀜")
            route = self.w.resolve_quest_stops(db, row["stops"])
            _, stops, mode = self.w.quest_guide_extras(db, quest, quest["description"], route)
            self.assertEqual(mode, "supplement")
            self.assertEqual(stops[0]["label"], "세비야")
            self.assertTrue(stops[1]["steps"][0]["auto"])
            self.assertEqual(stops[-1]["steps"], [{**route[0]["steps"][0], "no": 3}])
            _, stops, mode = self.w.quest_guide_extras(db, {**quest, "공략": quest["공략"] + " (팔마에서 구입)"},
                                                       None, route)
            # 구입 단계는 안 붙이고, 첫 정류지(바르셀로나)가 의뢰 장소가 아니라 세비야 수주만 붙인다
            self.assertEqual(mode, "accept")
            self.assertEqual([s["label"] for s in stops], ["세비야", "바르셀로나"])
            self.assertEqual(stops[1]["steps"], [{**route[0]["steps"][0], "no": 2}])

    def guide(self, item_id, labels):
        with self.w.app.test_request_context():
            g = self.w.quest_guide(self.w.get_db(), item_id)
        if g is None or [s["label"] for s in g["stops"]][-len(labels):] != labels:
            self.skipTest(f"퀘스트 {item_id} 공략이 바뀜")
        return g

    def test_accept_stop_when_route_starts_elsewhere(self):
        """초급 상인과정 수료 검정 시험(1806027): 공략은 리스본부터지만 의뢰 장소 사그레스에서 수주해야 한다."""
        g = self.guide(1806027, ["리스본", "파루"])
        self.assertEqual(g["mode"], "accept")
        self.assertEqual([s["label"] for s in g["stops"]], ["사그레스", "리스본", "파루"])
        self.assertEqual(g["stops"][0]["steps"], [{"no": 1, "text": "퀘스트 수주", "notes": [], "refs": [],
                                                   "tags": [], "auto": True}])
        self.assertEqual([st["no"] for s in g["stops"][1:] for st in s["steps"]], [2, 3])

    def test_accept_stop_picks_request_city_nearest_first_stop(self):
        """바다 속의 악마(15898): 의뢰 장소 런던·세비야·제노바 중 첫 장소 아르긴에 가장 가까운 세비야."""
        g = self.guide(15898, ["아르긴", "북대서양"])
        self.assertEqual(g["stops"][0]["label"], "세비야")

    def test_accept_stop_inside_request_city(self):
        """모험가라는 상인(16023): 첫 정류지 리스본 주점이 의뢰 도시 리스본 안이어도 공략은 수주부터 — 리스본 수주를 앞에 붙인다."""
        g = self.guide(16023, ["리스본 주점"])
        self.assertEqual(g["mode"], "accept")
        self.assertEqual([s["label"] for s in g["stops"]], ["리스본", "리스본 주점"])
        self.assertEqual([(st["no"], st["text"]) for st in g["stops"][0]["steps"]], [(1, "퀘스트 수주")])
        self.assertEqual(g["stops"][1]["steps"][0]["no"], 2)

    def test_supplement_merges_same_place(self):
        """수주 정류지와 공략 첫 정류지가 같은 곳이면 한 정류지로 묶고 수주가 맨 앞."""
        city = {"category": "city", "item_id": 1, "name": "세비야"}
        head = [{"place": city, "label": "세비야", "xy": None, "steps": [{"no": 1, "text": "퀘스트 수주"}]}]
        route = [{"place": city, "label": "세비야", "xy": None, "steps": [{"no": 1, "text": "대화"}]},
                 {"place": {**city, "item_id": 2}, "label": "팔마", "xy": None, "steps": [{"no": 2, "text": "전달"}]}]
        stops = self.w.supplement_quest_stops(head, route)
        self.assertEqual([[(st["no"], st["text"]) for st in s["steps"]] for s in stops],
                         [[(1, "퀘스트 수주"), (2, "대화")], [(3, "전달")]])

    def test_refresh_quest_route_uses_edited_text(self):
        """수정 화면 저장 때 그 퀘스트 동선을 수정본으로 다시 만든다(트랜잭션 롤백, DB 그대로)."""
        import psycopg
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            row = conn.execute("SELECT item_id FROM refined.quest ORDER BY item_id LIMIT 1").fetchone()
            sea = conn.execute("SELECT item_id, name FROM refined.sea ORDER BY item_id LIMIT 1").fetchone()
            if row is None or sea is None:
                self.skipTest("정제 퀘스트·해역 없음")
            sea = {"item_id": sea[0], "text": sea[1]}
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

    def combo_stop(self, name, x, *nos):
        return {"place": {"category": "city", "item_id": hash(name) % 1000, "name": name}, "label": name,
                "xy": None, "map_xy": (x, 0) if x is not None else None, "sea": False,
                "steps": [{"no": n, "text": f"{name} {n}"} for n in nos]}

    def merged(self, *seqs):
        out = self.w.merge_quest_stops(list(seqs), lambda a, b: abs(a[0] - b[0]))
        return [(s["label"], [(st["quest"], st["no"]) for st in s["steps"]]) for s in out]

    def test_merge_interleaves_by_distance_and_joins_same_place(self):
        """A: X → Y(멀리), B: X → Z(가까이) → X에서 둘 다 수주, Z(B) 먼저 들렀다 Y(A)."""
        a = [self.combo_stop("X", 0, 1), self.combo_stop("Y", 100, 2)]
        b = [self.combo_stop("X", 0, 1), self.combo_stop("Z", 10, 2)]
        self.assertEqual(self.merged(a, b), [("X", [(0, 1), (1, 1)]), ("Z", [(1, 2)]), ("Y", [(0, 2)])])

    def test_merge_keeps_each_quest_order(self):
        """A는 Y → X 순서라 B의 X를 A의 X와 같이 처리한다(B를 먼저 X에서 해도 거리는 같지만 A 먼저)."""
        a = [self.combo_stop("Y", 100, 1), self.combo_stop("X", 0, 2)]
        b = [self.combo_stop("X", 0, 1)]
        self.assertEqual(self.merged(a, b), [("Y", [(0, 1)]), ("X", [(0, 2), (1, 1)])])

    def test_merge_unlocated_stop_stays_at_previous_place(self):
        """좌표 없는 정류지는 같은 퀘스트 직전 장소에 있다고 보고 끼운다."""
        a = [self.combo_stop("X", 0, 1), self.combo_stop("?", None, 2), self.combo_stop("Y", 100, 3)]
        b = [self.combo_stop("Z", 100, 1)]
        self.assertEqual(self.merged(a, b), [("X", [(0, 1)]), ("?", [(0, 2)]), ("Y", [(0, 3)]), ("Z", [(1, 1)])])

    def test_merge_single_quest_is_unchanged(self):
        a = [self.combo_stop("X", 0, 1, 2), self.combo_stop("Y", 5, 3)]
        self.assertEqual(self.merged(a), [("X", [(0, 1), (0, 2)]), ("Y", [(0, 3)])])
        self.assertEqual(self.merged(), [])

    def test_merge_prefers_shared_visit_with_stop_penalty(self):
        """올리브 납품(세비야 → 팔마 → 바르셀로나) + 샐러맨더를 잡아라(마르세이유 → 바르셀로나 → …): 거리만 보면 B를 다
        끝내고 A를 하는 게 조금 짧지만, 정류지 벌점으로 바르셀로나를 한 번에 들른다."""
        with self.w.app.test_request_context():
            db = self.w.get_db()
            gs = [self.w.quest_guide(db, i) for i in (364043, 15896)]
        labels = [[s["label"] for s in g["stops"]] if g else None for g in gs]
        if labels != [["세비야", "팔마", "바르셀로나"], ["마르세이유", "바르셀로나", "마르세이유", "세우타", "모로코 서쪽 해안"]]:
            self.skipTest("두 퀘스트 공략이 바뀜")
        out = self.w.merge_quest_stops([g["stops"] for g in gs], self.w.sea_distance, self.w.QUEST_STOP_PENALTY)
        self.assertEqual([(s["label"], [(st["quest"], st["no"]) for st in s["steps"]]) for s in out][:4],
                         [("세비야", [(0, 1)]), ("팔마", [(0, 2)]), ("마르세이유", [(1, 1), (1, 2)]),
                          ("바르셀로나", [(0, 3), (1, 3)])])  # 마르세이유 1 = 공략 앞에 붙인 수주

    def test_report_stop_returns_to_first_stop_or_report_city(self):
        """돌아가기 = 첫 정류지로 보고 단계 추가(번호는 이어서), 보고 도시 = 그 도시, 의뢰 장소 없으면 그대로."""
        stops = [self.combo_stop("X", 0, 1), self.combo_stop("Y", 100, 2, 3)]
        guide = {"quest": {"의뢰 장소": [{"category": "city", "item_id": 1, "name": "X"}]}, "stops": stops}
        out = self.w.with_report_stop(guide, None)
        self.assertEqual(out[-1]["label"], "X")
        self.assertEqual([(st["no"], st["text"], st["auto"]) for st in out[-1]["steps"]], [(4, "퀘스트 보고", True)])
        self.assertEqual(self.w.with_report_stop(guide, self.combo_stop("Z", 50))[-1]["label"], "Z")
        self.assertEqual(self.w.with_report_stop({**guide, "quest": {"의뢰 장소": None}}, None), stops)

    def test_return_option_visits_black_sea_before_egypt(self):
        """상급 모험가과정 고고(1806296)+지리(1824010)의 정류지 좌표: 복귀를 안 세면 흑해 인식이 마지막, 사그레스로 돌아가
        보고하면 아테네 다음 흑해를 먼저 들르고 이집트에서 돌아온다(복귀 포함 96 짧음)."""
        def stop(name, xy, *nos):
            return {**self.combo_stop(name, None, *nos), "map_xy": xy}
        head = [("사그레스", (15786, 3232)), ("세비야", (15902, 3270))]
        a = [stop(n, xy, i + 1) for i, (n, xy) in enumerate(head + [("알렉산드리아", (1344, 3534)), ("카이로", (1382, 3601))])]
        b = [stop(n, xy, i + 1) for i, (n, xy) in enumerate(head + [("아테네", (1088, 3257)), ("흑해", (1515, 2876))])]
        quest = {"의뢰 장소": [{"category": "city", "item_id": 1801042, "name": "사그레스"}]}

        def order(*seqs):
            return [s["label"] for s in self.w.merge_quest_stops(list(seqs), self.w.sea_distance, self.w.QUEST_STOP_PENALTY)]
        self.assertEqual(order(a, b), ["사그레스", "세비야", "아테네", "알렉산드리아", "카이로", "흑해"])
        back = [self.w.with_report_stop({"quest": quest, "stops": q}, None) for q in (a, b)]
        self.assertEqual(order(*back), ["사그레스", "세비야", "아테네", "흑해", "알렉산드리아", "카이로", "사그레스"])

    def test_combo_report_options_page(self):
        """돌아가기 체크 = 보고 도시 무시(빈 값), 보고 도시만 = 그 도시 보고. 퀘스트마다 보고 단계 하나씩."""
        h = {"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"}
        c = self.w.app.test_client()
        base = c.get("/quest/route?items=1806296,1824010", headers=h).get_data(as_text=True)
        if "상급 모험가과정" not in base:
            self.skipTest("두 퀘스트가 없음")
        self.assertNotIn("퀘스트 보고", base)
        page = c.get("/quest/route?items=1806296,1824010&return=1&report=리스본", headers=h).get_data(as_text=True)
        self.assertEqual(page.count("퀘스트 보고"), 2)
        self.assertIn('name="return" value="1" checked', page)
        self.assertIn('name="report" value=""', page)
        page = c.get("/quest/route?items=1806296,1824010&report=리스본", headers=h).get_data(as_text=True)
        self.assertIn('name="report" value="리스본"', page)
        self.assertEqual(page.count("퀘스트 보고"), 2)
        self.assertEqual(c.get("/public/quest/route?items=1806296&return=1").status_code, 200)

    def test_quest_place_label(self):
        city = lambda n: {"category": "city", "item_id": 0, "name": n}
        self.assertEqual(self.w.quest_place_label([city("리스본")]), "[리스본]")
        self.assertEqual(self.w.quest_place_label([city(n) for n in "ABCDE"]), "[A, B, C 외 2]")
        self.assertEqual(self.w.quest_place_label(None), "")

    def test_quest_search_shows_request_place(self):
        """같은 이름 퀘스트(안전대책)가 검색 결과에서 수주 위치로 구분된다. 퀘스트가 아니면 place 없음."""
        h = {"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"}
        c = self.w.app.test_client()
        res = c.get("/compare/search?category=quest&q=안전대책", headers=h).get_json()["results"]
        places = [r.get("place") for r in res if r["name"] == "안전대책"]
        if len(places) < 2:
            self.skipTest("안전대책 퀘스트가 여럿 아님")
        self.assertIn("[리스본]", places)
        self.assertEqual(len(set(places)), len(places))
        res = c.get("/compare/search?category=recipe&q=올리브", headers=h).get_json()["results"]
        self.assertFalse(any("place" in r for r in res))

    def test_full_search_page_shows_request_place(self):
        """일반 검색 결과 페이지(/search)도 퀘스트 이름 앞에 수주 위치."""
        r = self.w.app.test_client().get("/search?q=안전대책",
                                         headers={"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"})
        html = r.get_data(as_text=True)
        if html.count(">안전대책</a>") < 2:
            self.skipTest("안전대책 퀘스트가 여럿 아님")
        self.assertIn('me-1">[리스본]</span>안전대책</a>', html)

    def test_quest_combo_page(self):
        """올리브 납품(364043) + 로즈마리 납품(1806067) 통합 공략 페이지 — 두 퀘스트 단계가 다 들어가고, 3번째는 무시."""
        with self.w.app.test_request_context():
            db = self.w.get_db()
            guides = [self.w.quest_guide(db, i) for i in (364043, 1806067)]
        if not all(g and g["stops"] for g in guides):
            self.skipTest("두 퀘스트 공략 동선 없음")
        r = self.w.app.test_client().get("/quest/route?items=364043,1806067,364043,999",
                                         headers={"Authorization": f"Bearer {os.environ['ADMIN_TOKEN']}"})
        self.assertEqual(r.status_code, 200)
        html = r.get_data(as_text=True)
        for g in guides:
            self.assertIn(g["quest"]["name"], html)
        steps = sum(len(s["steps"]) for g in guides for s in g["stops"])
        self.assertIn(f"단계 {steps}개", html)


if __name__ == "__main__":
    unittest.main()
