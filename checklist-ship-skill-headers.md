# 체크리스트 — 선박 스킬 머리글

- [x] 원인 확인(원본 HTML 머리글 밀림, 732척 전부, 다른 표는 해당 없음)
- [x] 파서 `fix_shifted_headers` + `extract_detail` 적용
- [x] `fix_ship_skill_headers.py`, Dockerfile에 포함
- [x] 로컬 적용(732건) → materialize_generic → `ship__선박 스킬` 열 확인, 화면 확인
- [x] `test_structured_parse.py`, 전체 125개 통과
- [ ] 운영 배포·데이터 고침·파생 재생성 (사용자 확인 후)
