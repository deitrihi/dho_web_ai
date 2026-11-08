# webapp-위키-댓글-연동 (2026-11-08)

## 요청
1. webapp 데이터와 wiki 항목 일치도 확인
2. webapp 항목 페이지 ↔ 위키 문서 연동: 위키 링크, 위키 댓글 하단 표시, webapp에서 위키 댓글 작성

## 행동
- 일치도: 로컬 items_core 33,497건 vs wikidb dho/ 페이지 33,497건 대조 — 누락 0, 본문(재생성 마크다운 대비) 100% 일치, 동기화 후 데이터 변경 0. `wiki_page_state`에 고아 행 3건(ship 900000000~2, 테스트 데이터 추정). NAS는 미확인.
- 댓글 연동 구현: `wiki_comments.py`, `setup_wiki_comment_bot.py`, `dho_webapp.py`(item_detail + POST /<category>/<id>/comments), `templates/item.html`, `.env.example`, `Dockerfile`, `test_wiki_comments.py`
- 로컬 Wiki.js에 댓글봇 그룹(id=3)·봇 계정 생성, 로컬 `.env`에 봇 계정 추가

## 결정
- 작성자: 봇 계정으로 올린 뒤 wikidb comments.name/email을 webapp 사용자로 덮어씀(사용자 선택)
- 작성 권한: Google 로그인 사용자 누구나(사용자 선택)
- 페이지 id는 wikidb에서 조회(singleByPath는 manage:pages 필요)
- 상세: `plan-wiki-comments.md`, `context-notes-wiki-comments.md`

## 미해결
- (완료) NAS 배포: NAS `.env`에 봇 계정 추가(백업 `.env.bak_before_comment_bot`) → `./deploy.sh webapp` → NAS Wiki.js에 댓글봇 그룹(id=3)·계정 생성. 공개 페이지에서 위키 버튼·댓글 카드·로그인 안내 확인. 운영 위키에 테스트 댓글은 쓰지 않음(사용자 확인 필요)
- 봇 계정 공유로 30초 연속 작성 제한이 모든 사용자에게 공유됨(필요 시 위키 관리에서 minDelay 조정)
