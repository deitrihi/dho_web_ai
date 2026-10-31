# Checklist — Wiki.js 문서 AI 다듬기

- [x] `wiki_refine.py`: 링크 후보 추출 함수(이름 2글자 이상, 긴 이름 우선)
- [x] `wiki_refine.py`: 결과 링크 검증 함수(후보에 없는 `/dho/...` 링크는 텍스트로)
- [x] `wiki_refine.py`: DeepSeek 호출 + 사용자 작성 구역(`<!-- dho:user-content -->`) 분리
- [x] `dho_webapp.py`: `POST /wiki/refine` + OPTIONS(CORS, `WIKIJS_PUBLIC_URL` origin만 허용) + JWT 확인
- [x] `static/wiki_refine.js`: 권한 확인 → 버튼 → 원문 조회 → refine 호출 → 비교 모달 → 적용
      (저장 시 제목/설명/공개/태그/스크립트를 전부 다시 보냄 — 안 보내면 Wiki.js가 초기화)
- [x] `install_wiki_refine.py`: `injectBody` 표식 블록 교체(멱등)
- [x] `Dockerfile`: `wiki_refine.py` COPY, gunicorn `--timeout 200`
- [x] `.env.example`: `WEBAPP_PUBLIC_URL` (`DEEPSEEK_*`는 webapp이 이미 `env_file: .env`로 받음)
- [x] `test_wiki_refine.py` 작성 및 통과 (13건)
- [x] `python -m py_compile`, `node --check` 통과
- [x] 로컬 Docker로 실제 흐름 확인 — preflight 204, 비로그인 401, 자동 생성 문서(표식 없음) 400,
      DeepSeek 다듬기+링크 200, 저장 후 제목/설명/공개/CSS/태그 유지, 설치 재실행 시 변경 없음,
      헤드리스 Chromium으로 비로그인 버튼 없음/관리자 버튼 표시/모달 표시/JS 에러 없음
- [x] CHANGELOG.md `[미커밋]` 기록
- [x] 세션 로그(`claude_logs/`, Obsidian) 기록
- [x] NAS 배포 (2026-10-31): `.env`에 `WIKIJS_PUBLIC_URL=https://wiki.deitrihi.dev`, `WEBAPP_PUBLIC_URL=https://dho.deitrihi.dev` 추가 → `./deploy.sh webapp` → 로컬 PC에서 실사이트 위키로 `install_wiki_refine.py` 실행 → 헤드리스 Chromium으로 실사이트 `/ko/guides` 버튼·모달 확인(저장은 안 함). 원래 항목: `.env`에 `WEBAPP_PUBLIC_URL`(실제 도메인), `DEEPSEEK_*` 확인 → webapp 재빌드 →
      `install_wiki_refine.py` 실행 → nginx `proxy_read_timeout`이 60초 기본값이면 긴 문서에서
      504 날 수 있으니 확인 → 실사이트 버튼 확인
