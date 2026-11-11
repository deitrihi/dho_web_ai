# GA4 사용자 이벤트

## 2026-11-11

### 요청
- 공개 페이지에서 비교 아이템·생산 담기 레시피·공유하기 횟수를 GA로 남기기

### 결정
- `compare_add`, `produce_add`, `share` 이벤트. 담을 때만, gtag 있을 때만(plan-ga4-events.md)

### 행동
- `item.html` 담기 버튼 data 속성, `compare.js`·`produce_cart.js`·`share.js` 이벤트, `test_public.py` 확인 추가. 테스트 125개 통과

### 미해결
- GA4 실시간 확인, 맞춤 측정기준 등록(item_name, item_category, item_key, recipe_name, recipe_id)

### 배포 (2026-11-11)
- `./deploy.sh webapp` 완료. 운영 `/static/*.js`에 이벤트 코드, `/public/recipe/9426` 담기 버튼에 data-name·data-category-label, gtag 확인
