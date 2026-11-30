# 플랜 — 외부 공개 범위 제한 (허용 계정 외 공개 기능만)

## 왜
Google 로그인을 넣어 webapp 전체를 외부에 공개하려 했지만 범위가 너무 넓다. 외부에는 비교·생산·레시피 기능만 공개하고, 전체 기능은 허용 계정만 쓰게 한다.

## 결정 (사용자 확인, 2026-11-10)
1. 같은 사이트(dho.deitrihi.dev)를 쓰고 게이트로 막는다. 별도 경로·레이아웃은 만들지 않는다.
2. 허용 계정은 기존 `ALLOWED_EMAILS`(deitrihi@gmail.com 포함)다. 이 계정은 전체 기능을 쓴다.
3. 레시피는 목록·상세·생산 계획까지 공개한다.
4. 공개 화면 안의 항목 링크가 깨지지 않게 모든 카테고리의 목록·상세 열람은 공개한다.
5. 허용 목록에 없는 Google 계정도 로그인은 되며, 공개 기능과 저장 목록만 쓴다.

## 무엇을
- `before_request` 게이트. 공개 엔드포인트 화이트리스트 외에는 허용 계정 또는 ADMIN_TOKEN만 통과한다. 새 라우트는 기본적으로 닫힌다.
  - 공개: static, index, category_list, item_detail, compare_page, compare_search, recipe_produce, produce_cart, login, auth_callback, auth_check, logout, me_state, saved_*, wiki_refine_route(자체 Wiki.js JWT 인증), link_resolver(Wiki.js 문서 링크용 리다이렉트).
  - 차단: search, settings(+저장), chat_ai, import, item_new/edit, 댓글 작성·수정·삭제·이미지.
- 차단 응답은 기존 `allowed_required`와 같다. 비로그인 GET은 로그인으로, 그 외는 403.
- 화면에서 비허용 사용자에게 검색창·설정·chat.ai·댓글 폼·"설정에서 변경" 링크를 숨긴다.

## 범위 밖
- 별도 공개 전용 레이아웃, 계정 관리 화면(허용 목록은 `.env`로 관리)

## 성공 기준
1. 비로그인·비허용 계정은 비교·생산·레시피·목록/상세를 열 수 있고, 검색·설정·chat·편집·댓글 작성은 막힌다.
2. 허용 계정은 전과 똑같이 전체 기능을 쓴다. sync의 ADMIN_TOKEN 호출은 계속 통과한다.
3. 기존 테스트와 새 게이트 테스트가 통과한다.
