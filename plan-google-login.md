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
