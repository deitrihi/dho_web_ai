# 결정 기록 — webapp 댓글 소유권 전환

## 2026-11-09
- 사용자 요청: webapp에서 쓴 댓글의 주체는 webapp 계정이어야 하고 쓴 사람이 수정/삭제할 수 있어야 한다. 위키에는 봇 계정으로 다시 쓴다. 세부 선택은 `plan-webapp-comments.md`의 "결정" 참고(모두 권장안).
- Wiki.js 2.5.314 소스 확인(`server/models/comments.js`, `server/graph/schemas/comment.graphql`): `comments.update`/`delete`는 `manage:comments`가 있어야 한다(작성자 본인 여부는 안 봄). 그래서 봇에 `manage:comments`를 준다 — 봇이 위키의 다른 댓글도 고칠 수 있게 되지만, webapp은 자기 `item_comments`에 연결된 위키 id만 건드린다.
- `comments.update`는 정리된 `render`를 돌려준다. 생성은 id만 돌려주므로 이름을 바꾸는 wikidb `UPDATE ... RETURNING render`로 render를 받는다 → webapp은 마크다운 렌더러를 따로 두지 않고 위키의 render를 저장해서 쓴다.
- 동시 재시도(gunicorn 워커 여러 개)로 같은 댓글이 위키에 두 번 올라가지 않게 동기화는 `SELECT ... FOR UPDATE SKIP LOCKED`로 행을 잡고 한다.
- 위키 사본이 위키에서 지워져 있으면(관리자 삭제) 수정 시 새로 올리고, 삭제 시 그냥 webapp 행만 지운다 — wikidb에서 존재 여부를 직접 본다.
- Wiki.js는 2자 미만 댓글을 거절한다(`CommentContentMissing`). webapp이 1자 댓글을 저장하면 위키 반영이 영원히 실패하므로 `validate_content`에 최소 2자(`too_short`)를 추가했다.
- webapp 화면은 위키 반영 전(또는 수정 후 미반영)이면 이전 render 대신 원문을 줄바꿈 유지로 보여주고 "위키 미반영" 배지를 단다. 재시도는 항목 페이지를 열 때 백그라운드 스레드로(같은 댓글은 30초에 한 번, Wiki.js minDelay와 같게). 아무도 안 여는 항목의 미반영 댓글은 그대로 남는다 — 사용자가 적어 감수.
- 수정은 Wiki.js minDelay(새 댓글 작성 기준) 영향을 받지 않는다 — 작성 직후 수정이 바로 반영되는 것을 로컬에서 확인.
- 비로그인 POST는 `abort(redirect(login))`로 항목 페이지로 돌아오게 했다(기존 동작 유지).
- 테스트: `test_wiki_comments.py`(순수 로직, 21개), `test_webapp_comments.py`(실제 로컬 DB + 가짜 봇/wikidb, 9개 — 본인만 수정/삭제, 위키 다운 시 저장 후 재시도, 위키에서 사본이 지워졌을 때 재게시, 봇 사본 중복 숨김). 전체 105개 통과.
- 로컬 실연동(실제 Wiki.js, `ship/14167`): 작성 → 위키 이름 `E2E사용자 (webapp)`, 수정 → 위키 content/render 반영, 삭제 → 위키 행 삭제, 기존 방식 봇 댓글 → `migrate_wiki_bot_comments.py` 이전(재실행 시 0건) → 삭제까지 확인. 테스트 데이터 정리함.
- NAS 배포(`./deploy.sh webapp`) → 컨테이너에서 `setup_wiki_comment_bot.py`(manage:comments 반영) → `migrate_wiki_bot_comments.py` dry-run 2건 확인 후 이전 2건(`ship/4086537`, wiki#1·#2 → webapp #1·#2, 위키 이름 `Deitrihi Kim (webapp)`). 공개 페이지에 webapp 댓글 2건, 봇 사본 중복 없음 확인. 실제 수정/삭제 클릭은 사용자 확인 필요.
