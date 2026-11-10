# 체크리스트 — 선박 스킬 머리글

- [x] 원인 확인(원본 HTML 머리글 밀림, 732척 전부, 다른 표는 해당 없음)
- [x] 파서 `fix_shifted_headers` + `extract_detail` 적용
- [x] `fix_ship_skill_headers.py`, Dockerfile에 포함
- [x] 로컬 적용(732건) → materialize_generic → `ship__선박 스킬` 열 확인, 화면 확인
- [x] `test_structured_parse.py`, 전체 125개 통과
- [x] 운영 배포·데이터 고침(741건)·materialize_generic·선박 위키 741개 갱신·화면 확인
- [x] 검색 청크(wiki_chunks) 재생성 — Wiki.js `pages.hash`가 내용 해시가 아니라 변경 감지 안 됨
- [x] `build_wiki_chunks.py` 변경 감지를 제목+본문 md5로 변경, 테스트 125개 통과
- [x] 운영 배포 후 build_wiki_chunks 전체 재청킹(33,748페이지, 청크 134,239개), 재실행 시 0건
