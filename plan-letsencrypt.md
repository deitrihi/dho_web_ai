# Let's Encrypt 와일드카드 인증서 전환 계획

## 목표
Cloudflare 프록시(오렌지 구름)를 끄고 집 NAS로 바로 접속해도 브라우저가 믿는 인증서를 쓰게 한다. 지금 인증서는 Cloudflare Origin CA라서 Cloudflare만 믿는다.

## 방법
- NAS `/volume1/docker/acme`에 acme.sh 컨테이너(daemon)를 둔다. Cloudflare 계정 토큰(DNS Edit)으로 `*.deitrihi.dev`를 DNS-01 방식으로 발급하고 자동 갱신한다.
- 새 인증서는 `nginx/certs/le-fullchain.pem`, `le-key.pem`에 별도 파일로 저장한다. 기존 `cert.pem`/`key.key`(Origin CA)는 롤백용으로 남긴다.
- `nas.conf`의 `ssl_certificate` 경로를 새 파일로 바꾼다(기존 conf 백업).
- nginx-proxy가 12시간마다 `nginx -s reload`해서 갱신된 인증서를 읽는다(acme 컨테이너에 docker 소켓을 주지 않기 위해).
- 확인이 끝나면 사용자가 Cloudflare에서 NAS용 레코드를 회색 구름으로 바꾼다.

## 롤백
`nas.conf`를 백업본으로 되돌리고 `docker exec nginx-proxy nginx -s reload`.
