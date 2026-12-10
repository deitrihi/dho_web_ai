# 결정 노트 — GitHub Actions 외부 배포

- self-hosted runner를 쓰지 않는다. 이 저장소는 public이라 외부 PR 코드가 NAS에서 실행될 위험이 있다. GitHub 서버 + Tailscale로 한다.
- Tailscale 컨테이너는 배포 폴더 밖에 둔다. 배포 폴더 안이면 `deploy.sh`의 `rsync --delete`로 지워진다.
- GitHub에는 `.env`가 없으므로 Actions 배포는 NAS의 `.env`를 전송·삭제 대상에서 뺀다. 환경변수 변경은 집 PC `deploy.sh`로 한다.
- public 저장소는 Actions 로그도 공개된다. 비밀값과 접속 주소를 로그에 남기지 않는다.
- UGOS 방화벽(`UG_SSH_INPUT`)은 SSH를 사설 대역(192.168/16, 10/8, 172.16/12)에만 허용하고 나머지는 DROP한다. Tailscale 대역(100.64.0.0/10)과 127.0.0.1도 막힌다. 웹앱 포트는 Tailscale 주소로 응답한다.
- UGOS 방화벽 화면의 규칙은 `UG_INPUT`에 들어가 `UG_SSH_INPUT`의 DROP보다 늦게 적용된다. SSH에는 효과가 없어 원래대로 껐다. SSH 차단은 이 스위치와 무관하게 항상 작동한다.
- `tailscale serve --bg --tcp=22 tcp://<NAS 내부 IP>:22`로 해결한다. 127.0.0.1은 방화벽 허용 목록에 없어 내부 IP로 넘긴다. 설정은 state 폴더에 남아 재시작해도 유지된다. 끄는 명령은 `tailscale serve --tcp=22 off`.
- NAS 안에서 자기 Tailscale 주소의 22번은 sshd와 포트가 겹쳐 시험할 수 없다(로그의 `address already in use`도 이 때문). 2222번으로 임시 시험해 전달과 호스트 키 일치를 확인하고 지웠다.
- Secrets는 저장소 전체가 아니라 `nas` 환경에 두고 main만 허용한다. 작업 브랜치에서 워크플로를 바꿔도 NAS 키를 쓸 수 없다.
- NAS의 Actions 키는 `restrict` 옵션으로 등록했다(포트 전달·터미널 금지). 폐기할 때는 `authorized_keys`의 `dho-actions-deploy` 줄을 지운다. 로컬 사본은 남기지 않았다.
- 이 저장소의 OIDC subject는 숫자 ID가 들어간 형식이다. `repo:deitrihi@20063636/dho_web_ai@1321852034:environment:nas`
- NAS 배포 폴더에는 git에 없는 파일(로그, 예전 DB, 노션 동기화 스크립트)이 있어 전체 삭제 동기화를 하지 않는다. 폴더째 이미지에 들어가는 `templates static chat/app chat/lib chat/public`만 비우고 푼다. 그 밖의 위치에서 git에서 지운 파일은 NAS에 남는다.
- Tailscale 액션은 Secrets를 다루므로 태그가 아닌 커밋 SHA로 고정했다.
