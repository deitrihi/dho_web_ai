# 컨텍스트 노트 — 외부 공개 범위 제한

## 2026-11-10 설계
- 로그인·허용 목록(`ALLOWED_EMAILS`, `is_allowed`)은 Google 로그인 작업(plan-google-login.md)에서 이미 있다. 새 계정 체계 없이 그 위에 게이트만 얹는다.
- 데코레이터를 라우트마다 붙이는 대신 화이트리스트 `before_request`로 했다. 앞으로 추가하는 라우트가 실수로 공개되지 않는다.
- 항목 상세 링크가 비교·생산 화면 곳곳에 있어서, 목록·상세 열람은 공개로 두었다(사용자 결정 4).
- `wiki_refine_route`는 Wiki.js 도메인에서 Wiki.js JWT로 호출하므로 webapp 세션이 없다. 게이트에서 빼고 자체 인증을 그대로 쓴다. `link_resolver`는 Wiki.js 문서 안 링크용 리다이렉트라 공개로 둔다.
- admin 라우트(`/admin/*`)는 게이트에서 ADMIN_TOKEN이 통과시키고 라우트 안 검사도 그대로다.

## 2026-11-10 구현
- 게이트가 라우트 데코레이터보다 먼저 돌아서, 비로그인 POST(설정 저장·댓글 작성)는 이제 로그인 리다이렉트 대신 403이다. `test_user_settings.py`, `test_webapp_comments.py`의 기대값을 이에 맞췄고, 두 테스트의 사용자 이메일은 `ALLOWED_EMAILS`에 넣어 돌린다.
- 비허용 계정의 기존 댓글은 그대로 보이지만 수정·삭제 버튼은 숨긴다(라우트도 게이트에서 막힘).
- 저장 스냅샷(`render_snapshot`)은 `dispatch_request()`로 그려서 `before_request`를 타지 않는다. 공개 엔드포인트만 저장 대상이라 문제없다.
- 허용 계정 추가는 `.env`의 `ALLOWED_EMAILS`에 쉼표로 넣고 배포한다(deploy.sh가 로컬 .env를 NAS로 동기화).

## 2026-11-10 되돌림
- 배포 후 사용자 요청으로 코드(`dho_webapp.py`, 템플릿 3개, 테스트 3개)를 게이트 이전(`d2b9a25`)으로 되돌리고 NAS에 재배포했다. 다시 설계할 예정이라 이 문서들은 남긴다. 게이트 구현은 커밋 `169cc86`에서 다시 꺼내 볼 수 있다.
