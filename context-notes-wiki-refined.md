# 컨텍스트 노트 — 위키·임베딩 정제 재생성

- 2026-11-15 비용 추정(NAS 데이터): wiki_chunks 134,239행 ≈ 2,790만 토큰(0.751 토큰/글자, tiktoken 표본), item_embeddings 33,663행 ≈ 800만 토큰 → 약 0.72달러.
  위키 페이지 생성 자체는 Wiki.js API라 무료. 사용자 "진행해줘".
- 위키 마크다운은 새로 배치 규칙을 짜지 않고 비교 화면용 `refined_compare_parts`(상세와 같은 refined_display 배치 → 속성·표 + 링크)를 재사용.
  판매 표는 비교와 같이 원본 표 그대로(내용 같음).
- 버그: dho_webapp을 import하면 import 때 자체 커넥션으로 CREATE TABLE IF NOT EXISTS를 돌린다 — 호출 쪽 트랜잭션이 items_core를 읽고 있으면
  서로 기다려 멈춤(로컬 시험에서 3분 무응답). build_wikijs_pages.py 맨 위(커넥션 열기 전)에서 import하도록 고침(스레드 간 지연 import 경합도 없어짐).
- 로컬 시험: 70개 카테고리 × 5항목 350쪽 오류 0, 전부 정제 경로, 쪽당 0.02~0.07초, 평균 981자(지금 위키 청크 평균과 비슷 → 비용 추정 유지).
- 원본 속성의 이미지는 비교용 refined_compare_parts가 빠뜨리고 있어 raw 속성에 images를 같이 넘기도록(비교 화면엔 영향 없음).
- 테스트 141개 통과(정제 수정 → 위키 마크다운 반영 추가).
