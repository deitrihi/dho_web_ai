# .env 배포

## 2026-12-17

### 요청
- 최신 main으로 브랜치 갱신, 수정한 .env를 NAS에 배포

### 행동
- 2026-12-15 브랜치와 로컬 main을 origin/main(e2fe491)으로 fast-forward
- `.env.example`에 webapp 로그인·GA 변수(SECRET_KEY, GOOGLE_CLIENT_ID/SECRET, ALLOWED_EMAILS, GA_MEASUREMENT_ID) 예시 추가
- 집 PC에서 `./deploy.sh`(전체) 실행, 다섯 컨테이너 모두 다시 만들어져 기동 확인

### 결정
- .env는 Actions로 안 가므로 deploy.sh로 배포
- DHO_API_KEY, DHO_CHAT_API_KEY는 서버가 읽지 않는 클라이언트용 키라 `.env.example`에 넣지 않음

### 미해결
- 저장소에 추적하지 않는 파일(browser.json, headers.txt 등)이 있어 deploy.sh가 NAS로 함께 보냄
