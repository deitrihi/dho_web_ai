# Checklist — Wiki.js 편집기 클립보드 이미지 붙여넣기

- [x] `static/wiki_paste_image.js`: CodeMirror 찾기 + paste 훅
- [x] 문서 경로 → 에셋 폴더 찾기/만들기
- [x] `/u` 업로드 + 자리 표시 교체/실패 처리
- [x] `node --check`
- [x] 로컬 Wiki.js 편집기에서 헤드리스 Chromium으로 붙여넣기 → 폴더 생성·업로드·삽입·이미지 응답 확인
      (`test/Paste-Image` → 폴더 `test/paste-image`, 자리 표시 → 링크 교체, 이미지 200 image/png, 미리보기 표시, 두 번째 붙여넣기는 기존 폴더 재사용)
- [ ] webapp NAS 배포(스크립트 제공)
- [ ] nginx 변경 diff를 사용자에게 보여주고 승인받기
- [ ] NAS nginx 적용(`nginx -t` 후 reload) → 실사이트 편집기 HTML에 스크립트 확인 → 실사이트 붙여넣기 확인
- [ ] CHANGELOG.md, 세션 로그(`claude_logs/`, Obsidian)
