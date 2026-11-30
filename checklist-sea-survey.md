# 체크리스트 — 해역조사 데이터(sea_survey)
- [x] 폴더 `항로_해역_데이터/` → `sea_survey/`, PNG .gitignore, 문서 안 경로 확인
- [x] `build_sea_survey.py` — links.csv → refined.sea_survey 적재, 125개 해역 연결 확인
- [x] `build_refined_all.py` 마지막 단계에 추가
- [x] 웹앱 `refined_detail` 해역조사 지도·표 데이터, `item.html` 표시
- [x] 테스트 `test_sea_survey.py`(적재 연결·이음매 링크·상세 페이지 렌더링), 전체 테스트 통과
- [x] 로컬 화면 확인(이음매 해역 포함)
- [x] Dockerfile COPY 추가
- [x] 커밋
- [ ] NAS 배포 + 첫 적재 + 실사이트 확인 (사용자 확인 후)
