# 체크리스트 — 외부 공개 페이지(/public)

- [x] `DhoFlask.url_for` 공개 화면 주소 매핑, `public_mode()`, `item_link()`
- [x] Blueprint `public` 라우트 등록, 공개 홈 템플릿
- [x] 템플릿 항목 링크를 `item_link`로(compare, produce, produce_cart, _produce_macros, item, render_text_with_links)
- [x] `base.html` 공개 메뉴, item/category/_produce_macros에서 공개 화면 숨김 처리
- [x] 저장 목록 kind 정규화
- [x] 게이트(`before_request`)
- [x] 테스트 추가·조정, 전체 실행
- [x] 로컬 화면 확인

검증: 단위 테스트 113개 통과(기존 105 + `test_public.py` 8). 로컬 Playwright로 공개 홈·레시피 생산·비교를 데스크톱/모바일 캡처, JS 오류 없음.
- [ ] NAS 배포 후 운영 확인 (사용자 확인 후)
