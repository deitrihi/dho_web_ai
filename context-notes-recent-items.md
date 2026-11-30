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
