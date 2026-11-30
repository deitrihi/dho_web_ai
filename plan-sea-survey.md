# 플랜 — 해역조사 데이터(sea_survey) DB 테이블 + 해역 상세 지도

## 목표
- 해역조사 데이터(해역 125개마다 조사 경로 1개: 시작점 + 경유점)를 DB 테이블 `refined.sea_survey`로 적재하고,
  웹앱 해역 상세 페이지에 조사 경로 지도와 좌표 표를 보여준다.

## 결정 (사용자)
- 이름: 해역조사 = Sea Area Survey → 식별자 `sea_survey`.
- 범위: 테이블 + 적재 + 해역 상세 지도(전체 지도 페이지·API·챗봇은 범위 밖).
- 폴더: `항로_해역_데이터/` → `sea_survey/`, 확인용 PNG 2개(11MB)는 .gitignore로 로컬에만.

## 방법
- 테이블 `refined.sea_survey` — 점 1개 = 행 1개.
  `"해역"`(refined.sea item_id) · `"순서"`(0 = 시작점) · `"종류"`(시작/경유) · `"앞 순서"`(선으로 이어진 앞 점) ·
  `"X"`, `"Y"`(게임 좌표, 정수) · `"링크 번호"`(원본 데이터 link_id, 추적용). PK ("해역", "순서").
- 적재 `build_sea_survey.py` — `sea_survey/links.csv`를 읽어 해역 이름(공백 무시)으로 refined.sea item_id에 연결,
  못 찾는 이름이 있으면 실패. 테이블을 지우고 다시 만든다(외부 데이터라 언제든 재생성 가능).
  `build_refined_all.py` 마지막에도 불러 NAS 파이프라인에서 refined.sea 재적재 뒤 항상 다시 맞춘다.
- 웹앱: `refined_detail`에서 category == "sea"면 조사 점을 읽어 `_map_frame`으로 지도(viewBox·배경 타일·선·점)를 만든다.
  가로 순환은 시작점 기준으로 점마다 ±4096px 가까운 쪽으로 옮긴다. `item.html` 정제 섹션에 작은 SVG 지도 + 좌표 표.
- 배포: Dockerfile에 `build_sea_survey.py`, `sea_survey/links.csv` 추가. NAS 첫 적재는 컨테이너에서 단독 스크립트 실행
  (dho_webapp import 안 함).

## 범위 밖
- 해역조사 전체 지도 페이지, API 응답, 챗봇 질의, 지도 확대/이동.
