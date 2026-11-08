# google-로그인-도입

## 2026-11-08 | 설계

### 요청
- webapp에 Google 로그인 도입. 필요 조건 문의 후 방향 결정

### 행동
- webapp·chat·Wiki.js 배포 구조, 사용자별로 나눌 데이터, sync의 /import 호출 방식 확인
- plan-google-login.md, checklist-google-login.md, context-notes-google-login.md 작성

### 결정
- 공개 열람 유지, 로그인 시 개인화(검색 정렬, 정박 페널티, 생산 카트·비교·항로, 생산 출발/도착지)
- 로그인은 Google 계정 누구나, 편집과 chat은 ALLOWED_EMAILS만
- Wiki.js는 열람 공개, 편집은 관리자가 허용 계정을 편집 그룹으로 지정
- 기존 전역 설정 테이블은 기본값으로 유지

### 미해결
- 사용자가 Google Cloud Console에서 OAuth 클라이언트 발급 필요
