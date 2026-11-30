# webapp 댓글 소유권 전환 (2026-11-09)

## 요청
- 어제 추가한 위키↔webapp 댓글 연동 소스 확인(리뷰)
- webapp에서 쓴 댓글의 주체를 webapp 계정으로 바꾸고, 쓴 사람이 수정/삭제 가능하게. 위키에는 봇 계정으로 다시 올림

## 리뷰 결과 (코드 변경 없음)
- 구조: `wiki_comments.py`(GraphQL 클라이언트), `dho_webapp.py`(조회/작성/이미지 라우트), `templates/item.html`, 붙여넣기 JS 2종, `setup_wiki_comment_bot.py`
- 짚은 점: 항목 페이지마다 위키 동기 조회(최대 3초), 이미지 업로드 무제한, mimetype만 신뢰, 업로드 중 제출 시 자리표시 남음, 위키 읽기전용 그룹의 `write:assets` 여부, 봇 JWT 무효 시 재로그인 없음

## 결정 (사용자 선택, 모두 권장안)
- 위키 작성자 표시 `이름 (webapp)` / webapp 목록은 webapp+위키 댓글 병합(봇 사본 숨김) / 위키 반영 실패 시 webapp엔 저장 후 재시도 / 기존 봇 댓글은 webapp 댓글로 이전
- Wiki.js 2.5.314 소스상 `comments.update/delete`는 `manage:comments` 필요 → 봇에 권한 추가

## 행동
- `plan-webapp-comments.md`, `checklist-webapp-comments.md`, `context-notes-webapp-comments.md` 작성
- `wiki_comments.py`, `dho_webapp.py`, `templates/item.html`, `setup_wiki_comment_bot.py` 수정, `migrate_wiki_bot_comments.py`·`test_webapp_comments.py` 신규
- 로컬 봇 권한 갱신(`setup_wiki_comment_bot.py` 재실행), 이전 스크립트 dry-run(로컬 0건)
- 검증: 전체 테스트 105개 통과, Docker 빌드 성공, 로컬 Wiki.js 실연동(작성/수정/삭제/이전) 통과

- (완료, 사용자 요청) NAS 배포 → 봇 권한 갱신 → 기존 봇 댓글 2건 이전 → 공개 페이지에서 webapp 댓글 2건·중복 없음 확인

## 미해결
- 브라우저에서 실제 수정/삭제 동작 확인(사용자)
