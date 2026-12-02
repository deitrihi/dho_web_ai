# 해역조사 — 게임 화면 캡처로 좌표 입력

## 2026-12-02

### 요청
- 해역조사 경로 편집 표의 좌표 칸 옆에 화면 버튼 → 게임 창 선택 → 스샷에서 영역 드래그 → 좌표 추출·입력

### 결정
- 좌표 글자 OCR, 브라우저 Tesseract.js, 게임 창은 처음 한 번만 선택(공유 유지), 영역은 매번 드래그

### 행동
- `static/sea_survey_capture.js` 신규 — getDisplayMedia(창 우선, 포커스 이동 안 함)·스트림 유지·영역 드래그·확대/회색조/반전 전처리·Tesseract.js(숫자만)·범위에 맞는 첫 숫자 쌍을 X·Y로
- `sea_survey_edit.js`/`sea_survey_edit.html` — 행마다 화면 버튼과 캡처 팝업, setX/setY로 기존 입력 로직 공유
- 테스트 246개 통과(Docker Desktop이 꺼져 있어 켬). Playwright로 가짜 화면 공유 흐름 확인: "12345, 3456" 읽어 적용, 두 번째는 창 선택 없이

### 미해결
- 실제 게임 화면의 좌표 표시 형식·글꼴로 인식률 확인 필요(사용자)

### NAS 배포
- `./deploy.sh webapp` 배포, 컨테이너 기동 로그 정상, 실사이트에서 `sea_survey_capture.js`(200)와 새 `sea_survey_edit.js` 제공 확인
- 작업 브랜치를 main에 fast-forward 병합
