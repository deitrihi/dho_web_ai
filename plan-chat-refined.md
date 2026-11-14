# 플랜 — 챗봇을 정제 데이터로 전환

## 왜
웹앱은 정제 데이터(refined 스키마)가 원본이 됐는데(plan-refined-source.md) 챗봇(chat/)은 아직 원본 파생 테이블
(items_search, 카테고리 전용 테이블, item_acquisition_*, item_backlinks, city/sellerNpc)을 읽는다.
웹앱에서 고친 값이 챗봇 답에 안 나오고, 원본의 중구난방 값(쉼표 숫자, 툴팁 '?', 링크 글자 이름) 때문에 답이 틀린다.

## 무엇을
챗봇 도구가 읽는 자리만 정제 테이블로 바꾼다(도구 이름·입력·역할은 그대로, 2단계 모델 구조 그대로).

| 도구 | 지금 | 바꾼 뒤 |
|---|---|---|
| 이름 찾기(search_items, get_item_detail·get_backlinks 내부) | items_search | refined.search |
| get_item_detail 상세 | public."<카테고리>" | refined."<카테고리>"(참조는 이름으로) |
| get_item_detail 획득_방법 | item_acquisition_* 등 | refined.item_acquisitions + npc_sales(판매) + city_trade_sales(교역소) |
| get_backlinks | item_backlinks | refined.backlinks(수량은 원본 표에서 그대로) |
| find_sellers_by_area | city, sellerNpc, sellerNpc__판매 아이템 | refined.city(해역·지역·문화권 참조) + refined.npc_sales |
| find_tables / get_table_schema / run_sql | public 테이블 | refined 테이블도 보이게(정제 우선 안내) |

정제 테이블이 없으면(적재 전) 지금처럼 원본 테이블을 쓴다.

## 안 하는 것
- 임베딩(item_embeddings)·위키 청크 — 원본에서 만든 그대로(다시 만들면 API 비용, 따로 결정).
- 원본 파생 테이블 삭제.

## 확인
- 도구 함수를 로컬 DB로 직접 호출해 전/후 결과 비교(대표 질문: 해양조합 등록증 획득처, 고고학 역링크, 브리튼 섬 기호품 판매처).
- `npm run build`(타입 검사), NAS 배포 후 실제 질문 몇 개.
