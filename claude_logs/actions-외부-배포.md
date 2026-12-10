# GitHub Actions 외부 배포

## 2026-12-10

### 요청
- 여러 PC에서 설치 없이 claude.ai로 개발하고 NAS에 배포. NAS Tailscale 컨테이너 기동

### 행동
- 배포 방식 비교 후 GitHub 서버 + Tailscale로 결정
- NAS 인증 키 파일 권한을 본인 전용(600)으로 변경, Tailscale 컨테이너 기동
- `tag:nas`, 재시작 후 로그인 유지, 기존 서비스 정상 확인

- UGOS 방화벽 규칙은 효과가 없어 원래대로 끄고, `tailscale serve`로 SSH 전달 설정(2222번 임시 시험 성공, 재시작 후 유지)
- Actions 전용 SSH 키를 NAS와 GitHub `nas` 환경(main만 허용)에 등록, `.github/workflows/deploy.yml` 작성·검사

### 결정
- context-notes-actions-deploy.md 참고

### 미해결
- 22번은 다른 Tailscale 기기에서 접속 확인 필요(시험 배포 때)
- NAS의 SSH 차단 규칙에 약 1만 건 누적 — 공유기 22번 포트포워드·DMZ 확인 권유
- 시험 배포 결과는 옵시디언 로그에 기록

### 병합
- Tailscale OIDC 등록 완료(사용자), main 병합·push 후 Actions로 webapp 시험 배포
- 첫 실행은 호스트 키 Secret 오류로 전송 전 중단, 값 수정 후 webapp 배포 성공

### 저장소용 CLAUDE.md
- claude.ai에서는 PC의 전역 지침·메모리를 못 읽어 필요한 규칙만 추려 작성(개인 경로·서버 주소 제외)
- DB 없이 되는 테스트 10개 파일을 직접 실행해 확인. 나머지는 DB가 없으면 멈춘 채 기다림
- main 병합·push(문서만 변경, 재배포 없음)
