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

## 2026-11-08 | 1·2단계 로그인 기반과 편집 권한

### 행동
- dho_webapp.py에 Authlib Google 로그인, users 테이블, allowed_required(허용 이메일 + ADMIN_TOKEN 예외)
- 템플릿 로그인/로그아웃, 편집 버튼 허용 사용자만, test_auth.py 9개 추가(전체 49개 통과)
- .env에 SECRET_KEY 추가
- 로컬 Docker webapp 컨테이너를 멈추고 수정 코드로 로컬 서버 실행, 사용자 브라우저로 로그인·로그아웃 확인, 커밋 bb38d9f

### 문제
- localhost가 ::1로 먼저 연결되는데 서버가 IPv4만 받아 ERR_CONNECTION_REFUSED → 실행기에서 ::1도 대기
- 첫 실행 종료 시 디버그 리로더 자식 프로세스가 남아 포트 중복 점유 → 전부 종료 후 재실행

### 미해결
- 3단계(사용자별 설정)부터 진행, NAS 배포 전 .env 갱신과 nginx X-Forwarded-Proto 확인 필요

## 2026-11-08 | 1·2단계 NAS 배포

### 행동
- 로컬 .env가 deploy.sh로 NAS에 그대로 복사되는 구조라 별도 수정 없이 사용
- ./deploy.sh webapp → .env 변경으로 dho-postgres도 재생성됨
- 첫 기동에서 gunicorn 워커 2개가 동시에 users 테이블(SERIAL) 생성 → UniqueViolation으로 워커 사망, 자동 재시작 후 정상
- 기동 DDL을 pg_advisory_lock(0x44484F30)으로 직렬화, 로컬에서 users 없는 상태 동시 4프로세스 기동 확인, 커밋 8f354b1, 재배포(에러 0)
- 운영 /login의 redirect_uri가 https://dho.deitrihi.dev/auth/callback으로 생성됨(nginx X-Forwarded-Proto 정상), 쿠키 Secure·HttpOnly·SameSite=Lax 확인
- chat 200, wiki 200 확인(wikijs는 postgres 재시작 순간 연결 에러 1회 후 복구)

### 미해결
- 운영 도메인 실제 로그인은 사용자 확인 필요
- Google 인증 플랫폼 게시 상태(프로덕션) 확인 필요

## 2026-11-08 | 3단계 사용자별 설정

### 행동
- user_settings(user_id, key, value) 추가, 검색 정렬·정박 페널티·생산 출발/도착지를 로그인 사용자별 저장
- /settings 저장은 로그인 필요, 비로그인은 안내 + 읽기 전용
- test_user_settings.py 6개 추가(전체 55개 통과), 로컬 서버 재시작 후 비로그인 주요 페이지 200 확인, 커밋 54d4212

### 결정
- 정렬 테이블 2개 대신 키별 JSON 한 테이블
- 전역 설정은 기본값으로 고정(화면에서 변경 불가)
- 로그인 사용자의 "자동" 출발지는 "" 저장(쿠키 값 부활 방지)

### 미해결
- 사용자 브라우저 확인, NAS 배포

## 2026-11-08 | 3단계 NAS 배포

### 행동
- 사용자 브라우저 확인 후 ./deploy.sh webapp, 기동 에러 0, user_settings 테이블 생성, 운영 /, /settings, /produce 200, 비로그인 안내 표시 확인

## 2026-11-08 | 4단계 작업 목록 동기화와 저장 목록

### 요청
- 4단계를 "저장 내용을 목록화, 결과까지 저장, 목록에서는 계산 없이 보기, 필요하면 재계산하고 그 결과도 저장"으로 확장

### 결정 (사용자 선택)
- 저장 대상: 생산 담기, 레시피 생산, 비교
- 재계산은 버전으로 쌓기, 작업 중 목록도 계정 동기화, 항로 체크는 저장 항목별

### 행동
- 4-1: user_client_state + PUT /me/state/<key> + static/user_state.js, Playwright 두 브라우저 확인, 커밋 586d6ca
- 4-2·4-3: saved_results/saved_versions, render_snapshot(서버에서 결과 블록 HTML 뜨기), /saved 목록·보기·재계산·새 버전·이름 변경·삭제, 저장 막대, 저장 화면 항로 체크 계정 저장, test_saved.py 7개(전체 65개 통과), Playwright E2E(저장→열기→체크 다른 브라우저 유지→입력 바꿔 새 버전) 통과, 커밋 2ef3717

### 미해결
- 사용자 브라우저 확인, NAS 배포
- 5단계 chat 접근 제한, Wiki.js 설정

## 2026-11-08 | 4단계 NAS 배포

### 행동
- ./deploy.sh webapp, 기동 에러 0, user_client_state·saved_results·saved_versions 생성 확인
- 운영 /, /produce, /compare 200, /saved는 비로그인 시 로그인으로 302, 새 정적 파일 200, 비로그인 저장 막대 안내 확인

## 2026-11-08 | 5단계 chat 접근 제한

### 행동
- webapp /auth/check, chat/proxy.ts, compose WEBAPP_INTERNAL_URL, 테스트 66개 통과, 커밋 ef3a07b
- standalone 빌드로 비로그인 401·비허용 403·허용 200(화면·API·logs) 확인

### 문제
- next start는 standalone 설정에서 동작 안 함 → standalone server.js로 확인
- matcher가 basePath 루트(/chat)를 못 잡음 → "/" 추가

### 미해결
- 사용자 브라우저 확인, NAS 배포(webapp + chat), Wiki.js 설정 안내

## 2026-11-08 | Wiki.js AI 다듬기 권한 제한, webapp·chat NAS 배포

### 행동
- Wiki.js Google 자가 가입 대비 /wiki/refine을 편집 그룹(WIKI_EDITOR_GROUPS 기본 Administrators,편집자)만 허용, 로컬 Wiki.js JWT로 확인, 커밋 a95ee30
- ./deploy.sh webapp, ./deploy.sh chat — 운영 /chat·/chat/logs 401, API JSON 401, 로그인 링크 https://dho.deitrihi.dev/login?next=/chat-ai, chat 환경변수 확인, 에러 0
- 계정 추가 방법 안내(ALLOWED_EMAILS + 배포, .env 변경 시 postgres 재생성 주의)

### 미해결
- Wiki.js 관리 화면 설정(사용자 작업), 운영에서 허용 계정 chat 사용 확인
