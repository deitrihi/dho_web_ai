# Plan — Wiki.js 편집기 클립보드 이미지 붙여넣기

## 배경

Wiki.js 2.5.314 마크다운 편집기는 클립보드 이미지 붙여넣기 코드가 주석 처리돼 있어서
(`editor-markdown.vue`의 `onCmPaste`) 지원하지 않는다. 지금은 에셋 업로드 창을 열어서 올려야 한다.

## 요구사항 (사용자 확정)

1. 편집기에서 Ctrl+V로 클립보드 이미지를 바로 넣는다 — 모든 편집자에게 적용(A안: NAS nginx 주입).
2. 이미지는 **문서별 폴더**에 저장한다(문서 `guides/quest-recommend/roofquest` → 에셋 폴더
   `guides/quest-recommend/roofquest/`).

## 왜 nginx 주입인가

Wiki.js 관리자 코드 주입(`injectBody`)은 보기 페이지(`page.pug`)에만 출력되고 편집기
(`editor.pug`)에는 CSS만 출력됨 — 로컬에서 `/ko/guides`엔 스크립트가 있고 `/e/ko/guides`엔 없음을
확인. 그래서 NAS nginx가 `/e/` 응답 HTML의 `</body>` 앞에 `<script>`를 끼워 넣는다(`sub_filter`,
nginx:alpine에 포함 확인).

## 흐름

1. `static/wiki_paste_image.js`(webapp이 제공)가 편집기 CodeMirror(`.CodeMirror` 요소의 인스턴스)를 찾아
   `paste` 이벤트를 건다.
2. 클립보드에 이미지가 있으면 기본 붙여넣기를 막고, 커서에 `![업로드 중: 파일명]()` 자리 표시를 넣는다.
3. URL(`/e/<locale>/<path>`)에서 문서 경로를 얻고, 경로 조각마다 에셋 폴더를 찾거나 만든다
   (GraphQL `assets.folders` / `assets.createFolder`, 사용자 JWT).
4. Wiki.js 업로드 API(`POST /u`, FilePond와 같은 multipart 형식: `mediaUpload`=`{"folderId":N}` + 파일)로 올린다.
5. 자리 표시를 `![파일명](/<폴더경로>/<파일명>)`로 바꾼다. 실패하면 자리 표시를 지우고 알린다.

## 폴더 이름 규칙

Wiki.js 폴더 이름 제한(소문자, `.()=!@#$%?&*+`~<>,;:\/[]¬{|` 공백 불가, 2글자 이상, `ko`/`en-us` 같은
로케일 모양 불가)에 맞춰 경로 조각을 바꾼다 — 소문자화, 불가 문자는 `-`, 2글자 미만이거나 로케일
모양이면 뒤에 `_`.

## 변경 파일

- `static/wiki_paste_image.js` (신규)
- NAS `/volume1/docker/nginx/conf.d/nas.conf` — wiki 서버 블록에 `/e/` 전용 location 추가
  (**변경 전 사용자에게 diff 확인**)

## 범위 밖

- 드래그 앤 드롭 업로드, 이미지 크기 조정/압축
- 문서 이동·이름 변경 시 에셋 폴더 따라 옮기기
