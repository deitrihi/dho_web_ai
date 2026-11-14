# 플랜 — 위키·임베딩을 정제 데이터로 다시 만들기

## 왜
웹앱·검색·역링크·챗봇 도구는 정제 데이터로 바뀌었는데, 위키 페이지(build_wikijs_pages.py)와 챗봇 시맨틱 검색의
벡터(item_embeddings, wiki_chunks)는 아직 크롤링 원본(raw_attrs/raw_tables, items_search)에서 만든다.
2026-11-15 사용자: "정제 데이터를 기준으로 위키의 데이터를 다시 만들고 싶다" → 비용 추정(약 0.72달러) 후 "진행해줘".

## 무엇을
1. 위키 페이지: 항목 마크다운을 웹앱 상세와 같은 정제 배치로 — 비교 화면이 쓰는 `dho_webapp.refined_compare_parts`
   (정제 배치를 원본 형식 속성·표 + 링크로 바꾼 것)를 그대로 받아 기존 마크다운 변환에 넣는다. 정제가 없으면 원본 그대로.
   사용자가 위키에 쓴 마커(<!-- dho:user-content -->) 아래 내용은 지금처럼 보존.
2. 아이템 임베딩: build_embeddings.py가 refined.search(정제 검색 글자)를 읽게(없으면 items_search). 증분이라 글자가 바뀐 항목만.
3. 위키 청크: 코드 변경 없음 — 페이지가 바뀌면 build_wiki_chunks.py가 바뀐 페이지만 다시 청킹·임베딩.

## 순서
로컬에서 마크다운 확인(쓰기 없이) → 테스트·커밋 → NAS 배포 → NAS에서 한 카테고리로 시간 재기 →
전체 페이지 갱신 → build_embeddings → build_wiki_chunks → 챗봇 시맨틱 검색 확인.

## 비용·시간
임베딩 약 3,600만 토큰 ≈ 0.72달러(text-embedding-3-small, 100만 토큰당 0.02달러 기준). 위키 쓰기는 직렬이라 수 시간 예상(실측 예정).
