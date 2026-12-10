# 체크리스트 — GitHub Actions 외부 배포

- [x] Tailscale 접근 규칙(tag:nas, tag:ci), NAS용 인증 키
- [x] NAS Tailscale 컨테이너 기동, `tag:nas`·재시작 후 로그인 유지·기존 서비스 정상 확인
- [ ] Tailscale 경유 SSH 허용(UGOS 방화벽이 차단 중)
- [ ] Actions 전용 SSH 키 생성, NAS·GitHub Secrets 등록
- [ ] Tailscale OIDC 자격 등록(tag:ci)
- [ ] 배포 워크플로 작성, main 병합
- [ ] `webapp` 시험 배포, NAS `.env` 그대로인지 확인
