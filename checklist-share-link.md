# 체크리스트 — 결과 공유 링크

- [x] `shared_results` 테이블
- [x] `POST /public/share`, `GET /public/s/<token>` (중복 재사용, 시간당 한도, 크기 상한)
- [x] `templates/share_view.html`, `static/share_view.js`(읽기 전용)
- [x] `compare.js`/`produce_cart.js`/`route_check.js` 공유 스냅샷 예외
- [x] `_save_bar.html` 공유하기 버튼·주소 복사 (`static/share.js`)
- [x] 테스트 추가, 전체 실행
- [x] 로컬 브라우저 확인

검증: 단위 테스트 119개 통과(공유 6개 추가). 로컬 Playwright로 비교·레시피 생산에서 공유하기 → 주소 표시·복사 → 공유 페이지에서 활성 입력 0개, 재계산 버튼 숨김, 동선 지도 열림, JS 오류 없음. 모바일 화면 확인.
- [x] NAS 배포 후 운영 확인

## 추가 — 저장 결과 화면 공유 (2026-11-10)
- [x] `/saved/<id>`(공개·기존) 화면에 공유하기 — 보고 있는 버전을 공유
- [x] 테스트(본인만, 비로그인 401, 저장 결과 그대로·계산 시각 유지, 기존 화면 저장분은 공개 기준 재계산), 121개 통과, 브라우저 확인
- [x] NAS 배포 후 운영 확인
