# GitHub Actions 외부 배포

## 2026-12-10

### 요청
- 여러 PC에서 설치 없이 claude.ai로 개발하고 NAS에 배포. NAS Tailscale 컨테이너 기동

### 행동
- 배포 방식 비교 후 GitHub 서버 + Tailscale로 결정
- NAS 인증 키 파일 권한을 본인 전용(600)으로 변경, Tailscale 컨테이너 기동
- `tag:nas`, 재시작 후 로그인 유지, 기존 서비스 정상 확인

### 결정
- context-notes-actions-deploy.md 참고

### 미해결
- UGOS 방화벽이 Tailscale 대역의 SSH를 차단 — 해결 방법 사용자 확인 필요
- SSH 키·Secrets·OIDC·워크플로는 아직 안 함
