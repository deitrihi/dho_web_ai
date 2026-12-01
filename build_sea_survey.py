#!/usr/bin/env python3
# 해역조사 데이터(sea_survey/links.csv)를 refined.sea_survey 테이블로 적재하는 스크립트
"""
사용법
------
    DATABASE_URL=postgresql://... python build_sea_survey.py           # 테이블이 없을 때만 CSV로 만든다
    DATABASE_URL=postgresql://... python build_sea_survey.py --reset   # 사이트에서 고친 내용을 버리고 CSV로 다시

지도 이미지에서 뽑은 외부 데이터라 크롤링 원본에 없다. 해역 이름(공백 무시)으로 refined.sea item_id에 연결하고,
못 찾는 이름이 있으면 아무것도 바꾸지 않고 실패한다. 처음 적재한 뒤에는 DB가 원본이다 — 사이트의 경로 편집 화면
(/sea/<id>/survey/edit)에서 고치므로, 테이블이 이미 있으면 --reset 없이는 건드리지 않는다.
build_refined_all.py가 refined.sea를 다시 적재한 뒤 마지막에 이 스크립트도 부른다(item_id는 재적재해도 그대로).
"""
import csv
import sys
from pathlib import Path

from pg_conn import connect

CSV_PATH = Path(__file__).parent / "sea_survey" / "links.csv"
KIND = {"start": "시작", "waypoint": "경유지"}  # 편집 화면에서 '예비'도 고를 수 있다(dho_webapp.SURVEY_KINDS)


def load_points(path: Path = CSV_PATH) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def to_rows(points: list[dict], sea_ids: dict[str, int]) -> list[tuple]:
    """CSV 점 → 테이블 행. sea_ids = 공백 뺀 해역 이름 → refined.sea item_id."""
    missing = sorted({p["region_name"] for p in points if p["region_name"].replace(" ", "") not in sea_ids})
    if missing:
        raise SystemExit(f"refined.sea에 없는 해역 이름: {missing}")
    return [
        (sea_ids[p["region_name"].replace(" ", "")], int(p["seq"]), KIND[p["type"]],
         int(p["parent_seq"]) if p["parent_seq"] else None,
         round(float(p["game_x"])), round(float(p["game_y"])), int(p["link_id"]))
        for p in points
    ]


def main(reset: bool = False) -> None:
    points = load_points()
    with connect() as db:
        if not reset and db.execute("SELECT to_regclass('refined.sea_survey') IS NOT NULL").fetchone()[0]:
            renamed = db.execute("UPDATE refined.sea_survey SET \"종류\" = '경유지' WHERE \"종류\" = '경유'").rowcount
            if renamed:  # 예전 종류 이름(2026-12-01 '경유' → '경유지')
                print(f"refined.sea_survey: 종류 '경유' → '경유지' {renamed}개")
            print("refined.sea_survey: 이미 있음, 사이트에서 고친 내용을 지키려고 건너뜀(CSV로 다시 만들려면 --reset)")
            return
        sea_ids = {name.replace(" ", ""): item_id for item_id, name in db.execute("SELECT item_id, name FROM refined.sea")}
        rows = to_rows(points, sea_ids)
        db.execute("DROP TABLE IF EXISTS refined.sea_survey")
        db.execute(
            'CREATE TABLE refined.sea_survey ('
            '"해역" INTEGER NOT NULL, "순서" INTEGER NOT NULL, "종류" TEXT NOT NULL, "앞 순서" INTEGER, '
            '"X" INTEGER NOT NULL, "Y" INTEGER NOT NULL, "링크 번호" INTEGER NOT NULL, PRIMARY KEY ("해역", "순서"))'
        )
        with db.cursor() as cur:
            cur.executemany("INSERT INTO refined.sea_survey VALUES (%s, %s, %s, %s, %s, %s, %s)", rows)
    print(f"refined.sea_survey: 해역 {len({r[0] for r in rows})}개, 점 {len(rows)}개")


if __name__ == "__main__":
    main(reset="--reset" in sys.argv[1:])
