# 결정 노트 — GitHub Actions 외부 배포

- self-hosted runner를 쓰지 않는다. 이 저장소는 public이라 외부 PR 코드가 NAS에서 실행될 위험이 있다. GitHub 서버 + Tailscale로 한다.
- Tailscale 컨테이너는 배포 폴더 밖에 둔다. 배포 폴더 안이면 `deploy.sh`의 `rsync --delete`로 지워진다.
- GitHub에는 `.env`가 없으므로 Actions 배포는 NAS의 `.env`를 전송·삭제 대상에서 뺀다. 환경변수 변경은 집 PC `deploy.sh`로 한다.
- public 저장소는 Actions 로그도 공개된다. 비밀값과 접속 주소를 로그에 남기지 않는다.
- UGOS 방화벽(`UG_SSH_INPUT`)은 SSH를 사설 대역(192.168/16, 10/8, 172.16/12)에만 허용하고 나머지는 DROP한다. Tailscale 대역(100.64.0.0/10)과 127.0.0.1도 막힌다. 웹앱 포트는 Tailscale 주소로 응답한다. 해결 방법은 미정(2026-12-10).
