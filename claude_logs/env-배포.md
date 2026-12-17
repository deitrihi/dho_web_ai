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

## 2026-12-17 (main 병합)

### 행동
- origin/main(0fcc75b, 챗봇 계산 도구·대화 목록)을 2026-12-15 브랜치에 병합, CHANGELOG 충돌은 두 항목을 모두 남겨 해결
- DB 없이 되는 테스트 154개 통과(1개 건너뜀)

### 결정
- main이 `DHO_CHAT_API_KEY`를 `.env.example`과 chat 서비스에 넣었으므로 앞서 "서버가 읽지 않는 키"라고 본 판단은 이제 맞지 않음. 예시는 main 것을 그대로 씀

## 2026-12-17 (webapp·chat 배포)

### 행동
- 집 PC에서 `./deploy.sh webapp`, `./deploy.sh chat` 실행, 두 컨테이너 다시 만들어져 기동 확인(gunicorn, Next.js Ready)

### 미해결
- chat 빌드에 Turbopack 경고(`lib/error-log.ts`의 process.cwd() 동적 경로)가 나오지만 빌드는 성공. 이번 병합 전부터 있던 코드

## 2026-12-17 (chat 재배포)

### 요청
- chat 배포(21:27에 .env를 다시 고침)

### 행동
- `./deploy.sh chat` 실행. .env가 바뀌어 postgres도 다시 만들어짐
- chat 기동 확인, webapp `/public/` 200, Wiki.js 200. Wiki.js 로그에 postgres 재시작 때 끊긴 연결 오류 한 줄이 있으나 이후 정상 응답

### 결정
- .env를 바꾼 뒤 서비스 하나만 배포해도 compose가 postgres까지 다시 만들 수 있으니, 배포 후 다른 서비스도 확인한다
