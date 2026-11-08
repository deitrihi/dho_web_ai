# 컨텍스트 노트 — Google 로그인과 사용자별 데이터

## 2026-11-08 설계

- 배포 구조 확인. 외부 접속은 nginx 443 하나로 들어와 `/` → webapp(5050), `/chat` → chat(3000)으로 나뉜다(`claude_logs/챗봇-메뉴-임베드-및-404-원인확인.md` 후속 수정 3). Wiki.js는 별도 서브도메인 `wiki.deitrihi.dev`.
- chat은 webapp과 같은 origin이라 webapp 세션 쿠키로 확인할 수 있다. 허용 목록을 webapp 한 곳(`ALLOWED_EMAILS`)에 두는 이유.
- Wiki.js는 다른 서브도메인이고 자체 Google 인증·그룹 권한이 있어서 webapp 세션과 엮지 않는다. Wiki.js 2의 Google 전략은 도메인 단위 허용만 지원하고 개별 이메일 허용은 없어서, 기본 그룹을 읽기 전용으로 두고 관리자가 편집 그룹으로 옮기는 방식으로 한다.
- Google 리디렉션 URI는 HTTPS 도메인이나 localhost만 된다. LAN IP(`192.168.0.200:5050`) 직접 접속에서는 로그인할 수 없다. 열람은 계속 된다.
- 기존 전역 정렬 테이블(`search_group_order`, `search_category_order`)과 `app_settings`는 지우지 않고 비로그인·설정 안 한 사용자의 기본값으로 쓴다. 지금까지 사용자가 맞춰둔 순서가 그대로 기본값이 된다.
- sync 서비스는 이미 `/import`를 `Authorization: Bearer <ADMIN_TOKEN>`으로 호출한다(`sync_apply.py`). 편집 권한 검사에 이 토큰 예외를 넣으면 sync는 바꿀 필요가 없다.
- `/wiki/refine`은 Wiki.js JWT로 인증하므로 이번 작업과 무관하다.
- chat은 Next.js 16.2.12라 미들웨어 파일 이름이 `proxy.ts`다(`node_modules/next/dist/docs/.../proxy.md`). 구현 전에 이 문서를 읽고 API를 확인한다.

## 2026-11-08 1·2단계 구현

- `.env`에 `SECRET_KEY`가 없어서 `secrets.token_urlsafe(48)`로 만들어 추가했다. NAS `.env`에도 따로 넣어야 한다(값은 달라도 됨, 바뀌면 전원 로그아웃).
- Authlib 최신이 1.9.5(학습 시점 이후 버전)라 `authlib.integrations.flask_client`의 `authorize_redirect`/`authorize_access_token` API를 설치본에서 직접 확인했다.
- 콜백 주소는 nginx가 보내는 `X-Forwarded-Proto`/`Host`를 `ProxyFix`로 반영해 만든다. 테스트로 헤더 반영은 확인했지만, 실제 nginx가 이 헤더를 보내는지는 운영 배포 때 확인해야 한다. 안 보내면 nginx conf에 `proxy_set_header X-Forwarded-Proto $scheme;`을 넣어야 한다.
- 세션 쿠키는 `Secure`, `HttpOnly`, `SameSite=Lax`이고 30일 유지한다. Lax라 다른 사이트에서 보낸 POST에는 쿠키가 안 붙어서, 편집 POST에 별도 CSRF 토큰 없이도 사이트 간 위조 요청이 막힌다.
- Google 응답의 `email_verified`가 참일 때만 로그인을 받는다. 허용 이메일 비교는 대소문자를 무시한다.
- 비로그인 GET 편집 요청은 로그인으로 보내고, POST나 허용 목록에 없는 계정은 403을 준다.
- `GOOGLE_CLIENT_ID`나 `SECRET_KEY`가 없으면 로그인 버튼이 사라지고 편집도 막힌다(토큰을 쓰는 sync 호출만 통과). NAS는 `.env`를 갱신한 뒤 배포해야 편집이 끊기지 않는다.
- 로컬 `.env` 첫 줄에 BOM이 있어 bash `source`가 실패한다. 로컬 실행은 `.env`를 `utf-8-sig`로 읽는 실행기 스크립트로 했다.

## 2026-11-08 3단계 사용자별 설정

- 플랜의 정렬 테이블 2개(`user_search_group_order`, `user_search_category_order`) 대신 `user_settings(user_id, key, value)` 하나에 키별로 저장했다. 대분류 순서는 `search_group_order`에 JSON 목록, 소분류 순서는 `search_category_order:<대분류>`에 JSON 목록이다. 설정 저장이 항상 목록 전체를 다시 쓰는 방식이라 행 단위 테이블이 이득이 없다.
- 조회 순서는 내 설정 → 전역 설정 → 기본 순서다. "소분류 순서 지정됨" 대분류는 내 설정과 전역 설정의 합집합이다.
- 전역 설정(`search_*_order`, `app_settings`)은 이제 화면에서 바꿀 수 없다. 기존 값이 기본값으로 고정된다. 필요해지면 허용 이메일 사용자에게 "기본값으로 저장" 기능을 따로 넣는다.
- 생산 출발/도착지는 주소 값 → 내 계정 → 쿠키 순으로 찾는다. 로그인 사용자가 "자동"(빈 값)을 고르면 삭제하지 않고 `""`로 저장한다. 지우면 다음 요청에서 예전 쿠키 값이 되살아나기 때문이다.
