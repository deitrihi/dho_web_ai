# 체크리스트 — webapp ↔ Wiki.js 댓글 연동

- [x] `wiki_comments.py` 작성 (조회/생성/봇 로그인)
- [x] `test_wiki_comments.py` 작성 → 통과 확인
- [x] `setup_wiki_comment_bot.py` 작성 → 로컬 Wiki.js에 봇 그룹·사용자 생성 확인
- [x] `.env.example`/로컬 `.env`에 봇 계정 변수 추가
- [x] `dho_webapp.py` — `item_detail`에 위키 링크·댓글, 댓글 작성 라우트
- [x] `templates/item.html` — 위키 버튼, 댓글 카드
- [x] 로컬 실검증: 링크 이동, 댓글 표시, 로그인 사용자로 작성 → 위키/webapp 양쪽에 작성자 이름 확인, 비로그인 폼 숨김, 위키 다운 시 페이지 정상
- [x] 전체 테스트 실행
- [x] CHANGELOG, 세션 로그, 커밋
- [ ] (사용자) NAS `.env`에 봇 계정 추가 → `setup_wiki_comment_bot.py` 1회 실행 → 배포
