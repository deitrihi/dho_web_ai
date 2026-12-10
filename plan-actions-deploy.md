# 계획 — GitHub Actions 외부 배포

## 목적
PC가 일정하지 않고 프로그램 설치도 어려운 곳에서 claude.ai로 개발하고, 브라우저만으로 NAS에 배포한다.

## 방식
main 병합 → Actions 탭에서 서비스(webapp/chat/sync)를 골라 수동 실행 → GitHub 서버가 Tailscale로 NAS에 SSH 접속 → 소스 전송 → `docker compose up -d --build`

## 범위
- NAS Tailscale 컨테이너(저장소 밖 별도 폴더)
- Actions 전용 SSH 키, GitHub Secrets
- 배포 워크플로(`workflow_dispatch`만, push 자동 배포 없음)
- 집 PC의 `deploy.sh`는 그대로 둔다
