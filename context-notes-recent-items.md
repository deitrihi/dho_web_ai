# Context Notes — 홈 화면 최근 업데이트 문서

## 결정: `updated_at IS NOT NULL` 항목만 포함
`items_core.updated_at`은 원본 크롤링 데이터엔 없고 웹앱에서 등록/수정한
항목에만 채워진다(`dho_webapp.py`의 `category_list` 주석 참고). 따라서 이
컬럼이 NULL인 원본 항목을 "최근"으로 잘못 노출하지 않도록 `IS NOT NULL`
필터를 그대로 재사용했다. 결과적으로 웹앱에서 손댄 적 없는 카테고리는 최근
업데이트 목록에 전혀 나타나지 않을 수 있음 — 의도된 동작.

## 결정: 섹션 자체를 조건부로 숨김
`recent_items`가 비어 있으면(아직 아무 항목도 웹앱에서 수정된 적 없는 경우)
빈 카드가 뜨는 걸 막기 위해 `{% if recent_items %}`로 섹션을 감쌌다.

## 재사용한 기존 패턴
- `get_category_label`/`get_group_title`처럼 `category_localization` LEFT
  JOIN으로 라벨을 가져오는 방식을 그대로 따름.
- `category.html`의 `it['name'] or it['title'] or it['item_id']` 표시
  fallback 순서를 동일하게 적용.
- `url_for('item_detail', category=..., item_id=...)` 링크 패턴 재사용.

## 미해결 / 확인 필요
- 로컬에 Docker/Postgres가 떠 있지 않아 실제 브라우저 렌더링 확인은 못 했다
  (`python -m py_compile` + Jinja 템플릿 파싱만 확인). 배포 후 첫 화면에서
  최근 업데이트 카드가 의도대로 보이는지 눈으로 한 번 확인 필요.

## 2026-12-24 결정: 원본 수정 시각을 따로 둔다
`updated_at`은 상세 화면의 "원본이 정제 적재 이후에 수정됐습니다" 안내에도 쓰였다. 정제 수정에서 이 시각만 남기면
값이 최신인데도 안내가 뜬다(HTML 붙여넣기로 새로 등록한 항목은 이미 잘못 떴다). 그래서 원본 직접 수정(`_save_item`)만
`raw_updated_at`을 남기고 안내는 이것으로 판단한다. 배포 전에 원본을 고치고 정제 재적재가 실패한 항목은 안내가 사라진다.

## 2026-12-24 결정: 그대로 저장하면 기록하지 않는다
수정 화면을 열어 그대로 저장한 항목이 맨 위로 올라오지 않게, 칸·이름·설명·채집 구분·되돌리기·붙여넣기가 있을 때만 남긴다.

## 배포 전에 수정한 항목 채우기(선택)
`refined.overrides`에 칸별 수정 시각이 있어 한 번 실행하면 된다. 붙여넣기로만 바뀐 항목과 이름·설명만 고친 항목은 기록이 없어 채울 수 없다.

```sql
UPDATE items_core ic SET updated_at = o.edited_at
FROM (SELECT category, item_id, max(updated_at) AS edited_at FROM refined.overrides GROUP BY category, item_id) o
WHERE ic.category = o.category AND ic.item_id = o.item_id AND (ic.updated_at IS NULL OR ic.updated_at < o.edited_at);
```
