# 클라우드 개발용 빈 DB에 원본 테이블과 가상 항목을 넣는 스크립트(실제 게임 데이터 아님). dev/setup_cloud.sh가 부른다
"""
python dev/fake_data.py schema   # 확장, 원본 테이블, 카테고리 목록. 뒤이어 build_refined_all.py가 빈 정제 테이블을 만든다
python dev/fake_data.py items    # 가상 항목. 정제 테이블에 바로 넣으므로 build_refined_all.py를 다시 돌리면 사라진다

다른 기능을 확인할 때는 ITEMS에 필요한 항목을 더한다.
"""
import os
import sys

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from build_category_localization import GROUPS, LABELS
from build_sea_survey import load_points
from migrate_to_postgres import INDEX_DDL, TABLE_DDL
from refined_db import param_ident


def ref(category: str, item_id: int) -> dict:
    return {"category": category, "item_id": item_id, "name": ITEMS[category][item_id]["name"]}


def span(lo: int, hi: int) -> dict:
    return {"최소": lo, "최대": hi, "기대": (lo + hi) / 2}


def ship(name, use, size, drive, material, stats, load, limit) -> dict:
    return {"name": name, "용도": use, "선박 크기": size, "추진 방식": drive, "기본 재질": material,
            "강화 횟수": 7, "기본 강화": 5, "재강화": 2,
            **dict(zip(("내구도", "세로돛", "가로돛", "조력", "선회", "내파", "장갑"), stats)),
            **dict(zip(("선실", "필요 선원", "포실", "창고"), load)),
            "강화 상한": dict(zip(("내구도", "세로돛", "가로돛", "선회", "내파", "장갑", "선실", "포실", "창고"), limit))}


# {카테고리: {item_id: {name, 정제 칸…}}}
ITEMS = {
    "shipBaseMaterial": {
        1: {"name": "가상 너도밤나무", "내구도(%)": 100, "세로돛(%)": 100, "가로돛(%)": 100, "일반 건조": True},
        2: {"name": "가상 철판", "내구도(%)": 140, "세로돛(%)": 90, "가로돛(%)": 90, "일반 건조": True},
    },
    "shipSkill": {
        1: {"name": "가상 기본 스킬", "자동효과": True, "범위": "자신", "전용함 스킬": {"가능": True, "재료": []}},
        2: {"name": "가상 추가 스킬", "행동력": 30, "범위": "함대", "전용함 스킬": {"가능": False, "재료": []}},
        # 이름은 선박 제한(static/ship_exclusive_skill.js)을 확인하려고 실제 스킬 이름을 쓴다. 재료는 가상
        3: {"name": "급가속", "행동력": 30, "범위": "자신"},
        4: {"name": "사령탑", "자동효과": True, "범위": "함대"},
        5: {"name": "노 젓기보조", "자동효과": True, "범위": "자신"},
        6: {"name": "조리실", "자동효과": True, "범위": "자신"},
    },
    "consumable": {1: {"name": "가상 목공도구"}},
    "shipMaterial": {
        1: {"name": "가상 일반 돛", "재료 종류": "돛", "성능 범위": {"세로돛": span(0, 20), "가로돛": span(0, 10)}},
        2: {"name": "가상 캐시 돛", "재료 종류": "돛", "성능 범위": {"세로돛": span(20, 40), "내파": span(-2, 0)}},
        3: {"name": "가상 대형 포문", "재료 종류": "포문", "장착 선박 크기": "대형", "성능 범위": {"포실": span(4, 10)}},
        4: {"name": "가상 보강재", "재료 종류": "일반", "성능 범위": {"내구도": span(10, 30), "선회": span(-1, 0)}},
        5: {"name": "가상 장갑재", "재료 종류": "일반", "성능 범위": {"장갑": span(1, 3), "창고": span(-10, 0)}},
        6: {"name": "가상 철판 재질", "재료 종류": "재질", "성능 범위": {"내구도": span(0, 20)}, "선박 기본 재질": 2},
        7: {"name": "가상 선체", "재료 종류": "선체"},
    },
    "ship": {
        1: ship("가상 대형 범선", "전투용", "대형1", "범선", 1, (1000, 300, 250, 0, 12, 14, 30), (200, 90, 120, 400),
                (200, 80, 80, 5, 5, 10, 40, 40, 100)),
        2: ship("가상 중형 철판선", "교역용", "중형1", "범선", 2, (700, 180, 225, 0, 13, 11, 20), (100, 45, 50, 600),
                (150, 60, 60, 4, 4, 8, 20, 20, 120)),
        3: ship("가상 소형 갤리", "모험용", "소형1", "갤리", 1, (200, 90, 80, 40, 14, 8, 5), (40, 15, 10, 100),
                (60, 30, 30, 3, 3, 3, 10, 5, 30)),
    },
    "gradePerformance": {
        n: {"name": f"가상 대형 그레이드 {n}", "선박 크기": "대형", "선박 형식": "가상 형식", "그레이드": n,
            "누적 수치": {"내구도": 10 * n, "세로돛": 5 * n}} for n in (1, 2, 3)
    },
    "gradeBonus": {
        1: {"name": "가상 내구 보너스", "분류": "기본 성능", "성능 강화": {"내구도": {"소형1": 10, "중형1": 20, "대형1": 40}}},
    },
}
for s in ITEMS["ship"].values():
    s["선박 스킬"] = [
        {"스킬": ref("shipSkill", 1), "필요 재료": []},
        {"스킬": ref("shipSkill", 2), "필요 재료": [ref("shipMaterial", 1), ref("shipMaterial", 7)]},
    ]

for i in (3, 4, 5, 6):
    ITEMS["shipSkill"][i]["전용함 스킬"] = {"가능": True, "재료": [
        {"아이템": ref("consumable", 1), "수량": 10}, {"아이템": ref("shipMaterial", 7), "수량": 1}]}
    if i != 6:  # 하나는 조선 랭크·건조증을 모르는 스킬로 둔다
        ITEMS["shipSkill"][i] |= {"전용함 조선 랭크": 15, "전용함 건조증": 3}

# 이어지는 퀘스트 세 개와 도시 — 할 일 계획·한눈에 보기 확인용
ITEMS["city"] = {
    1: {"name": "가상 런던", "도시 종류": "본거지", "좌표": {"x": 16200, "y": 2700}},
    2: {"name": "가상 암스테르담", "도시 종류": "본거지", "좌표": {"x": 200, "y": 2650}},
}
ITEMS["quest"] = {}
for i, name in enumerate(("가상 왕의 땅", "가상 섬의 도자기", "가상 바다의 해후"), start=1):
    ITEMS["quest"][i] = {
        "name": name, "계열": "모험", "의뢰 장소": [ref("city", 1)],
        "필요 조건": [{"종류": "선행 퀘스트", "내용": ITEMS["quest"][i - 1]["name"], "대상": [ref("quest", i - 1)]}] if i > 1 else []}
# 새 항목 등록 화면의 표 칸은 기존 값에서 구성을 정하므로 표가 있는 퀘스트를 하나 둔다
ITEMS["skill"] = {1: {"name": "가상 탐색"}, 2: {"name": "가상 인식"},
                  3: {"name": "항해기술"}, 4: {"name": "병기기술"}, 5: {"name": "관리기술"}}
# 선박 목록의 선박 스킬 필터 확인용 — 이름은 필터가 나누는 실제 기술 이름, 레벨과 배별 보유는 가상. 사령탑은 두 기술이 필요
for i, needs in {1: [3], 2: [4], 3: [3], 4: [4, 5], 5: [3], 6: [5]}.items():
    ITEMS["shipSkill"][i]["필요 스킬"] = [{"스킬": ref("skill", n), "레벨": 5} for n in needs]
for i, extra in {1: (3, 4), 2: (4, 6), 3: (3, 5)}.items():
    ITEMS["ship"][i]["선박 스킬"] += [{"스킬": ref("shipSkill", n), "필요 재료": [ref("shipMaterial", 7)]} for n in extra]
ITEMS["quest"][1] |= {"종류": "일반", "난이도": 3, "보상금": 56000, "공략": "1. 가상 암스테르담, 주점주인과 대화",
                      "필요 스킬": [{"스킬": ref("skill", 1), "레벨": 2}],
                      "보상 아이템": [{"아이템": ref("consumable", 1), "수량": 5}]}
# 첫 퀘스트로 찾는 발견물이 둘째 퀘스트의 선행 — 퀘스트를 완료하면 발견물도 완료되는 연결 확인용
ITEMS["discovery"] = {1: {"name": "가상 도자기", "발견 방법 종류": "퀘스트", "발견 방법 출처": [ref("quest", 1)]}}
ITEMS["quest"][1]["발견물"] = 1
ITEMS["quest"][2]["필요 조건"] = [{"종류": "선행 발견/퀘스트", "내용": "가상 도자기", "대상": [ref("discovery", 1)]}]
# 필드 지도 확인용 — 번호는 field_maps.json에 있는 실제 필드, 그림은 field_maps/에 따로 넣어야 나온다
ITEMS["field"] = {11785: {"name": "가상 남쪽 해안"}, 1522440: {"name": "가상 광산"}}
# 생산품 상세와 레시피 목록의 생산 버튼 확인용 — 가상 소비품 1을 만드는 레시피 둘
ITEMS["recipe"] = {i: {"name": f"가상 조리법 {i}", "생산 분류": "조리",
                       "재료": [{"아이템": ref("shipMaterial", 1), "수량": i}],
                       "생산품": [{"결과": "성공", "아이템": ref("consumable", 1), "최소": 1, "최대": 1}]} for i in (1, 2)}
# 변성연금 생산 확인용 — 1은 기본소재로 재료를 만들고(실패 있음), 2는 그 재료를 다시 쓰는 분류만 적힌 강화
ITEMS["consumable"] |= {2: {"name": "가상 연금 금속"}, 3: {"name": "가상 이상한 황금"}}
ITEMS["transmutation"] = {
    1: {"name": "가상 이상한 황금 특수제련", "정책": "특수제련", "기본소재": ref("consumable", 3), "소피아": 100,
        "필요 스킬": [{"스킬": ref("skill", 1), "레벨": 5}], "재료": [{"아이템": ref("shipMaterial", 1), "수량": 10}],
        "생산품": [{"결과": "실패", "아이템": ref("consumable", 1), "최소": 0, "최대": 1},
                 {"결과": "성공", "아이템": ref("consumable", 2), "최소": 3, "최대": 3}]},
    2: {"name": "가상 장비품 강화", "정책": "공격력 강화", "기본소재 분류": "장비품",
        "재료": [{"아이템": ref("consumable", 2), "수량": 4}]}}
# 공략 동선(refined.quest_route) {quest item_id: 정류지 목록}
QUEST_ROUTES = {i: [
    {"place": ref("city", 2), "label": "가상 암스테르담", "xy": None,
     "steps": [{"no": 1, "text": f"주점주인과 대화 {i}", "notes": []}, {"no": 2, "text": f"학자와 대화 {i}", "notes": []}]},
] for i in ITEMS["quest"]}
QUEST_ROUTES[1].append({"place": ref("field", 11785), "label": "가상 남쪽 해안", "xy": None,
                        "steps": [{"no": 3, "text": "뒤집힌 바위 부근에서 탐색", "notes": []}]})

# 획득처가 레시피 생산·판매NPC·변성연금이면 일반 재료, 아니면 캐시 재료로 나뉜다 {shipMaterial item_id: 종류}
MATERIAL_ACQUISITIONS = {1: "판매NPC", 2: "메모리얼 앨범 보상", 3: "판매NPC", 4: "레시피 생산"}


def create_schema(db) -> None:
    db.execute("CREATE EXTENSION vector")
    db.execute("CREATE EXTENSION pg_trgm")
    for table, ddl in TABLE_DDL.items():
        db.execute(ddl)
        for index in INDEX_DDL.get(table, []):
            db.execute(index)
    for group_order, (title, flag, slugs) in enumerate(GROUPS):
        for order, slug in enumerate(slugs):
            db.execute("INSERT INTO category_localization VALUES (%s, %s, %s, %s, %s, %s)",
                       (slug, LABELS[slug], title, flag, group_order, order))
    # 해역조사 CSV의 해역이 하나라도 없으면 build_refined_all.py가 실패하므로 이름만 넣어 둔다
    for item_id, name in enumerate(sorted({p["region_name"] for p in load_points()}), start=1):
        db.execute("INSERT INTO items_core (category, item_id, name) VALUES ('sea', %s, %s)", (item_id, name))


def insert_items(db) -> None:
    for category, items in ITEMS.items():
        for item_id, item in items.items():
            db.execute("INSERT INTO items_core (category, item_id, name, description) VALUES (%s, %s, %s, %s)",
                       (category, item_id, item["name"], "개발용 가상 데이터"))
            row = {"item_id": item_id, **item}
            db.execute(
                sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
                    sql.Identifier("refined", category), sql.SQL(", ").join(map(param_ident, row)),
                    sql.SQL(", ").join(sql.Placeholder() * len(row))),
                [Jsonb(v) if isinstance(v, (dict, list)) else v for v in row.values()])
        db.execute("UPDATE refined.categories SET item_count = %s WHERE category = %s", (len(items), category))
    for item_id, stops in QUEST_ROUTES.items():
        db.execute("INSERT INTO refined.quest_route (item_id, stops) VALUES (%s, %s)", (item_id, Jsonb(stops)))
    for item_id, kind in MATERIAL_ACQUISITIONS.items():
        db.execute("INSERT INTO refined.item_acquisitions VALUES ('shipMaterial', %s, 0, %s, '[]', '{}', false, NULL)",
                   (item_id, kind))

    for n, item_id in enumerate(ITEMS["recipe"]):
        db.execute("INSERT INTO refined.item_acquisitions VALUES ('consumable', 1, %s, '레시피 생산', %s, %s, false, NULL)",
                   (n, Jsonb([ref("recipe", item_id)]), Jsonb({"재료": f"가상 재료 {item_id}"})))
    db.execute("INSERT INTO refined.item_acquisitions VALUES ('consumable', 2, 0, '변성연금', %s, %s, false, NULL)",
               (Jsonb([ref("transmutation", 1)]), Jsonb({"재료": "가상 재료 10"})))


if __name__ == "__main__":
    step = {"schema": create_schema, "items": insert_items}[sys.argv[1]]
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        step(conn)
