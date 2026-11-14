# 체크리스트 — 위키·임베딩 정제 재생성

- [x] build_wikijs_pages.py: 정제 배치(refined_compare_parts)로 마크다운, 정제 없으면 원본
- [x] build_embeddings.py: refined.search 읽기(없으면 items_search)
- [x] 로컬에서 대표 항목 마크다운 확인(쓰기 없이)
- [x] 테스트·문서·커밋
- [x] NAS 배포(webapp 이미지)
- [x] NAS: 한 카테고리로 시간 측정(certificate 70쪽 1분 54초 ≈ 쪽당 1.6초 → 전체 13~15시간)
- [ ] NAS: 전체 위키 페이지 갱신(00:12 시작 → 00:53 재배포로 696쪽에서 끊김 → 00:54 일회용 컨테이너로 재시작, → 08:15 열린 트랜잭션 잠금으로 DB 멈춤, autocommit 수정·재배포 후 재시작, 로그 /volume1/docker/dho_dbsql/wiki_refined_rebuild.log)
- [x] NAS: build_embeddings(30,853건, 약 950만 토큰 ≈ 0.19달러)
- [ ] NAS: build_wiki_chunks (실제 토큰·비용 기록)
- [ ] 챗봇 시맨틱 검색 결과 확인
