# 교역품 매각 단가 수집 앱

대항해시대 온라인 교역소의 "교역품 매각" 화면을 캡처해 품목별 **100% 시세 매각 단가**를 계산하고,
고른 항구와 함께 웹앱 API(`/api/sell-prices`)로 저장한다. 저장 위치는 `trade_sell_prices` 테이블
(항구·문화권·교역품별 1행, 같은 항구·품목은 최신 값으로 덮어씀).

## 설치 (Windows, 한 번)
```
python -m pip install -r sell_price_app/requirements.txt
```
Windows 설정 > 언어에 한국어가 있어야 한다(내장 OCR이 한국어 팩을 쓴다).

## 실행
```
python sell_price_app/app.py
```
- API 주소·토큰은 저장소 `.env`의 `WEBAPP_PUBLIC_URL`·`ADMIN_TOKEN`을 쓴다.
  다른 서버로 보내려면 환경변수 `SELL_PRICE_API_URL`·`SELL_PRICE_API_TOKEN`으로 덮어쓴다.

## 사용 순서
1. 게임에서 교역소 → 교역품 매각 화면을 연다.
2. 앱의 **[입력]** → 게임 창을 앞으로 가져와 캡처하고 품목별 매각가·시세(%)를 읽는다.
3. 표에서 교역품 이름과 숫자를 화면과 대조한다. 한 글자 이름(밀 등)은 OCR이 못 읽으니 목록에서 고른다
   (칸에 글자를 치면 목록이 좁혀진다). 저장하지 않을 행은 체크를 끈다.
4. **매각 항구**를 고르고 **[저장]**. 마지막에 고른 항구는 다음 실행 때 기억한다.

## 인식 방식
- 가격 줄 `722 Đ ( 74%)`을 글자 단위로 나눠 숫자만 읽는다. 숫자 모양은 `digit_templates.json`에 쌓이고,
  처음 보는 숫자는 OCR을 여러 번 돌려 다수결로 정한다. 저장할 때 확인된 숫자로 사전이 늘어나므로
  쓸수록 OCR 없이 정확해진다.
- 100% 단가 = round(매각가 × 100 ÷ 시세%). 시세가 정수로 표시돼 ±0.7% 정도 오차가 있다.
- 인식이 틀리면 마지막 캡처가 `sell_price_app/captures/last.png`에 남는다.

## 테스트
```
cd sell_price_app && python -m unittest test_extract
```
