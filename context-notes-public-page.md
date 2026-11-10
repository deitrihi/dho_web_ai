# 컨텍스트 노트 — 외부 공개 페이지(/public)

## 2026-11-10 설계
- 첫 시도(plan-public-gate.md, 커밋 169cc86)는 같은 화면을 게이트로 막았다. 사용자가 되돌리고 공개 페이지를 따로 만들기로 했다.
- 계산 뷰(비교·생산·레시피)는 화면 그리기와 계산이 섞여 있어 복제하면 두 벌을 유지해야 한다. 같은 뷰 함수를 Blueprint에 다시 등록하고, 공개 여부(`request.blueprint == "public"`)로 레이아웃과 링크만 바꾼다.
- 링크 주소는 `Flask.url_for`를 재정의해 공개 화면이면 대응하는 `public.*` 엔드포인트로 바꾼다. Jinja의 `url_for`와 파이썬 `flask.url_for` 모두 `app.url_for`를 거치므로 한 곳에서 처리된다.
- 공개 레시피 상세는 `item_detail`을 `category="recipe"` 기본값으로 등록한다. 다른 카테고리 상세는 공개하지 않는다.
- 비로그인으로 `/public` 밖을 열면 `/public`으로 보낸다. 외부 방문자가 도메인 루트로 들어와도 Google 로그인 화면 대신 공개 홈이 보이게 하려는 것. 허용 계정은 공개 화면의 로그인 버튼으로 로그인한 뒤 "전체 기능"으로 넘어간다.

## 2026-11-10 구현
- `_produce_macros.html`에 이미 `item_link(name, link)` 매크로가 있어서, 새 Jinja 전역은 `item_anchor(category, item_id, label)`로 이름 붙였다(파이썬 함수 이름은 `item_link`).
- `_produce_macros.html`은 컨텍스트 없이 import되어 `public` 변수를 못 본다. `public_mode()`를 Jinja 전역으로도 등록해 매크로에서 쓴다.
- Blueprint `add_url_rule`은 `defaults=None`을 받지 못한다(`dict(defaults, **None)` 오류). 기본값이 있을 때만 넘긴다.
- 공개 레시피 상세는 `item_detail`을 그대로 써서 위키 댓글 조회도 일어난다. 화면에서는 댓글 영역을 숨긴다. 필요하면 공개일 때 조회를 건너뛰게 바꿀 수 있다.
- 기존 webapp 기능 테스트(저장 목록·설정·댓글·작업 목록 동기화)는 테스트 사용자 이메일을 `ALLOWED_EMAILS`에 넣어 돌린다. 비허용 계정의 공개 페이지 사용은 `test_public.py`가 맡는다.
- 저장 항목은 `kind`를 `public.` 없이 저장하고 `path`는 실제 주소(`/public/...`)를 저장한다. 공개 페이지에서 저장한 항목의 "입력 바꿔서 계산"은 공개 페이지로 돌아간다.
- Wiki.js 문서 등에서 webapp 항목 주소(`/ship/123` 등)로 연결한 링크는 비로그인 방문자에게 `/public`으로 간다.
