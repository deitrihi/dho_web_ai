# 플랜 — Google 로그인과 사용자별 데이터

## 왜
지금 webapp은 누구나 원본 DB를 편집할 수 있고, 설정(검색 정렬·정박 페널티)은 모든 사람이 하나를 같이 쓴다. 생산 카트·비교·항로 기록은 브라우저에만 남아 기기를 바꾸면 사라진다. 로그인을 넣어 편집 권한을 제한하고 개인 데이터를 계정에 저장한다.

## 결정 (사용자 확인, 2026-11-08)
1. webapp은 공개 열람을 유지한다. 로그인하면 개인 데이터가 계정에 저장된다.
2. 로그인은 Google 계정이면 누구나 할 수 있다.
3. 항목 편집·신규 등록·링크 등록은 허용 이메일만 할 수 있다.
4. chat은 허용 이메일만 쓸 수 있다.
5. Wiki.js는 열람 공개, 편집은 허용 이메일만 할 수 있다.
6. 사용자별 저장 대상은 검색 정렬, 생산 정박 페널티, 생산 카트·비교·항로 기록, 생산 출발/도착지다.

## 무엇을

### webapp (Flask)
- `Authlib`로 Google OIDC 로그인. `/login`, `/auth/callback`, `/logout`.
- `users` 테이블(google_sub, email, name, 가입·최근 로그인 시각). 세션에는 user_id만 둔다.
- 허용 이메일은 `.env`의 `ALLOWED_EMAILS`(쉼표 구분) 하나로 관리한다. webapp 편집 권한과 chat 접근이 같은 목록을 쓴다.
- 사용자별 테이블.
  - `user_search_group_order`, `user_search_category_order` — 기존 전역 정렬 테이블과 같은 구조에 user_id 추가.
  - `user_settings(user_id, key, value)` — 정박 페널티, 생산 출발/도착지.
  - `user_client_state(user_id, key, value JSONB)` — 생산 카트·비교·항로 기록(지금 localStorage 값 그대로).
- 비로그인 사용자는 지금처럼 동작한다(전역 정렬은 기본값으로 읽기만, 쿠키·localStorage 사용). `/settings` 저장은 로그인이 필요하다.
- 로그인 사용자의 localStorage 목록은 서버와 동기화한다. 첫 로그인 때 서버가 비어 있으면 브라우저 값을 올린다.
- 편집 경로(`/<category>/new`, `/<category>/<id>/edit`, `/import`)는 허용 이메일만. sync 서비스의 `/import` 호출은 `Authorization: Bearer <ADMIN_TOKEN>`이면 통과시킨다.
- 리버스 프록시 대응으로 `ProxyFix`, `SECRET_KEY`, 세션 쿠키 `Secure`·`HttpOnly`·`SameSite=Lax`를 설정한다.
- 상단 메뉴에 로그인/로그아웃과 사용자 이름을 표시한다.

### chat (Next.js 16)
- `proxy.ts`(Next 16의 미들웨어)에서 요청 쿠키를 붙여 webapp 내부 주소 `GET /auth/check`를 호출한다. 허용 이메일이 아니면 로그인 안내로 보낸다.
- chat과 webapp은 nginx 뒤 같은 도메인(`dho.deitrihi.dev`, `/chat`)이라 세션 쿠키가 그대로 전달된다.

### Wiki.js
- 코드 변경 없이 관리자 화면에서 설정한다. Google 인증 전략을 켜고 자가 가입을 허용하되 기본 그룹은 읽기 전용으로 둔다. 허용 이메일 계정은 관리자가 편집 그룹으로 옮긴다.
- 기존 `/wiki/refine`은 Wiki.js 로그인 JWT로 인증하므로 바꾸지 않는다.

### 4단계 변경 — 저장 목록 (사용자 요청, 2026-11-08)
처음 계획(브라우저 목록을 계정에 한 건만 동기화)에 더해, 계산 결과를 여러 건 저장해 두고 나중에 다시 보는 "저장 목록"을 만든다.

결정 (사용자 확인)
1. 저장 대상은 생산 담기(`/produce`), 레시피 단일 생산(`/recipe/<id>/produce`), 비교(`/compare`).
2. 다시 계산하면 버전으로 쌓는다. 항목 안에서 이전 계산 결과도 볼 수 있다.
3. 작업 중 목록(생산 담기·비교 배지)도 계정에 동기화한다.
4. 생산 동선 정류지 체크는 저장 항목마다 계정에 저장한다.

설계
- `saved_results(id, user_id, kind, title, route_done, 생성·수정 시각)`, `saved_versions(id, saved_id, query, page_title, snapshot_html, computed_at)`.
- 저장할 때 서버가 그 입력(query)으로 페이지를 한 번 그려 결과 블록(`{% block content %}`) HTML을 떠서 저장한다. 목록에서 열면 이 HTML을 그대로 보여주므로 계산하지 않는다. 브라우저가 보낸 HTML은 저장하지 않는다(XSS 방지).
- 저장 입력에는 출발/도착지를 항상 명시해서, 나중에 계정 설정이 바뀌어도 같은 입력으로 다시 계산된다.
- `/saved` 목록, `/saved/<id>` 보기(버전 선택, 이름 변경, 삭제, "같은 입력으로 다시 계산", "입력 바꿔서 계산"), 저장 화면의 계산 폼은 원래 페이지로 `saved=<id>`를 달고 넘어간다.
- 세 페이지 위쪽에 저장 막대(로그인 사용자만): "새로 저장", `saved=<id>`로 들어왔으면 "이 항목에 새 버전으로 저장".
- 작업 중 목록: `user_client_state(user_id, key, value, client_ts)`. 페이지에 서버 값을 심어 두고, 브라우저 값과 시각을 비교해 최신 쪽을 쓴다. 로그아웃하면 브라우저 목록을 비운다.

## 사용자가 먼저 해야 할 일
- Google Cloud Console에서 OAuth 동의 화면(외부, `openid email profile`)을 설정하고 웹 클라이언트를 발급한다.
- 리디렉션 URI를 등록한다.
  - `https://dho.deitrihi.dev/auth/callback`
  - `http://localhost:5050/auth/callback`
  - Wiki.js용 콜백 URI(Wiki.js 관리 화면에서 전략을 만들면 표시됨)
- NAS `.env`에 `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `SECRET_KEY`, `ALLOWED_EMAILS`를 넣는다.

## 범위 밖
- 이메일/비밀번호 로그인, 다른 소셜 로그인
- 사용자별 편집 이력 화면(편집자 기록은 로그로만 남김)
- Wiki.js 그룹 자동 동기화 스크립트(필요해지면 추가)

## 성공 기준
1. 비로그인 상태에서 기존 열람·생산 계산이 전과 똑같이 동작한다.
2. 로그인한 두 계정이 서로 다른 정렬·페널티·카트를 가지고, 다른 브라우저에서 로그인해도 유지된다.
3. 허용 이메일이 아닌 계정은 편집 경로와 chat에서 막힌다. sync의 `/import` 호출은 계속 성공한다.
4. 운영 도메인에서 Google 로그인 왕복이 성공한다(콜백 URL이 https로 만들어짐).
5. 기존 단위 테스트와 새 인증 테스트가 통과한다.
