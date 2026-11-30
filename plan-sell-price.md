# 교역품 100% 매각 단가 수집 앱 계획

## 목표
게임(대항해시대 온라인) 교역소 "교역품 매각" 화면을 찍어 품목별 100% 시세 매각 단가를 뽑고,
선택한 항구와 함께 웹앱 API로 저장한다. 교역품 DB(원본·정제)와 별개 테이블에 항구별·문화권별로 쌓는다.

## 구성
1. **테이블 `trade_sell_prices`** (웹앱 기동 DDL, 앱 데이터라 재생성 스크립트와 무관)
   - `city_id`(항구 = items_core city), `culture_id`(그 항구의 문화권, 저장 시점에 refined.city에서 채움),
     `goods_id`(items_core tradeGoods), `base_price`(100% 단가), `observed_price`, `observed_percent`,
     `updated_by`, `updated_at`. PK (city_id, goods_id) — 같은 항구·품목은 최신 관측으로 덮어씀.
   - 이름은 저장하지 않고 items_core와 조인(재크롤링 때 item_id 유지).
2. **API** (`Authorization: Bearer <ADMIN_TOKEN>`)
   - `GET /api/sell-prices/meta` — 항구 목록(문화권 포함), 교역품 목록
   - `POST /api/sell-prices` — `{city_id, entries:[{goods_id, price, percent}]}` → 서버가 100% 단가 계산·문화권 채워 upsert
   - `GET /api/sell-prices?city_id=` — 저장된 값 조회(앱에서 확인용)
3. **데스크톱 앱 `sell_price_app/`** (Python tkinter)
   - [입력] → "대항해시대 온라인" 창 찾기(없으면 안내) → 창 앞으로 → 창 영역 캡처
   - Windows 내장 한국어 OCR로 가격 줄(`722 Đ ( 74%)`) 위치를 찾고 행별로 다시 잘라 정확히 읽음
   - 품목명은 OCR 결과를 교역품 목록과 유사도 매칭, 실패(한 글자 이름 등)하면 사용자가 목록에서 선택
   - 확인 표(품목·매각가·%·100% 단가) + 항구 선택 필드(마지막 선택 기억) → [저장]으로 API 전송

## 범위 밖
- 미니맵으로 항구 자동 판별, 여러 관측으로 단가 범위 좁히기, 웹앱 조회 화면 — 필요하면 다음 단계
