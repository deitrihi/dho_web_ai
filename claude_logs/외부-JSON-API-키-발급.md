# 외부 JSON API·키 발급 (2026-11-18)

## 요청
- webapp 정보를 API로 제공, 비교·생산·퀘스트 동선 데이터도 전송

## 결정 (사용자 답변)
- 외부 개발자에게 API 키 발급(ADMIN_TOKEN 공유 아님), 정제 데이터 우선, 조회+계산+문서 페이지(저장 목록 제외)

## 행동
- `dho_webapp.py` — `/api/v1` Blueprint(카테고리·목록·상세·검색·비교·레시피 생산·생산 담기·퀘스트 동선·통합 공략), Bearer 키 인증(401 JSON), `api_keys` 테이블, `/settings/api-keys` 발급·폐기
- 비교·생산·퀘스트 라우트 계산을 `*_data()`로 분리 → 화면·API 공용
- `templates/api_docs.html`(`/api/docs`), `templates/settings.html` API 키 메뉴
- `test_api.py` 11개 추가, 전체 207개 통과(로컬 Docker Postgres 5434 기동 후)
- plan/checklist/context-notes-public-api.md

## 미해결
- NAS 배포 안 함(사용자 확인 후 `./deploy.sh webapp`)
- rate limit·CORS·저장 목록 API는 범위 밖
