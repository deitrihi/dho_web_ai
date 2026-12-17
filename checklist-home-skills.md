# Checklist — 첫 화면(/) 스킬 적용

- [x] modern-web-guidance(accessibility, single-line-overflow, defer-rendering-heavy-content 등)·unslop으로 점검
- [x] `templates/index.html` 마크업·문구 정리
- [x] `static/style.css` `.hover-bg` 키보드 초점
- [x] DB 없는 테스트 실행
- [x] 전후 미리보기 게시
- [x] CHANGELOG, claude_logs 기록

## 공개 첫 화면(/public) — 사용자 "공개도 적용"(12-17)

- [x] `templates/public_index.html` 기능 카드 목록화, 문구 정리(링크 그대로)
- [x] `static/public_theme.css` 초점·움직임 줄이기·줄바꿈
- [x] `templates/index.html` 목록 role="list"
- [x] DB 없는 테스트 실행(test_public은 DB가 없어 못 돌림)
- [x] 전후 미리보기에 공개 화면 추가
