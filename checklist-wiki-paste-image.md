# Checklist — Wiki.js 편집기 클립보드 이미지 붙여넣기

- [x] `static/wiki_paste_image.js`: CodeMirror 찾기 + paste 훅
- [x] 문서 경로 → 에셋 폴더 찾기/만들기
- [x] `/u` 업로드 + 자리 표시 교체/실패 처리
- [x] `node --check`
- [x] 로컬 Wiki.js 편집기에서 헤드리스 Chromium으로 붙여넣기 → 폴더 생성·업로드·삽입·이미지 응답 확인
      (`test/Paste-Image` → 폴더 `test/paste-image`, 자리 표시 → 링크 교체, 이미지 200 image/png, 미리보기 표시, 두 번째 붙여넣기는 기존 폴더 재사용)
- [x] webapp NAS 배포(스크립트 제공) — `https://dho.deitrihi.dev/static/wiki_paste_image.js` 200
- [x] nginx 변경 diff를 사용자에게 보여주고 승인받기
- [x] NAS nginx 적용(`nginx -t` 후 reload, 백업 `nas.conf.bak-20261031`) → 실사이트 편집기 HTML에 스크립트 확인(보기 페이지·이미지·홈 이동·GraphQL·사이트 영향 없음)
- [ ] 실사이트 붙여넣기 확인 — 실위키에 테스트 문서/이미지를 만드는 작업이 권한 확인에서 거부돼서 사용자가 직접 확인
- [x] CHANGELOG.md, 세션 로그(`claude_logs/`, Obsidian)
