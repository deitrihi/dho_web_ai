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

## 4. 사용자별 브라우저 데이터 (카트·비교·항로)
- [ ] `user_client_state` 생성, `GET/PUT /me/state/<key>` API
- [ ] `compare.js`, `produce_cart.js`, `route_check.js`에 로그인 시 서버 동기화
- [ ] 첫 로그인 때 서버가 비어 있으면 브라우저 값 업로드
- [ ] 검증: 다른 브라우저에서 로그인해도 같은 목록

## 5. chat 접근 제한
- [ ] webapp `GET /auth/check` (허용 이메일이면 200, 아니면 401/403)
- [ ] `chat/proxy.ts`에서 webapp 내부 주소로 확인, 실패 시 로그인 안내
- [ ] docker-compose chat 환경변수에 webapp 내부 주소 추가
- [ ] 검증: 비로그인·비허용·허용 3가지 경우

## 6. 테스트·배포
- [ ] 인증·권한 단위 테스트 추가, 기존 테스트 통과
- [ ] NAS `.env` 갱신, `./deploy.sh webapp`, chat 재빌드
- [ ] 운영 도메인 로그인 왕복 확인
- [ ] Wiki.js 관리 화면 Google 전략 설정(사용자와 함께), 편집 그룹 지정
