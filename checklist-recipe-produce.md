# Checklist — 레시피 "생산" 페이지

- [x] `templates/item.html` 레시피 헤더에 "생산" 버튼
- [x] `dho_webapp.py` 재료 재귀 전개(`build_produce_tree`) + 구매 목록 집계
- [x] `dho_webapp.py` 구입처 조회 + 도시 좌표 + 동선 탐욕법
- [x] `/recipe/<id>/produce` 라우트 + `templates/produce.html`
- [x] 로컬 SQLite로 recipe/28375(기능성 돛줄) 렌더링 검증 — 로프 전개/구매 전환, 동선
- [x] 전체 레시피 일괄 실행해 예외 없는지 확인 (3,045건 × 2 입력, 실패 0)
- [x] `python -m py_compile dho_webapp.py`
- [x] CHANGELOG.md `[미커밋]` 항목
- [x] 커밋 (d3e3ed0)
- [x] NAS 배포 + 실사이트 확인 — 28375 시나리오 3종 로컬과 동일, 1128936/10618/11003 200

## 추가 — 이미 있는 재료 제외 체크박스
- [x] `build_produce_tree`/`collect_purchases`에 skip 반영, 라우트에서 `skip` 파라미터 읽기
- [x] `produce.html` 재료 표 첫 열 체크박스 + hidden skip 토글, 제외 행 표시
- [x] 로컬 서버 + Playwright 검증, 전체 레시피 렌더링 실패 0
- [x] 커밋(ce4a6c3) + NAS 배포 + 실사이트 확인 — 철재/로프 해제·재체크 결과 로컬과 동일, JS 오류 없음

## 추가 — NPC 생산 장소를 동선에 포함
- [x] `load_produce_recipe`에 "NPC" 표(생산 NPC) 파싱, 헤더 3종 처리
- [x] `collect_productions` + `plan_route`에 생산 정류지(하위 재료부터, 가까운 NPC)
- [x] `get_place_coords` — 내륙 도시 입구 좌표, 개인 농장 해역 좌표
- [x] 레시피 책 목록은 레시피 책 생산만
- [x] 로컬 검증(28375/9440/10776, 전체 3,045건 실패 0), 스크린샷
- [x] 커밋(11e5fbb)
- [x] NAS 배포 + 실사이트 확인 — 28375(기본/길드)·9440·10776 동선 로컬과 동일

## 추가 — 도착 도시 + 출발/도착 저장
- [x] `plan_route` 도착 도시(마지막 생산 장소 선택 + 도착 정류지)
- [x] 라우트 쿠키 읽기/저장/삭제, `produce.html` 도착 도시 select + 도착 배지
- [x] 로컬 서버 + Playwright 검증, 전체 레시피 실패 0
- [x] 커밋(e0357fc)
- [x] NAS 배포 + 실사이트 확인 — 28375 리스본→암스테르담 3,187, 9440 쿠키 복원, 해제 시 쿠키 삭제

## 추가 — 보유량 컬럼
- [x] `build_produce_tree` 보유량 차감(need), 중간재/구매를 need 기준으로
- [x] 라우트 `have_` 파라미터, 숨은 하위 재료 보유량 유지
- [x] `produce.html` 보유량 입력/부족분 컬럼
- [x] 로컬 서버 + Playwright 검증, 전체 레시피 실패 0
- [x] 커밋(ff0b7c0)
- [x] NAS 배포 + 실사이트 확인 — 28375 2회 로프 보유 1 → 황마 30, 철재 보유 50 → 구매·동선 제외

## 변경 — 경유지 최소화
- [x] `plan_route` 재작성 — 그룹 set cover 최소 조합 + 순서/도시 탐색, (정류지 수, 거리) 비교, 예전 탐욕법도 후보
- [x] 예전 방식과 전수 비교(정류지·거리 모두 나빠지는 경우 0), 계산 시간 최대 0.05초
- [x] 전체 레시피 렌더링 실패 0
- [x] 커밋(43a58f5)
- [x] NAS 배포 + 실사이트 확인

## 추가 — 창고 슬롯
- [x] `plan_storage_slots()` + `slot1~4` 파라미터
- [x] `produce.html` 창고 수량 4칸(입력 시 제작 횟수 최대로) + 창고 적재 표
- [x] 로컬 Playwright 검증(계획 섹션과 같은 숫자), 전체 레시피 실패 0
- [x] 커밋(dc0091d)
- [x] NAS 배포 + 실사이트 확인 (경유지 최소화와 함께)

## 수정 — 창고에는 교역품만
- [x] `is_storage_material()` + `plan_storage_slots()`/슬롯 자동 채움을 교역품만으로, 제외 재료 안내
- [x] 로컬 Playwright 검증, 전체 레시피 실패 0
- [x] 커밋(90e9ea3)
- [x] NAS 배포 + 실사이트 확인 (경유지 최소화·창고 슬롯과 함께)

## 변경 — 창고 적재를 구매할 교역품 기준으로
- [x] `storage_goods`/`find_max_storage_crafts`/`plan_storage_slots` 재작성(구매 목록 교역품, 최대 횟수 탐색)
- [x] 재료별 조회 cache, 슬롯 입력 시 `fill=1`로 서버가 최대 횟수 채움
- [x] 슬롯 적재량 내림 + 남은 낱개 배분(용량 초과 0)
- [x] 로컬 검증(28309 120회 등), 전체 레시피 × 슬롯 3가지 용량 검사, 렌더링 실패 0
- [x] 커밋(bd7a29c)
- [x] NAS 배포 + 실사이트 확인 — 28309 300회 → 최대 120회·180회분 초과 안내, fill 120·슬롯 60/60, 로프 100 보유 → 180, 1128936 12회·4/4/2/2
