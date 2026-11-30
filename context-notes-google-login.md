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

## 2026-11-08 4단계 재설계 (저장 목록)

- 사용자가 4단계를 "한 건 동기화"에서 "여러 건 저장 + 결과까지 저장 + 재계산 시 버전"으로 넓혔다. 결정 4개는 plan 참고.
- 결과 저장은 서버가 다시 그려 뜬 HTML이다. 계산 결과를 JSON으로 저장하고 다시 그리는 방식은 뷰 함수의 계산과 그리기가 섞여 있어 큰 리팩터링이 필요하다. HTML 스냅샷은 템플릿이 나중에 바뀌어도 그때 화면 그대로 남는다.
- 브라우저가 보고 있는 화면 HTML을 받아 저장하면 계산이 한 번 줄지만, 받은 HTML을 그대로 다시 보여주게 되어 XSS 구멍이 생긴다. 저장할 때 서버가 한 번 더 계산한다.
- 결과 블록 안에 항로 체크·지도·폼 스크립트가 같이 들어 있어서, 스냅샷을 그대로 보여주면 상호작용도 살아 있다. 대신 저장 화면에서 `produce_cart.js`/`compare.js`의 페이지 동작(주소 목록으로 작업 목록 덮어쓰기, 빼기·검색)은 꺼야 한다.
- 작업 중 목록 동기화는 비동기 조회 대신 페이지에 서버 값을 심는다. 기존 스크립트의 `load()`가 동기 함수라 그대로 둘 수 있다. 저장 직후 페이지 이동이 겹치면 서버 값이 한 박자 늦을 수 있어 브라우저 시각(ts)을 같이 저장해 최신 쪽을 고른다.

## 2026-11-08 4-2·4-3 구현

- `render_snapshot`은 `app.test_request_context(path, query)` 안에서 `dispatch_request()`로 같은 뷰를 한 번 더 그린다. Flask는 이미 앱 컨텍스트가 있으면 재사용하므로 `g`(사용자, DB 연결)가 공유된다. 그래서 `g.user`를 명시하고, `g.snapshot`으로 출발/도착지 저장(`save_produce_ends`)과 저장 막대를 끈다.
- 결과 블록은 `base.html`의 `<!--snapshot-start-->`/`<!--snapshot-end-->` 표시 사이를 정규식으로 뜬다. 블록 안 스크립트(항로 체크, 지도, 폼)가 같이 들어가 저장 화면에서도 동작한다.
- 계산 시간은 생산 담기 6종 0.13초, 레시피 0.2초, 비교 0.05초라 저장 때 다시 계산해도 문제없다.
- 저장 화면 폼은 `saved_view.js`가 `action`을 원래 경로로 바꾸고 `saved=<id>`를 붙인다. 원래 페이지에서는 `_save_bar.html`이 `data-produce-form` 폼에 `saved`를 붙여 재계산해도 유지된다. 비교 페이지의 빼기·추가는 페이지 이동이라 `saved`가 빠진다(새로 저장으로 처리).
- 저장 막대는 지금 주소(마지막으로 계산한 입력)를 저장한다. 입력을 고치고 재계산 안 한 값은 저장되지 않는다고 안내 문구에 적었다.
- 정박 페널티는 저장 입력에 넣지 않았다. "같은 입력으로 다시 계산"은 그때의 계정 페널티를 쓴다.
- 시각은 UTC+9 고정 오프셋으로 표시한다. `zoneinfo`는 Windows에 tzdata가 없어 실패할 수 있다.

## 2026-11-08 5단계 chat 접근 제한

- `chat/proxy.ts`가 요청 쿠키를 붙여 webapp `/auth/check`(내부 주소 `WEBAPP_INTERNAL_URL`)를 호출한다. 로그인 안내 링크는 `.env`의 `WEBAPP_PUBLIC_URL` 기준 `/login?next=/chat-ai`다. chat은 webapp `/chat-ai`의 iframe으로 열리는데 Google 로그인은 iframe 안에 뜰 수 없어서 `target="_top"`으로 연다.
- `next start`는 `output: standalone`에서 동작하지 않는다(경고 후 basePath 루트가 404). 로컬 확인도 운영 Dockerfile처럼 `.next/standalone/server.js`에 `static`, `public`을 복사해서 돌렸다. Git Bash에서는 `NEXT_BASE_PATH=/chat`이 Windows 경로로 바뀌므로 `MSYS_NO_PATHCONV=1`이 필요하다.
- matcher `/((?!_next/static|_next/image|favicon.ico).*)` 하나로는 basePath 루트(`/chat`)가 걸리지 않았다(쿠키 없이 200). `"/"`를 따로 넣어 해결했다.
- `request.nextUrl.pathname`은 basePath를 뺀 경로다(`/api/chat`). API는 JSON으로 거절해서 모델 호출 비용이 생기지 않게 한다.
- NAS의 3000 포트를 LAN IP로 직접 열면 도메인 쿠키가 안 실려 항상 401이 된다. 의도한 동작이다.

## 2026-11-08 Wiki.js AI 다듬기 권한

- Wiki.js에 Google 자가 가입을 열면 누구나 Wiki.js 로그인 사용자가 된다. 기존 `/wiki/refine`은 로그인만 확인해서 DeepSeek 비용이 열리게 된다. Wiki.js GraphQL `users.profile.groups`(그룹 이름 목록)로 편집 그룹 소속인지 확인하도록 바꿨다. 그룹 이름은 `WIKI_EDITOR_GROUPS`(기본 `Administrators,편집자`).
- 로컬 Wiki.js 관리자 JWT로 허용/거절을 확인했다. 버튼은 그대로 보이고 누르면 거절 메시지가 나온다.
