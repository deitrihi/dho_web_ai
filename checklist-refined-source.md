# 체크리스트 — 정제 데이터를 원본으로 (크롤링 + 사용자 수정 덮어쓰기)

- [x] `refined.overrides` 테이블 + 재적재 시 덮어쓰기(`refined_db`)
- [x] `build_refined_all.py` (6개 그룹 전체 재적재)
- [x] 파이프라인에 정제 재적재 단계 추가
- [x] `refined_edit.py` 값 ↔ 글자 변환 + 왕복 테스트(전 카테고리 표본: 글자로 바꿨다 되돌려도 같은 값)
- [x] 정제 수정 화면(속성 + 표 + 채집 구분), 저장 → overrides + 정제 행 즉시 반영, 오류 시 칸별 안내
- [x] 원본 수정은 `?raw=1`, 상세의 '수정됨' 표시
- [x] 재적재 후에도 사용자 수정이 남는지 확인
- [x] 테스트 137개 통과(왕복·수정 흐름 포함), 로컬 수정 화면 확인, 문서·로그·커밋
- [x] Dockerfile에 정제 모듈·재적재 스크립트 추가(NAS 배포 대비)
- [ ] 사용자 화면 확인
- [x] NAS 반영: `./deploy.sh webapp` + NAS에서 `docker exec dho-webapp python build_refined_all.py`(2026-11-14, 파싱 실패 0, 운영 화면·로그 확인)

## 검색·역링크 정제 전환 (2026-11-14 이어서)

- [x] `refined_index.py`: 정제 값으로 검색 글자(`refined.search`)·역링크(`refined.backlinks`) 만들기
- [x] 정제 재적재(`build_refined_all.py`) 끝에 전체 생성(약 22초), 정제 수정 저장 때 그 항목만 갱신
- [x] 웹앱 검색·상세 역링크가 정제 테이블을 읽게(없거나 공개 페이지면 원본 테이블), Dockerfile COPY 추가
- [x] 원본 대비 비교(검색 결과 수·역링크 쌍 차이) 기록
- [x] 테스트 140개 통과(수정 → 검색·역링크 반영 추가), 문서·로그·커밋
- [x] NAS 반영: `./deploy.sh webapp` + NAS에서 `build_refined_all.py`(검색 33,663 / 역링크 531,491, 운영 화면·로그 확인)
- [x] 챗봇 정제 전환(checklist-chat-refined.md, NAS 배포 완료)
- [-] 새 항목 추가를 정제 칸 기준으로 — 2026-11-14 사용자 결정으로 진행 안 함(원본 양식 + 재적재 유지)
