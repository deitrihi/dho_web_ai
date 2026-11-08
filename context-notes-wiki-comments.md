# 결정 기록 — webapp ↔ Wiki.js 댓글 연동

## 2026-11-08
- webapp과 Wiki.js는 같은 Google 계정을 쓰지만 세션이 분리(서브도메인 다름, `context-notes-google-login.md`)라서 webapp이 사용자 본인 위키 계정으로 댓글을 쓸 수 없다. 사용자 선택: 봇 계정으로 쓰고 wikidb `comments.name/email`을 덮어쓴다. Wiki.js 2.5.314 `comments.list`는 `authorName`을 `comments.name` 컬럼에서 그대로 읽으므로 위키 화면에도 webapp 사용자 이름이 보인다(`server/graph/resolvers/comment.js`). `authorId`는 봇이라 위키에서 본인이 수정/삭제는 못 한다.
- 댓글 읽기는 인증 없이 한다. Guests 그룹에 `read:comments`, `read:pages`가 이미 있다(로컬 wikidb `groups` 확인).
- 봇 계정 공유 제약: Wiki.js default 댓글 provider의 `minDelay`(30초, 같은 authorId의 마지막 댓글 기준)와 GraphQL `comments.create`의 `@rateLimit(limit: 1, duration: 15)` 때문에, 서로 다른 webapp 사용자라도 짧은 간격으로 연달아 쓰면 뒤 요청이 거절된다. 사용자 수가 적어 "잠시 후 다시 시도" 안내로 처리한다. 문제가 되면 위키 관리 화면에서 minDelay를 낮추는 방법이 있다.
- 봇 권한은 관리자 대신 전용 그룹(읽기 + `write:comments`)으로 최소화한다 — webapp 컨테이너에 관리자 비밀번호를 쓰게 하지 않으려고.
- 실검증 중 발견: GraphQL `pages.singleByPath`는 `manage:pages`/`delete:pages` 권한을 요구해서(`server/graph/resolvers/page.js`) 댓글봇·손님으로는 페이지 id를 못 얻는다. 봇에게 페이지 관리 권한을 주는 대신, webapp이 이미 접속하는 wikidb `pages`(path, "localeCode")에서 id를 찾는다. 그래서 댓글 작성은 `WIKI_DATABASE_URL`도 필요하다(없으면 폼 대신 안내 문구).
- 댓글 본문은 손님 권한으로 `content` 필드를 못 읽는다(`write:comments` 필요). Wiki.js가 DOMPurify로 정리한 `render` HTML을 그대로 출력한다 — 위키 화면이 쓰는 값과 같다.
- 댓글 조회는 항목 페이지 렌더링을 막으므로 제한 시간 3초. 실패하면 카드에 "불러오지 못했습니다"만 표시한다.
- 비로그인 POST는 기존 `login_required`(POST면 저장 목록으로 보냄)를 쓰지 않고 항목 페이지로 돌아오게 직접 처리했다.
- 로컬 검증(Flask 테스트 클라이언트 + 실제 로컬 Postgres/Wiki.js): 비로그인 폼 숨김·로그인 안내, 빈 댓글 거절, 작성 성공 후 wikidb `name`이 webapp 사용자 이름으로 바뀜(authorId=봇), 30초 내 연속 작성은 `rate` 안내, 없는 항목 404, 위키 다운 시 200 + 안내. 테스트 댓글은 삭제함.
- 테스트 항목은 로컬에 `ship/4086537`이 없어 `ship/14167`로 했다(4086537은 NAS에서 추가된 항목으로 보임).
