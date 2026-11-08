# 계획 — webapp 항목 페이지 ↔ Wiki.js 연동 (위키 링크·댓글 표시·댓글 작성)

## 목표
webapp 항목 페이지(`/<category>/<item_id>`)와 같은 항목의 Wiki.js 문서(`/ko/dho/<category>/<item_id>`)를 잇는다.
1. webapp 항목 페이지에서 위키 문서로 가는 링크.
2. 위키 문서의 댓글을 webapp 항목 페이지 하단에 표시.
3. webapp 항목 페이지에서 그 위키 문서에 댓글 작성.

## 결정 (사용자 확인, 2026-11-08)
- 작성자 표시: Wiki.js 전용 봇 계정으로 댓글을 올린 뒤, wikidb `comments` 행의 `name`/`email`을 webapp 사용자 값으로 덮어쓴다.
- 작성 권한: webapp에 Google 로그인한 사용자 누구나. 비로그인은 읽기만.

## 구조
- `wiki_comments.py` (신규, DB 비의존 순수 로직 + Wiki.js GraphQL 호출) — 댓글 목록 조회, 페이지 id 조회, 봇 로그인(JWT 캐시), 댓글 생성.
- `dho_webapp.py`
  - `item_detail`: `wiki_url`과 댓글 목록을 템플릿에 넘긴다. 조회 실패 시 섹션에 "불러오지 못함"만 표시(페이지는 정상).
  - `POST /<category>/<int:item_id>/comments`: 로그인 확인 → 봇으로 생성 → wikidb에서 작성자 이름/이메일 덮어쓰기 → 항목 페이지 `#wiki-comments`로 리다이렉트.
- `templates/item.html`: 헤더에 "위키" 버튼, 하단에 댓글 카드(목록 + 작성 폼 / 로그인 안내).
- `setup_wiki_comment_bot.py` (신규): 관리자 계정으로 봇 그룹(댓글 쓰기 권한)·봇 사용자를 멱등 생성. 로컬·NAS 각 1회 실행.
- `.env(.example)`: `WIKI_COMMENT_BOT_EMAIL`, `WIKI_COMMENT_BOT_PASS`.

## 범위 밖
- 댓글 수정/삭제, 답글(Wiki.js 2 UI도 평면 목록), 알림.
