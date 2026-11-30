# 계획 — 정보 수정 페이지 클립보드 이미지 붙여넣기

## 목표
정제 데이터 수정 화면(`/<category>/<id>/edit`, `refined_form.html`)에서 Ctrl+V로 이미지를 붙여넣으면
위키 에셋에 올리고 입력칸에 이미지 Markdown을 넣는다. 상세 페이지는 그 이미지를 보여준다.

## 결정 (사용자 확인, 2026-11-15)
- 대상 칸: 설명 + 정제 텍스트(`text` 종류) 칸.
- 표시: 이미지 Markdown만 `<img>`로 렌더링하고 나머지 글자는 지금처럼 이스케이프한다.

## 구조
- 업로드: 댓글 붙여넣기가 쓰는 `POST /<category>/<id>/comments/image` 재사용(댓글봇 계정, 문서별 에셋 폴더, png/jpeg/gif/webp, 5MB).
- `static/comment_paste_image.js`: 선택자를 `textarea[data-image-url]` → `[data-image-url]`(짧은 텍스트 칸은 `<input>`).
- `dho_webapp.py`: `with_images()` — 위키 공개 주소(`WIKIJS_PUBLIC_URL`)로 시작하는 `![..](..)`만 `<img>`로. 상세 페이지 설명, `refined_json` 문자열 분기에 적용.
- `templates/refined_form.html`: 설명·`text` 칸에 `data-image-url`, 스크립트 로드.

## 범위 밖
- 크롤링 원본 수정 화면(`item_form.html`), 드래그 앤 드롭, 쓰지 않은 이미지 정리.
