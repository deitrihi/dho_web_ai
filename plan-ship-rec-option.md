# 계획 — 선박 빌드 재료 추천 옵션(기본·일반·커스텀)

요청(2026-12-17): 자동 강화 추천 토글 옆에 재료 추천 드롭다운. "기본" = 지금 로직(기본 강화 + 2번째 줄부터 줄마다 캐시 1개),
"일반" = 캐시 재료 없이 일반 재료만, "커스텀" = 기본·일반에서 재료를 직접 바꾸면 저절로 바뀜.

1. `static/ship_enh_recommend.js`에 `cashRule` 인자(false면 캐시 줄 없음).
2. `templates/ship_build.html` — 드롭다운, 일반이면 캐시 재료를 후보에서 빼고 cashRule false, 재료를 직접 고르면 커스텀,
   기본·일반을 다시 고르면 직접 넣은 재료도 추천 칸으로 되돌림, 저장·복원(`rec_option`, `rec_rule`).
3. `test_ship_enh_recommend.py`에 cashRule false 테스트.
4. 샘플 데이터 미리보기.
