# 체크리스트 — 세계 그룹 정제 테이블 + 웹앱 확인

- [x] 공용 로더 분리: `schema_draft.load_items()` (보고서 결과 동일 확인)
- [x] 교역품 판매 합집합을 함수로 분리: `draft_world_schema.merge_trade_sales()` (보고서 결과 동일 확인)
- [x] `refined_db.py` 적재 엔진 (카테고리 테이블, fields, relations)
- [x] `build_refined_world.py` 실행 → 로컬 DB `refined` 스키마 생성, 건수·실패 확인
- [x] 웹앱 항목 상세 "정제 데이터" 패널 + 도시 교역품 판매 표
- [x] 웹앱 `/refined/<category>` 전체 표 페이지
- [x] 로컬 웹앱 실행(localhost:5050), 기존 테스트 132개 통과
- [ ] 사용자 화면 확인
- [x] 문서·로그·CHANGELOG 정리, 커밋

## 2단계 — NPC 그룹 + 도시 상인 판매
- [x] `draft_npc_schema.sale_items()` 분리 (보고서 결과 동일 확인)
- [x] `build_refined_npc.py` 실행 → NPC 5개 카테고리 + `npc_sales` 13,852행, 파싱 실패 0
- [x] 웹앱: 도시 "상인 판매", 판매NPC 판매 품목 표, 중복 '판매 품목' 관계 숨김, 선행 조건·준비 아이템 표기
- [x] 테스트 132개 통과
- [ ] 사용자 화면 확인
