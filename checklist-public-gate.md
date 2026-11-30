# 체크리스트 — 외부 공개 범위 제한

- [x] `dho_webapp.py` 공개 엔드포인트 화이트리스트 + `before_request` 게이트
- [x] `templates/base.html` 비허용 사용자에게 검색창·설정·chat.ai 숨김
- [x] `templates/item.html` 댓글 폼을 허용 사용자만
- [x] `templates/_produce_macros.html` "설정에서 변경" 링크를 허용 사용자만
- [x] `test_auth.py` 게이트 테스트 추가, 기존 테스트 전체 실행
- [x] `.env` ALLOWED_EMAILS에 deitrihi@gmail.com 포함 확인

검증: 전체 단위 테스트 111개 통과(기준선 105개 + 게이트 6개). 비허용 계정으로 `/recipe/<id>`, `/recipe/<id>/produce`, `/produce` 200, 댓글 폼·설정 링크 숨김 확인.
- [x] NAS 배포 후 운영에서 비로그인 확인
- [x] 사용자 요청으로 코드 되돌림·재배포 (재작업 예정, 구현은 169cc86 참고)
