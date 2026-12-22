# 클라우드 개발 환경

## 2026-12-22

### 요청
- GitHub 최신 코드로 클라우드 개발 환경 구축. 실제 DB 없이 가상 데이터로 테스트

### 행동
- `dev/setup_cloud.sh`, `dev/fake_data.py`, `dev/shot.js` 추가, `CLAUDE.md` 테스트 절에 안내 추가
- 설치 폴더와 `node_modules`를 지우고 다시 실행해 확인: 선박 테스트 13개 통과, `/ship-build/new`와 `/ship` 화면 200, 챗봇 lint·build 통과

### 결정과 이유
- 작업마다 컨테이너가 새로 만들어져 저장소에 설치 스크립트를 둔다. 나머지 이유는 `context-notes-cloud-dev.md`

### 미해결
- 도시, 퀘스트 등 다른 기능의 가상 데이터는 없음(해당 테스트 10개 파일 실패)
- 챗봇의 실제 답변은 API 키가 없어 확인하지 못함
