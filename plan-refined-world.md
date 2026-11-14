# 세계 그룹 정제 테이블 생성 + 웹앱 확인 화면

## 배경
세계 그룹 정제 규칙이 확정됐다(`정제-스키마-초안-세계.md`, 2026-11-14). 사용자는 그룹 하나씩 실제 데이터를
바꾸면서 순차적으로 진행하고, 바뀐 결과를 로컬 웹앱에서 확인하길 원한다(2026-11-14 요청).

## 접근 방식
- **로컬 DB에만** 적용한다(NAS 배포·NAS DB 반영 없음). 원본 계층(`items_core`/`raw_attrs`/`raw_tables`)은
  건드리지 않고 별도 스키마 `refined`에 파생 테이블을 만든다(재실행하면 그룹 테이블을 지우고 다시 만듦).
- `refined_db.py` — 그룹 공용 적재 엔진. `schema_draft`의 Field/Relation 정의를 그대로 써서
  - `refined."<slug>"`: 카테고리별 테이블(item_id, name + 기본 속성 컬럼). 타입 매핑은 int/두캇→integer,
    bool→boolean, enum/text→text, text[]→text[], 단일 대상 참조(→region 등)→integer(item_id), 그 외(좌표·
    참조 목록·시대·경계 등)→jsonb.
  - `refined.fields`: 카테고리별 속성 정의(이름·타입·원본 라벨·규칙·비고) — 웹앱이 이걸 읽어 화면을 그린다.
  - `refined.relations`: 표에서 뽑은 관계 링크(카테고리, 항목, 관계 이름, 대상).
- `build_refined_world.py` — 세계 그룹 적재 + 도시 교역품 판매 합집합 `refined.city_trade_sales`.
  합집합 계산은 `draft_world_schema.py`에서 함수로 분리해 보고서와 같은 코드를 쓴다.
- 웹앱(`dho_webapp.py`)
  - 항목 상세: 정제 테이블이 있는 카테고리면 상단에 "정제 데이터" 패널(속성 | 정제 값 | 원본 값), 도시는 교역품 판매 표 추가.
  - `/refined/<category>`: 카테고리 전체 항목을 정제 속성 컬럼으로 한 표에 보여주는 확인용 페이지.
  - `refined` 스키마가 없으면(NAS 등) 아무것도 안 보인다.

## 범위 밖
- 다른 그룹(NPC 등) 적재, 챗봇 전환, NAS 반영.

## 2단계 — NPC 그룹 적재 + 도시 상인 판매 (2026-11-14 추가)
- 사용자 지적: 도시 정제 데이터에 교역품만 있다 → 다른 상인(도구점 주인·대장장이·조선소주인 등) 판매도 보이게.
- `build_refined_npc.py` — NPC 그룹 5개 카테고리 + 판매NPC 판매 전체 `refined.npc_sales`(거래 수단별 가격/교환 대가,
  구매 조건, 소속 도시). 판매 행 계산은 `draft_npc_schema.sale_items()`로 분리해 보고서와 같은 코드를 쓴다.
- 웹앱: 도시 패널에 "상인 판매"(교역품 외, 판매NPC별·역할별), 판매NPC 패널에 자기 판매 품목 표.
