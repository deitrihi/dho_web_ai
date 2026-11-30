# 체크리스트 — Google 로그인과 사용자별 데이터

## 0. 사전 준비 (사용자)
- [x] Google Cloud Console OAuth 동의 화면 설정(외부, openid email profile)
- [x] 웹 클라이언트 발급, 리디렉션 URI 등록(운영·로컬)
- [x] 로컬 `.env`에 `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `SECRET_KEY`, `ALLOWED_EMAILS` 추가

## 1. 로그인 기반
- [x] `requirements.txt`에 Authlib 추가 (1.9.5)
- [x] `users` 테이블 생성
- [x] `/login`, `/auth/callback`, `/logout` 구현
- [x] `ProxyFix`, `SECRET_KEY`, 세션 쿠키 옵션
- [x] 현재 사용자·허용 여부를 템플릿에 노출, 상단 메뉴 로그인/로그아웃
- [x] 검증: 로컬에서 Google 로그인 왕복, users 행 생성 (사용자 브라우저 확인)

## 2. 편집 권한
- [x] 허용 이메일 확인 데코레이터 (`allowed_required`)
- [x] `/new`, `/edit`, `/import`에 적용, ADMIN_TOKEN 예외
- [x] 편집 버튼은 허용 사용자에게만 표시
- [x] 검증: 비허용 계정 403, sync 방식(Bearer) `/import` 성공 (`test_auth.py`)

## 3. 사용자별 설정 (서버 저장 값)
- [x] `user_settings(user_id, key, value)` 하나로 생성 (정렬 테이블 2개 대신 키별 JSON)
- [x] 검색 정렬 조회: 로그인 사용자 값 → 없으면 전역 기본값
- [x] `/settings` 저장을 사용자별로, 비로그인은 읽기 전용 + 로그인 안내
- [x] 정박 페널티 사용자별
- [x] 생산 출발/도착지: 로그인은 user_settings, 비로그인은 쿠키
- [x] 검증: 두 계정의 설정이 서로 독립 (`test_user_settings.py`)

## 4. 작업 중 목록 동기화 (생산 담기·비교)
- [x] `user_client_state` 생성, `PUT /me/state/<key>`
- [x] 페이지에 서버 값 심기, `static/user_state.js`로 최신 쪽 선택·업로드
- [x] `compare.js`, `produce_cart.js` 연결, 로그아웃 시 브라우저 목록 비우기
- [x] 검증: 다른 브라우저에서 로그인해도 같은 목록 (Playwright 두 컨텍스트, 단위 테스트 3개)

## 4-2. 저장 목록
- [x] `saved_results`, `saved_versions` 생성
- [x] 서버에서 결과 블록 HTML 뜨기(`render_snapshot`), 출발/도착지 명시한 입력 정규화
- [x] `POST /saved`(새로 저장), `POST /saved/<id>/versions`(새 버전), `POST /saved/<id>/recompute`
- [x] `/saved` 목록, `/saved/<id>` 보기(버전 선택, 이름 변경, 삭제)
- [x] 세 페이지 저장 막대, 저장 화면 폼을 원래 페이지로(`saved=<id>`)
- [x] 저장 화면에서 작업 중 목록을 덮어쓰지 않게 막기
- [x] 검증: 저장 → 목록에서 계산 없이 열림, 재계산 시 버전 추가, 다른 사용자 항목 접근 404 (`test_saved.py` 7개, Playwright E2E)

## 4-3. 항로 체크 저장 항목별
- [x] `route_check.js`가 저장 화면에서는 계정(`saved_results.route_done`)에 저장
- [x] 검증: 다른 브라우저에서 같은 저장 항목 체크 유지 (Playwright)

## 5. chat 접근 제한
- [x] webapp `GET /auth/check` (허용 이메일이면 200, 아니면 401/403)
- [x] `chat/proxy.ts`에서 webapp 내부 주소로 확인, 실패 시 로그인 안내
- [x] docker-compose chat 환경변수에 webapp 내부 주소 추가
- [x] 검증: 비로그인·비허용·허용 3가지 경우 (standalone 빌드로 화면·API·logs 확인)

## 6. 테스트·배포
- [ ] 인증·권한 단위 테스트 추가, 기존 테스트 통과
- [ ] NAS `.env` 갱신, `./deploy.sh webapp`, chat 재빌드
- [ ] 운영 도메인 로그인 왕복 확인
- [ ] Wiki.js 관리 화면 Google 전략 설정(사용자와 함께), 편집 그룹 지정
