# 계획 — 원본 사이트 크롤링 기능 제거

## 목표
원본 사이트(dho-archive.vercel.app)가 닫혀 쓸 수 없게 된 기능을 지운다(사용자 요청, 2026-12-24).

## 지우는 것
- 크롤러와 숨은 탭 수집, 백필 스크립트
- 주 2회 동기화(sync 서비스)와 그 전용 webapp 주소
- 링크로 등록(`/import`) 화면과 메뉴 버튼, 이 화면만 쓰던 Playwright

## 남기는 것
- 이미 모은 데이터, 웹에서 등록하거나 고친 데이터
- `build_structured_db.py`, `build_category_localization.py`, `migrate_to_postgres.py`: 원본 사이트에 접속하지 않고 받아 둔 HTML로 DB를 다시 만든다.
- `ADMIN_TOKEN`: 판매 시세 프로그램이 쓴다.
