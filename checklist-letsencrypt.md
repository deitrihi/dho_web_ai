# Let's Encrypt 전환 체크리스트

- [x] 1단계: NAS용 레코드 CNAME → deitrihi.iptime.org (Proxied 유지) — 사용자
- [x] Cloudflare 계정 토큰 확인(zone 접근, DNS 읽기)
- [x] acme.sh 컨테이너 구성, 토큰 파일 권한 600
- [x] `*.deitrihi.dev` 발급, certs에 별도 파일로 설치
- [x] nas.conf 백업 후 인증서 경로 교체, `nginx -t`, reload
- [x] nginx-proxy 12시간 주기 reload 적용
- [x] Cloudflare 경유 접속 정상, NAS 직접 접속 시 인증서 신뢰 확인
- [x] 사용자: 회색 구름 전환 → 속도 측정
