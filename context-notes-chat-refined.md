# 컨텍스트 노트 — 챗봇 정제 전환

- 2026-11-14 사용자: "NAS에 배포하고, 챗봇 정제 전환도 시작해줘". 검색·역링크 정제 전환은 NAS 배포 완료(검색 33,663 / 역링크 531,491).
- 범위: 도구가 읽는 자리만 바꾼다. 임베딩·위키 청크는 원본 그대로(재생성 비용 — 사용자 결정 필요).
- 정제 테이블 확인은 `refinedOn()`(1분 캐시) — refined.search/backlinks/item_acquisitions/npc_sales가 다 있을 때만 정제 경로.
- get_item_detail: 정제 행을 `compact()`로 — 참조는 items_core 이름(링크 글자 아님), 시대는 '15세기 4·5기', 빈 값·false는 뺌.
  획득_방법 = {획득처(item_acquisitions), 판매(npc_sales: 판매자·도시·가격·교환 대가·구매 조건·시대)}. 판매가 있으면 획득처의 '판매NPC' 줄은 겹쳐서 뺌.
  판매NPC·도시는 자기 '판매 품목'도(200행 상한). 예: 해양조합 등록증 15,429자(원본 rows_json 그대로) → 5,408자(퀘스트·목적지 이름).
- 이름 찾기 순서: 정제 검색 글자는 표 내용까지 담아 '해양조합 등록증'으로 찾으면 보물상자가 먼저 나왔다 →
  이름 일치 > 이름 포함 > word_similarity. 2글자 키워드(items_core 경로)도 이름 일치 > 짧은 이름('후추'가 맨 뒤였음).
- get_backlinks: refined.backlinks로 바꾸기만 — 라벨이 원본과 같아(원본 링크 유지 규칙) 수량 찾기(raw_tables)가 그대로 된다.
- find_sellers_by_area: refined.city의 해역·지역·문화권 참조 이름으로 도시를 찾고, refined.npc_sales의 '소속 도시'로 판매 품목
  (예전엔 판매NPC '장소' 글자 앞부분으로 도시를 추정). 결과 칸 이름은 영어 그대로 + currency·exchange_cost·purchase_condition.
- find_tables는 'refined.<이름>'을 먼저, get_table_schema는 'refined.x'를 받는다. run_sql은 그대로(같은 DB라 refined.* 조회 가능).
  프롬프트: 정제 테이블 우선, 참조 칸은 정수/jsonb → items_core 조인, 교역소 유무는 npc_sales '교역품 상인'.
- 챗봇 DB 계정은 웹앱과 같은 POSTGRES_USER라 refined 권한 추가 필요 없음.
- 안 바꾼 것: 임베딩(item_embeddings)·위키 청크(원본에서 생성, 재생성 비용), 원본 파생 테이블(폴백용으로 유지).
- 2026-11-14 NAS 배포(`./deploy.sh chat`). 챗봇 API는 webapp 로그인 쿠키가 필요해 실제 대화는 사용자 확인으로 남김 — 대신 SSH 터널 없이 NAS Postgres(5434)로 도구 함수를 직접 돌려 확인(고고학 역링크 퀘스트 1,162 등).
