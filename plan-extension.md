# ssjoy 상세 화면을 보내는 브라우저 확장 프로그램

## 배경 (2026-12-24 사용자 요청)
- HTML을 복사해 붙여넣는 과정(`plan-paste-html.md`)을 버튼 한 번으로 줄인다.

## 구조 (`extension/`, 크롬·엣지 Manifest V3)
- `content.js` — ssjoy 상세 화면에 버튼을 넣고 카테고리, 게임 ID, `dhoinfoRead` HTML을 넘긴다.
- `content.js`는 목록의 각 줄에도 버튼을 넣는다. 누르면 그 항목의 상세 화면이 새 탭으로 열리고 같은 탭에서 보내기가 이어진다(2026-12-27 요청).
- `background.js` — 우리 사이트의 `/<카테고리>/new`를 새 탭으로 열어 붙여넣기 칸에 넣고 '칸 채우기'를 누른다. 이미 있는 항목은 웹사이트가 수정 화면으로 넘긴다.
- `options.html`, `options.js` — 사이트 주소 저장과 접근 권한 요청.
- 테스트는 `NODE_PATH=$(npm root -g) node dev/test_extension.js`.

## 설치
1. 폴더를 받아 압축을 푼다.
2. `chrome://extensions`(엣지는 `edge://extensions`)에서 개발자 모드를 켜고 '압축해제된 확장 프로그램을 로드합니다'로 폴더를 고른다.
3. 열린 설정 화면에 사이트 주소를 넣고 접근을 허용한다.

## 범위 밖
- 목록을 돌며 가져오기, 자동 저장, 웹 스토어 등록.
