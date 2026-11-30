# 체크리스트 — 챗봇 답변 품질 개선

- [x] sellerNpc 장소 ↔ city 매칭 데이터 확인
- [x] `chat/lib/dho-db.ts` — `findSellersByArea` 함수 추가
- [x] `chat/app/api/chat/route.ts` — `find_sellers_by_area` 도구 등록 + 1단계 프롬프트에 사용 규칙
- [x] `chat/app/api/chat/route.ts` — 1단계 text 청크 숨김 + 되묻지 말 것 규칙
- [x] 로컬 재현: 브리튼섬 기호품 질문 → 4종 포함, 1단계 글 미노출
- [x] 로컬 재현: 3턴 연속 대화 회귀 확인
- [x] `tsc --noEmit`, eslint
- [x] CHANGELOG, 커밋
- [x] 배포 (`./deploy.sh chat`, 2026-11-14)
