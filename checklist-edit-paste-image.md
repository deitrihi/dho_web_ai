# 체크리스트 — 정보 수정 페이지 이미지 붙여넣기

- [x] `with_images()` + 상세 페이지 설명·정제 텍스트 값에 적용
- [x] `refined_form.html` 설명·텍스트 칸 `data-image-url`, 스크립트 로드
- [x] `comment_paste_image.js` 선택자 확장
- [x] 테스트(`with_images` 단위, 수정 화면 렌더링) 통과
- [x] 로컬 브라우저 확인 (Playwright, 5051: 설명 붙여넣기 → 업로드 → 저장 → 상세 페이지 이미지 로드, 설명·색인·테스트 이미지 원복)
- [x] NAS 배포 (`./deploy.sh webapp`, curl 200: 홈·상세, 수정 화면 `data-image-url` 4칸·스크립트 로드, 새 JS 선택자)
