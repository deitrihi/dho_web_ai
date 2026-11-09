# Let's Encrypt 전환 결정 기록

## 2026-11-09
- 결정: 네임서버는 Cloudflare 유지. 가비아는 certbot/acme.sh DNS API 지원이 없어서 와일드카드 자동 갱신이 어렵다.
- 결정: NAS용 레코드(dho/wiki/nas/webui)는 고정 A 레코드 대신 CNAME → deitrihi.iptime.org(ipTIME DDNS). 집 IP는 mstsc 레코드로 이미 공개 상태라 IP 노출 단점은 사실상 없음.
- 사고: dho를 인증서 교체 전에 DNS only로 저장 → Origin CA 인증서 거부, .dev HSTS로 접속 불가. Proxied로 복구. 회색 구름은 반드시 인증서 교체 후.
- 토큰: 사용자 계정 토큰(cfat_…, 계정 소유). `/user/tokens/verify`는 실패, `/accounts/<id>/tokens/verify`로 확인. zone 설정(ssl 모드) 읽기 권한은 없음. 토큰 값은 NAS `/volume1/docker/acme/cf.env`(600)에만 둔다. git·로그에 남기지 않는다.
- 결정: 갱신 후 reload는 acme 컨테이너에 docker 소켓을 주지 않고 nginx-proxy가 12시간마다 스스로 reload. DNS 수정 토큰을 가진 컨테이너가 NAS 전체 권한까지 갖는 걸 피하려고.
- 참고: nas.conf에는 dho, wiki server 블록만 있다. nas/webui.deitrihi.dev는 별도 server 블록이 없어서 443 기본 server(dho)로 간다 — 이번 작업 범위 밖.
- 구성(NAS, repo 밖): `/volume1/docker/acme/{docker-compose.yaml, cf.env(600), data/}`, 이미지 `neilpang/acme.sh:3.1.1`, 컨테이너 `acme-sh`(daemon, crond 매일 02:37 UTC). 기본 CA를 letsencrypt로 지정, ec-256.
- 발급: `*.deitrihi.dev`(루트 도메인은 외부 호스팅이라 제외), 발급 2026-11-09, 만료 2027-02-07, 갱신 예정 2027-01-07. 설치 경로 `/certs/le-fullchain.pem`, `/certs/le-key.pem`(= nginx `/etc/nginx/certs/`).
- nginx: `nas.conf` 인증서 경로 교체, 백업 `nas.conf.bak-20261109-origin-ca`. compose에 `command`로 12시간 reload 루프 추가, 백업 `docker-compose.yaml.bak-20261109`.
- 주의: nginx compose 프로젝트 이름이 `nginx-proxy`(폴더명 nginx와 다름). `docker compose -p nginx-proxy up -d`로 해야 한다. 그냥 `up`하면 컨테이너 이름 충돌.
- 확인: Cloudflare 경유 / 집 IP 직접(--resolve 222.98.226.165) 모두 인증서 신뢰(ssl_verify 0). 직접 접속 TTFB 0.12초.
- 롤백: nas.conf를 백업본으로 되돌리고 `docker exec nginx-proxy nginx -s reload`.
- 완료: 사용자가 dho/wiki/nas/webui를 DNS only로 전환. 1.1.1.1·시스템 DNS 모두 222.98.226.165, 인증서 신뢰(ssl_verify 0).
- 측정(집 PC → 공인 IP, 3회): / 0.09초(이전 Cloudflare 경유 0.8~4.3초), /search?q=대포 0.32초(이전 1.3~1.6초), style.css 0.03초(이전 1.1초), wiki 0.08초. /chat 401은 비로그인 정상 응답(NAS 직접도 401).
- 남은 점: 집 밖(모바일 데이터 등)에서의 속도는 측정 못 함. Cloudflare DDoS 방어·정적 파일 캐시는 이제 없음.
