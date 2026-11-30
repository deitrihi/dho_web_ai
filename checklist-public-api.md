# 체크리스트 — 외부 개발자용 JSON API

- [x] `api_keys` 테이블 생성(기동 DDL)
- [x] API 키 발급·폐기 화면(설정 > 사이트 관리 > API 키)
- [x] `api` Blueprint + 키 인증(401 JSON) + 게이트 예외 + last_used_at 갱신
- [x] JSON 직렬화 헬퍼(set·Markup·datetime·Decimal)
- [x] 조회 API — categories / items 목록 / item 상세 / search
- [x] 비교 계산 분리(`compare_data`) + `/api/v1/compare`
- [x] 레시피 생산 계산 분리 + `/api/v1/recipes/<id>/produce`
- [x] 생산 담기 계산 분리 + `/api/v1/produce`
- [x] 퀘스트 동선·통합 공략 계산 분리 + `/api/v1/quests/...`
- [x] `/api/docs` 문서 페이지
- [x] 테스트(`test_api.py`) + 기존 테스트 회귀 확인
- [x] CHANGELOG·세션 로그·옵시디언 로그
