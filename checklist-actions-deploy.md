# 체크리스트 — GitHub Actions 외부 배포

- [x] Tailscale 접근 규칙(tag:nas, tag:ci), NAS용 인증 키
- [x] NAS Tailscale 컨테이너 기동, `tag:nas`·재시작 후 로그인 유지·기존 서비스 정상 확인
- [x] Tailscale 경유 SSH 전달(`tailscale serve`) 설정, 재시작 후 유지 확인
- [x] 다른 Tailscale 기기에서 22번 접속 확인(시험 배포 때)
- [x] Actions 전용 SSH 키 생성, NAS·GitHub `nas` 환경 Secrets 등록, 로그인 확인
- [x] Tailscale OIDC 자격 등록(tag:ci)
- [x] 배포 워크플로 작성(actionlint, NAS 임시 폴더 전송 시험)
- [x] main 병합
- [x] `webapp` 시험 배포, NAS `.env` 그대로인지 확인
- [x] 저장소용 `CLAUDE.md` 작성
- [ ] `chat`, `sync` Actions 배포 확인(다음 배포 때)
