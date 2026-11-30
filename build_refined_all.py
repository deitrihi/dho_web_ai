#!/usr/bin/env python3
# 6개 그룹 정제 테이블을 전부 다시 적재하는 스크립트 — 원본이 바뀐 뒤 웹앱 파이프라인이 마지막 단계로 실행한다
"""
사용법
------
    DATABASE_URL=postgresql://... python build_refined_all.py

정제 데이터 = 크롤링 원본에서 만든 값 + 웹앱 사용자 수정(refined.overrides) 덮어쓰기(plan-refined-source.md).
그룹 간 역방향 목록(판매NPC → 도시 판매, 장비 → 스킬 보너스, 레시피 → 획득처 등)이 있어 한 그룹만 다시 만들면 어긋나므로
항상 전체를 돈다(합계 약 30초). 마지막에 검색 글자·역링크(refined_index)를 다시 만든다.
"""
import build_refined_adventure
import build_refined_item
import build_refined_npc
import build_refined_person
import build_refined_ship
import build_refined_world
import build_sea_survey
import refined_index

BUILDERS = [build_refined_world, build_refined_npc, build_refined_item, build_refined_ship, build_refined_person,
            build_refined_adventure]


def main() -> None:
    for builder in BUILDERS:
        builder.main()
    refined_index.main()  # 검색 글자·역링크도 새 정제 값으로
    build_sea_survey.main()  # 해역조사 경로(외부 CSV)를 새 refined.sea item_id에 다시 연결


if __name__ == "__main__":
    main()
