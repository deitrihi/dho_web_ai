# 계획 — webapp 댓글을 webapp 계정 소유로 전환 (위키에는 봇 사본)

## 목표
지금은 webapp에서 쓴 댓글이 위키 댓글 그 자체다(봇이 올리고 이름만 바꿈) → 쓴 사람이 고치거나 지울 수 없다.
webapp 댓글의 원본을 webapp DB에 두고(작성자 = webapp 계정), 위키에는 봇 계정이 사본을 올린다.

## 결정 (사용자 확인, 2026-11-09)
- 위키 화면의 작성자: `이름 (webapp)` — 봇으로 올린 뒤 wikidb `comments.name`을 바꾼다.
- webapp 목록: webapp 댓글(본인 것은 수정/삭제) + 위키에서 직접 쓴 댓글을 시간순으로 합친다. 봇 사본은 중복이라 숨긴다.
- 위키 반영 실패(위키 다운, 봇 30초 제한 등): webapp에는 저장하고 "위키 미반영"으로 표시, 나중에 다시 시도한다.
- 어제부터 봇으로 올라간 댓글: webapp 댓글로 이전한다(wikidb 이메일 → webapp 사용자).

## 구조
- DB `item_comments` (webapp DB, `dho_webapp.py` 기동 DDL):
  `id, category, item_id, user_id → users, content, render_html, wiki_comment_id UNIQUE, wiki_synced, deleted_at, sync_attempted_at, created_at, updated_at`
  - `wiki_synced=false` → 위키 사본이 지금 내용과 다름(미작성/수정 미반영).
  - `deleted_at` 있음 → 사용자는 지웠고 위키 사본 삭제 대기. 위키에서 지워지면 행도 지운다.
  - `render_html`은 Wiki.js가 DOMPurify로 정리한 값(위키 사본의 `render`) — webapp에 마크다운 라이브러리를 새로 넣지 않으려고. 미반영 상태면 원문을 이스케이프해서 줄바꿈 유지로 보여준다.
- `wiki_comments.py`
  - `BotClient.update_comment(id, content) -> render`, `BotClient.delete_comment(id)` 추가.
  - `wiki_author_name(name)` → `"이름 (webapp)"`.
  - `merge_comments(webapp_rows, wiki_list)` — 봇 사본 제외 후 시간순 병합(순수 함수, 테스트 대상).
  - `sync_comment(bot, app_conn, wiki_conn, comment_id)` — 행을 `FOR UPDATE SKIP LOCKED`로 잡고 위키 생성/수정/삭제를 한 뒤 행을 갱신.
- `dho_webapp.py`
  - `POST /<cat>/<id>/comments` — webapp에 저장 → 바로 위키 반영 시도 → 실패해도 성공으로 돌아온다(미반영 표시).
  - `POST /<cat>/<id>/comments/<cid>/edit`, `/delete` — 본인만. 저장 후 위키 반영 시도.
  - `item_detail` — webapp 댓글 + 위키 댓글 병합. 이 항목에 미반영 댓글이 있고 마지막 시도가 30초 전이면 백그라운드 스레드로 재시도(페이지는 기다리지 않음).
- `templates/item.html` — 본인 댓글에 수정(`<details>` 인라인 폼)/삭제(확인창) 버튼, 미반영 배지.
- `setup_wiki_comment_bot.py` — 봇 권한에 `manage:comments` 추가(Wiki.js `comments.update/delete`가 요구).
- `migrate_wiki_bot_comments.py` (신규, 1회성·멱등) — wikidb에서 봇이 쓴 댓글을 찾아 `item_comments`로 옮기고 위키 이름을 `이름 (webapp)`으로 바꾼다.

## 범위 밖
- 위키에서 직접 쓴 댓글의 webapp 수정/삭제, 관리자 대리 삭제, 답글, 알림.
- 위키 쪽에서 봇 사본을 고친 경우 webapp으로 역반영(webapp이 원본 — 다음 수정 때 덮어씀).
