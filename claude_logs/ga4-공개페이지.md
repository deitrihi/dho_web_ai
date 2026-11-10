# GA4 공개 페이지

## 2026-11-10

### 요청
- 웹 로그 기록 → GA4로 결정, 측정 ID 발급 안내, `/public`만 대상으로 적용

### 결정
- GA4(측정 ID G-D5QKB7DWWX), 공개 페이지(`/public`, 공유 페이지 포함)에만. 별도 이벤트는 범위 밖
- 대안으로 Cloudflare Web Analytics·Umami·서버 로그를 안내했고 사용자가 GA4 선택

### 행동
- `.env` `GA_MEASUREMENT_ID`, `dho_webapp.py`·`base.html` gtag, 테스트 120개 통과

### 미해결
- 없음 (배포 완료: 운영 /public/, /public/compare, 공유 페이지 소스에 gtag 코드 확인. GA4 실시간 보고서는 사용자 확인)
