# 항목 비교 페이지 체크리스트

- [x] `compare.py` — 비교 행 생성 순수 함수
- [x] `test_compare.py` — 단위 테스트 (펼침/여러 행 표/누락 값/최대값/순서)
- [x] `dho_webapp.py` — `/compare` 라우트, `/compare/search` JSON
- [x] `templates/compare.html` — 비교 표 + 검색창
- [x] `static/compare.js` — localStorage 목록, 담기 버튼, 네비 카운트
- [x] `templates/base.html` — 네비 "비교" 링크, compare.js 로드
- [x] `templates/item.html` — "비교에 담기" 버튼
- [x] `static/style.css` — 첫 열 고정
- [x] `Dockerfile` — `compare.py` 복사 목록에 추가
- [x] 로컬 실행으로 화면 확인 (선박 3척, 선박+대포 섞기, 모바일 390px)
- [x] 테스트 실행 (23건 통과)
- [x] 커밋
- [x] NAS 배포 (`./deploy.sh webapp`, 실사이트 Playwright 확인)

## 선박 스킬 행 맞춤 (2026-12-10)
- [x] 시안을 사용자에게 보여주고 확인
- [x] `compare.py`, `templates/compare.html` 반영, API 문서 설명
- [x] 테스트 258건 통과, 선박 3척 PC·모바일 화면 확인
- [x] NAS 배포(2026-12-10), 실사이트 표·로그 확인
