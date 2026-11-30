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
- NAS 시간 측정: tarotCard 22쪽은 정제 결과가 기존과 같아 '변경없음'(해시 동일), certificate 70쪽 갱신 1분 54초(쪽당 약 1.6초, Wiki.js 쓰기 직렬).
  전체 33,748쪽이면 13~15시간 — 처음 말한 '몇 시간'보다 길다.
- 2026-11-15 00:12 KST NAS 호스트에서 nohup으로 한 줄 실행: build_embeddings → build_wikijs_pages --all → build_wiki_chunks.
  로그 /volume1/docker/dho_dbsql/wiki_refined_rebuild.log(끝나면 ALL_DONE). 도는 동안 webapp을 재배포하면 docker exec가 끊긴다 — 배포 금지.
  웹앱 파이프라인(항목 저장·sync)이 같은 때 위키에 쓰면 겹칠 수 있다(쓰기 재시도 3회, 실패 항목은 다음 실행에서 다시).
- 아이템 임베딩 완료(00:12~00:34 KST, 22분): refined.search 33,663건 중 30,853건 재임베딩, 약 950만 토큰 ≈ 0.19달러(추정 0.16달러보다 약간 많음 — 정제 글자가 원본보다 30% 길다: 1,013만 글자).
- 00:53 KST 다른 세션이 '퀘스트 공략 동선 화면'(8575744)을 배포하며 dho-webapp을 다시 만들어 docker exec로 돌던 위키 갱신이 696쪽에서 끊김(청크 단계는 'container is not running').
  → 00:54 `docker compose run --rm --no-deps -T webapp ...`(별도 일회용 컨테이너)로 다시 시작 — webapp 재배포에 안 끊긴다. 이미 갱신한 쪽은 해시로 건너뜀.
  첫 실행 로그는 wiki_refined_rebuild.1.log로 옮김.
- 2026-11-15 08:15 KST쯤 DB가 멈춤: 위키 스크립트 커넥션이 autocommit=False라 조회만 하고 커밋하지 않아(메인 커넥션은 00:54부터, 스레드 커넥션은 건너뛰기 경로에서)
  items_core 읽기 잠금을 쥔 채 'idle in transaction'. webapp 워커 재기동의 `ALTER TABLE items_core ADD COLUMN IF NOT EXISTS`가 그 뒤에서 기다리고,
  PostgreSQL은 기다리는 ALTER 뒤로 새 조회를 줄 세워 웹앱·챗봇·위키 작업 모두 멈춤(웹앱 무응답, 위키 로그는 06:55 이후 멈춤).
  → 메인·스레드 커넥션 모두 autocommit=True(eeb2b91, 쓰기는 한 문장씩이라 트랜잭션 불필요). 사용자 승인 후 잠금 쥔 커넥션 종료·일회용 컨테이너 정지 → 웹앱 즉시 복구,
  `./deploy.sh webapp` 후 같은 방식으로 재시작(이전 로그는 wiki_refined_rebuild.2.log). 재시작 뒤 idle in transaction 0, 이미 갱신한 쪽은 빠르게 건너뜀.
