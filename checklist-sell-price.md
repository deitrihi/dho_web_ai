# 교역품 100% 매각 단가 수집 앱 체크리스트

- [x] Windows OCR 한국어 인식 시험(첨부 매각 화면) — 가격·퍼센트 OK, 한 글자 품목명 실패
- [x] `trade_sell_prices` 테이블 DDL (dho_webapp.py 기동 블록)
- [x] API: meta / 저장(upsert) / 조회 — 커밋 305cebd
- [x] API 테스트 `test_sell_prices.py` + 전체 테스트(182개 통과)
- [x] 앱: OCR·행 추출 모듈(`sell_price_app/extract.py`) + 표본 이미지로 검증(`test_extract.py` 4개 통과)
- [x] 앱: 창 찾기·캡처, tkinter 화면(확인 표·항구 선택·저장) — 로컬 웹앱(5051)으로 목록 로드·저장 확인
- [ ] 실제 게임 창으로 캡처 시험 (사용자)
- [x] 조회 화면 `/sell-prices`(항구·문화권·교역품 거르기, 사이드바 링크) + 테스트
- [x] 커밋, 세션 로그·CHANGELOG
- [x] NAS 배포 — `./deploy.sh webapp`(2026-11-16), 테이블 생성·API 200/토큰 없으면 403·공개 주소로 목록 로드 확인
