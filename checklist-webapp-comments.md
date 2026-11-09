# 체크리스트 — webapp 댓글 소유권 전환

- [x] `wiki_comments.py` — update/delete, 작성자 이름, 병합, 동기화 함수
- [x] `test_wiki_comments.py` — 새 함수 테스트 → 통과
- [x] `dho_webapp.py` — `item_comments` DDL, 작성/수정/삭제 라우트, 항목 페이지 병합·재시도
- [x] `templates/item.html` — 수정/삭제 UI, 미반영 배지
- [x] `setup_wiki_comment_bot.py` — `manage:comments` 추가 → 로컬 재실행
- [x] `migrate_wiki_bot_comments.py` 작성 → 로컬 실행
- [x] `Dockerfile` — 새 스크립트 포함
- [x] 로컬 실검증: 작성 → 위키 사본(이름 표식), 수정 → 위키 반영, 삭제 → 위키 삭제, 위키 다운 시 미반영 → 재시도, 남의 댓글 수정 불가, 중복 표시 없음
- [x] 전체 테스트, Docker 빌드
- [x] CHANGELOG, 로그, 커밋
- [ ] NAS: 배포 → 봇 설정 재실행 → 이전 스크립트 실행 → 공개 페이지 확인
