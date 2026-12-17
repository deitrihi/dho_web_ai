# 계획 — 기준 시세 계산기 팝업

요청(2026-12-17): 계산기 채널에서 만든 기준 시세 계산기를 왼쪽 메뉴 하단에 넣고, 어디서든 레이어 팝업으로 띄운다.
기준값은 서버별로 저장, 입력값은 우선 브라우저에 저장.

1. `templates/_rate_calc.html` — 떠 있는 창(기준 시세 두 칸 + 서버 선택, 입력 줄, 합계).
2. `static/rate_calc.js` — 원본 계산기 로직(한쪽 칸만 적으면 다른 쪽 환산, 줄 자동 추가, 합계, 되돌리기, 복사) + 창 열기·닫기·끌어 옮기기.
3. `dho_webapp.py` — `GET/POST /rate-calc/bases`: 게임 서버별 기준값을 계정(user_settings)에, 비로그인은 쿠키에.
4. `templates/base.html` — 왼쪽 메뉴 맨 아래 버튼, 창 include, 스크립트. `static/style.css` — 창 스타일.
5. 테스트(`test_user_settings.py`), 미리보기.
