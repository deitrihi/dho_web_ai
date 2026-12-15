# 캐릭터별 완료 체크 — 체크리스트

- [x] `completion.py` 연결 규칙(거슬러 찾기, 캐릭터별 상태) + `test_completion.py`(DB 없음)
- [x] `character_completions` 테이블 생성(webapp 기동 시)
- [x] `item_detail`에서 캐릭터 목록·완료 상태 계산
- [x] POST `/completions` (본인 캐릭터만)
- [x] `templates/item.html` 완료 버튼 + 모달, `static/completion.js`
- [x] `test_completions.py`(DB) — 저장·권한·연결 표시
- [x] `Dockerfile`에 `completion.py` 추가, CLAUDE.md DB 없는 테스트 목록에 추가
- [x] 테스트 실행(전체 337개 통과) — 브라우저 화면 확인은 못 함(로그인 필요)
- [x] CHANGELOG, 로그, 커밋
