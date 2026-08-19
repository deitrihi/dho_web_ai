# Plan — 링크로 항목 등록

## 배경

원본 사이트(dho-archive.vercel.app)에 새 항목이 추가되면 우리 DB엔 반영이 안 된다.
전체 재크롤링(`scraper.py` → `build_structured_db.py` → `migrate_to_postgres.py`)은
비용이 커서(수 시간) 새 항목 몇 개 때문에 돌리기엔 과함. 수정 감지(기존 항목의 내용이
바뀌는 경우)는 이번 범위에서 제외 — 추가만 처리한다.

## 목표

webapp에 "링크로 등록" 기능을 추가한다. 사용자가 원본 사이트 상세 페이지 URL
(예: `https://dho-archive.vercel.app/db/ship/4054153`)을 입력하면:
1. URL에서 category/item_id를 파싱
2. 이미 등록된 항목이면 그대로 상세 페이지로 안내 (덮어쓰지 않음 — 수정은 범위 밖)
3. 원본 상세 페이지를 그 자리에서 fetch
4. `build_structured_db.py`의 기존 파싱 로직(`extract_detail`)을 재사용해 title/description/attrs/tables 추출
5. `items_core`/`raw_attrs`/`raw_tables`에 저장 (기존 `_save_item` 재사용/확장)
6. `rebuild_derived_tables()`로 파생 테이블(backlinks/acquisition/materialize_*/search_index) 갱신
7. 새로 등록된 항목 상세 페이지로 리다이렉트

## 설계 결정

- **파싱 로직 재사용**: `build_structured_db.extract_detail()`은 순수 함수(HTML 문자열 →
  dict)라 sqlite 캐시와 무관하게 그대로 import해서 쓸 수 있다. 별도 모듈 추출 없이
  `import build_structured_db`로 재사용 — 로직 중복 방지.
- **item_id**: 수동 추가(`item_new`)와 달리 이건 원본에 실존하는 항목이므로 원본
  URL의 실제 item_id를 그대로 쓴다 (`NEW_ITEM_ID_BASE` 합성 ID 체계는 안 씀).
- **이미 존재하는 항목 처리**: `_save_item`은 `ON CONFLICT DO UPDATE`라 그대로 두면
  재등록 시 덮어써진다. 이번 범위는 "추가만"이므로, 이미 `items_core`에 있으면 fetch
  자체를 안 하고 안내만 하고 끝낸다 — 수정 트래킹과 경계를 명확히 분리.
- **`_save_item` 확장**: 기존 호출부(수동 폼 입력, `item_new`/`item_edit`)는 링크/이미지가
  없어 빈 배열을 하드코딩했는데, 링크 등록은 원본 HTML에서 실제 links/images를 뽑아내므로
  `attr.get("links", [])` / `attr.get("images", [])` 형태로 옵션 처리해서 두 경로 모두
  지원 (기존 호출부는 그대로 빈 배열, 새 경로는 실제 값).
- **name/title**: 원본 상세 페이지엔 title(h1)만 있고 목록 페이지의 name(링크 텍스트)은
  없음 — name=title로 채운다. 수동 추가(`item_new`)에서 title 비었을 때 name으로
  채우는 것과 반대 방향이지만 동일한 "하나만 있으면 다른 하나로 채운다" 원칙.
- **카테고리 검증**: 알려진 카테고리(`category_localization`에 존재)인지 확인 후 진행.
- **sqlite 캐시(`dho_cache.sqlite3`) 갱신 안 함**: 서빙 DB는 PostgreSQL이라 당장은
  불필요. 다음 전체 재크롤링 때 원본 사이트에 이미 존재하므로 자연히 다시 잡힌다.

## 영향 범위

- `dho_webapp.py`: `/import` 라우트 추가, `_save_item` 시그니처 확장(links/images 옵션),
  origin fetch 헬퍼 추가
- `templates/item_import.html`: 신규 — URL 입력 폼 + 결과 메시지
- `templates/base.html`: nav bar에 "링크로 등록" 버튼 추가
- `build_structured_db.py`: 변경 없음 (import만)
