# wiki-AI-다듬기-버튼

## 2026-10-31 | Wiki.js 문서 AI 다듬기 기능

### 요청
- Wiki.js에 Markdown으로 쓴 글을 AI가 다듬어 주는 기능
- 확정 사항: 보기 페이지에 수정 버튼처럼 별도 버튼 / 문서 전체 다듬기 + 위키 항목 링크 / DeepSeek 사용

### 행동
- Wiki.js 2.5.314 소스(`gh api`, 태그 `v2.5.314`)로 보기 페이지 구조, JWT 쿠키, 테마 주입, updatePage 동작 확인
- `wiki_refine.py` 신규 — 링크 후보 추출/링크 검증/구역 분리/DeepSeek 호출
- `dho_webapp.py` — `POST /wiki/refine`(CORS, Wiki.js JWT 확인)
- `static/wiki_refine.js` 신규 — 버튼, 비교 모달, 사용자 JWT로 저장
- `install_wiki_refine.py` 신규 — Wiki.js injectBody에 스크립트 태그 설치(멱등)
- `Dockerfile` — wiki_refine.py COPY, gunicorn timeout 200
- `.env.example` — `WEBAPP_PUBLIC_URL`
- `test_wiki_refine.py` 13건 통과, 로컬 Docker + 헤드리스 Chromium으로 전체 흐름 확인

### 결정
- 저장은 webapp(관리자)이 아니라 브라우저에서 사용자 JWT로 → 권한 검사는 Wiki.js, 이력에 실제 사용자
- 링크 경로는 LLM이 추측하지 않고 서버가 DB 이름 매칭으로 후보 제공, 후보 밖 링크는 제거
- 자동 생성 문서(`dho/...`)는 `<!-- dho:user-content -->` 아래만 다듬음
- 저장 시 기존 제목/설명/공개/태그/스크립트를 전부 다시 보냄 (Wiki.js updatePage가 안 보낸 값을 초기화)

### 미해결
- NAS 배포: `WEBAPP_PUBLIC_URL` 설정, webapp 재빌드, `install_wiki_refine.py` 실행, nginx `proxy_read_timeout` 확인

## 2026-10-31 | NAS 배포

### 요청
- `.env` 값 위치 확인, NAS 배포

### 행동
- `.env`가 deploy.sh로 그대로 복사되는 것 확인 → 사용자가 로컬 `.env`에 `WIKIJS_PUBLIC_URL`/`WEBAPP_PUBLIC_URL` 추가
- `./deploy.sh webapp` 2회, 실사이트 위키에 `install_wiki_refine.py` 설치, 실사이트 브라우저 확인
- 자유 문서가 표식 문자열을 오인하는 버그 수정·재배포

### 미해결
- `guides` 문서 문장 반복 버그(`build_wikijs_pages.py` 기존 버그) — 보고만 함

## 2026-10-31 | 다듬기 품질 개선

### 요청
- roofquest(절차형) 문서가 다듬어도 차이가 적음 → 절차형은 따라가기 쉽고 유의점을 놓치지 않는 구조로, 나머지는 다른 가이드, "~한다"체

### 행동
- 지시문을 문서 유형별(절차형/정보 정리형/설명·팁형) 구조로 재작성, 샘플 3종으로 반복 확인하며 조정
- `/wiki/refine` 스트리밍 응답으로 변경(Cloudflare 100초·nginx 60초 대응), NAS 배포, 실사이트 확인

### 결정
- nginx 설정 변경 대신 스트리밍 — Cloudflare 무료 플랜 100초 제한은 nginx로 못 넘김

### 미해결
- 체크리스트 줄 나누기 등 일부 규칙은 실행마다 편차 있음

## 2026-10-31 | 편집기 클립보드 이미지 붙여넣기

### 요청
- 위키 편집기에서 클립보드 이미지 삽입, NAS nginx 주입 방식(A), 문서별 폴더 저장

### 행동
- Wiki.js 소스 확인: 붙여넣기 코드 주석 처리, 관리자 코드 주입은 편집기에 안 나옴
- `static/wiki_paste_image.js` 작성, 로컬 편집기에서 헤드리스 Chromium으로 붙여넣기 전 과정 확인

### 미해결
- NAS webapp 배포(권한 확인에서 거부됨 → 사용자 확인 대기), NAS nginx `sub_filter` 적용(사용자 승인 대기)

## 2026-10-31 | 붙여넣기 NAS 적용

### 행동
- webapp NAS 배포, nginx `nas.conf`에 `/e/` sub_filter 블록 추가(백업 `nas.conf.bak-20261031`, CRLF 유지), `nginx -t` 후 reload
- 실사이트 편집기 HTML 주입 확인, 기존 경로 영향 없음 확인

### 미해결
- 실사이트 실제 붙여넣기는 사용자 확인 필요(테스트 문서 생성이 권한 확인에서 거부됨)
