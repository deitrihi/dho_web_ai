# CHANGELOG

## 2027-01-01 | 901c0f9

- `templates/_rate_calc.html`, `static/rate_calc.js`, `static/style.css` — 시세 계산기를 좁은 화면에서 모달로 열어 닫기 버튼이 보이고 바깥을 눌러 닫히게 수정
- `context-notes-rate-calc.md`, `checklist-rate-calc.md`, `claude_logs/기준-시세-계산기-팝업.md` — 작업 기록

## 2026-12-30 | 617248a

- `dho_webapp.py`, `templates/exp_calc.html` — 레벨업 계산의 이벤트·타롯 목록에도 배율 표시
- `claude_logs/경험치표.md` — 작업 기록

## 2026-12-30 | 837d0a3

- `dho_webapp.py`, `templates/exp_calc.html` — 레벨업 계산의 펜던트 목록에 추가 경험치 % 표시
- `claude_logs/경험치표.md` — 작업 기록

## 2026-12-30 | b739a43

- `static/exp_calc.js`, `templates/exp_calc.html`, `test_exp_calc.py` — 레벨업 계산에 목표 레벨까지의 보고 횟수와 척수 계획 추가
- `context-notes-exp-calc.md`, `checklist-exp-calc.md`, `claude_logs/경험치표.md` — 작업 기록

## 2026-12-30 | db464d5

- `test_exp_calc.py`, `context-notes-exp-calc.md`, `claude_logs/경험치표.md` — 바다 펜던트도 이벤트에 더한다는 확인과 테스트

## 2026-12-30 | 17b0282

- `static/exp_calc.js`, `test_exp_calc.py`, `test_battle_reports.py` — 레벨업 계산에서 펜던트 배율을 곱하지 않고 이벤트 배율에 더하도록 변경
- `context-notes-exp-calc.md`, `claude_logs/경험치표.md` — 작업 기록

## 2026-12-30 | 5b39fe9

- `static/exp_calc.js`, `templates/exp_calc.html`, `dho_webapp.py`, `templates/base.html` — 퀘스트·전투보고 경험치로 오르는 레벨과 보고할 척수를 보여 주는 레벨업 계산 화면 추가
- `test_exp_calc.py`, `CLAUDE.md` — 계산 단위 테스트와 실행 목록
- `Dockerfile` — 경험치 자료 JSON 3개 추가
- `plan-exp-calc.md`, `checklist-exp-calc.md`, `context-notes-exp-calc.md`, `claude_logs/경험치표.md` — 작업 기록

## 2026-12-30 | 980c237

- `exp_bonus.json` — 이벤트·펜던트·세계 타롯·멘토의 경험치 보정 배율 추가
- `battle_reports.json` — 해역별 전투보고 보상표(22개 해역) 추가
- `test_battle_reports.py`, `CLAUDE.md` — 두 자료의 단위 테스트와 실행 목록
- `claude_logs/경험치표.md` — 작업 기록

## 2026-12-30 | acb62bc

- `exp_table.json` — 캐릭터·부관의 레벨별 필요 경험치표(현재 레벨 0~94) 추가
- `test_exp_table.py`, `CLAUDE.md` — 경험치표 단위 테스트와 실행 목록
- `claude_logs/경험치표.md` — 작업 기록

## 2026-12-30 | bcd8e99

- `templates/ship_build.html` — 강화 칸의 일반 재료 목록에서 재질 재료를 빼고 최종 결과에서만 고르게 변경
- `context-notes-ship-material-effect.md`, `claude_logs/ship-material-effect.md` — 작업 기록

## 2026-12-29 | acf245a

- `templates/ship_build.html` — 강화 1 완료 입력에 '해체 기법서 사용' 체크박스를 넣어 체크하면 강화 0으로 바꾸고, 재질 전용 강화 0 줄은 제거
- `plan-ship-enh-zero.md`, `checklist-ship-enh-zero.md`, `context-notes-ship-enh-zero.md`, `claude_logs/ship-enh-zero.md` — 작업 기록

## 2026-12-29 | 7b60a94

- `templates/ship_build.html` — 선박 빌드에서 재질을 고르면 1회차 대신 맨 앞 '강화 0'에 넣고, 예전 빌드의 재질을 강화 0으로 옮기는 버튼 추가
- `plan-ship-enh-zero.md`, `checklist-ship-enh-zero.md`, `context-notes-ship-enh-zero.md`, `claude_logs/ship-enh-zero.md` — 작업 기록

## 2026-12-29 | 3c3e63f

- `templates/category.html` — 선박 목록의 선박 스킬 필터를 접어 두고 '스킬 고르기' 버튼으로 펼치기, 고른 스킬 표시
- `plan-ship-list-filter.md`, `checklist-ship-list-filter.md`, `context-notes-ship-list-filter.md`, `claude_logs/선박-목록-스킬-필터.md` — 작업 기록

## 2026-12-29 | 5caed7c

- `ship_list_filter.py`, `dho_webapp.py`, `templates/category.html` — 선박 목록에 항해·병기·관리기술별 선박 스킬 필터와 AND 조건 추가
- `test_ship_list_filter.py`, `test_ship_list.py`, `dev/fake_data.py` — 선박 스킬 필터 테스트와 가상 데이터
- `plan-ship-list-filter.md`, `checklist-ship-list-filter.md`, `context-notes-ship-list-filter.md`, `claude_logs/선박-목록-스킬-필터.md` — 작업 기록

## 2026-12-28 | ca2f66d

- `static/style.css`, `templates/base.html` — 기본 폰트를 Pretendard로 바꾸고 밝은 화면의 흐린 글자색·버튼색을 진하게, 버튼 글자 그림자 제거
- `dho_webapp.py`, `templates/settings.html` — 설정 > 사이트 관리에 계정별 테마(밝은 화면·밤바다)·폰트 선택 추가(`/settings/display`)
- `static/public_theme.css` — 밤바다 테마를 전체 기능 사이트에도 쓰도록 공개 화면 전용 규칙 분리
- `test_user_settings.py` — 테마·폰트 기본값, 계정별 저장, 잘못된 값 거부 테스트
- `plan-display-settings.md`, `checklist-display-settings.md`, `context-notes-display-settings.md`, `context-notes-public-theme.md`, `claude_logs/테마-폰트-설정.md` — 작업 기록

## 2026-12-28 | ba1085c

- `dho_webapp.py`, `static/today.js`, `templates/today.html` — 오늘의 할일에서 미룬 타이틀·할일을 전날로 다시 가져오기
- `test_today.py` — 다시 가져오기 테스트
- `context-notes-today-todo.md`, `checklist-today-todo.md`, `claude_logs/오늘의-할일.md` — 작업 기록

## 2026-12-28 | 52b1532

- `static/today.js`, `templates/today.html` — 오늘의 할일 미루기 버튼을 아이콘과 툴팁으로 변경
- `context-notes-today-todo.md`, `claude_logs/오늘의-할일.md` — 작업 기록

## 2026-12-28 | f2de252

- `dho_webapp.py`, `static/today.js`, `templates/today.html` — 오늘의 할일에 타이틀·할일 순서 바꾸기와 내일로 미루기 추가(`today_todos.position` 칸)
- `test_today.py` — 순서 저장, 할일·타이틀 미루기와 같은 타이틀로 묶기 테스트
- `context-notes-today-todo.md`, `checklist-today-todo.md`, `claude_logs/오늘의-할일.md` — 작업 기록

## 2026-12-28 | e17f993

- `dho_webapp.py`, `static/today.js`, `templates/today.html` — 오늘의 할일 타이틀 아래에 텍스트·퀘스트·생산을 할일로 넣고 각각 체크하도록 변경
- `test_today.py` — 텍스트 할일, 타이틀과 할일의 완료 연동, 처음 배포본 자료 읽기 테스트
- `plan-today-todo.md`, `checklist-today-todo.md`, `context-notes-today-todo.md`, `claude_logs/오늘의-할일.md` — 작업 기록

## 2026-12-28 | d4c3bd3

- `dho_webapp.py`, `templates/today.html`, `static/today.js` — 오늘의 할일을 한 줄씩 적고 퀘스트·생산을 붙이는 간단한 목록으로 다시 만듦(`today_todos` 표)
- `static/plan.js`, `templates/plan.html`, `templates/_plan_editor.html`, `templates/base.html` — 할 일 계획 화면에서 날짜별 타이틀 기능을 걷어냄(떠날 때 저장은 유지)
- `test_today.py` — 새 목록에 맞게 다시 작성
- `plan-today-todo.md`, `checklist-today-todo.md`, `context-notes-today-todo.md`, `claude_logs/오늘의-할일.md` — 작업 기록

## 2026-12-28 | a2fb247

- `dho_webapp.py`, `templates/today.html`, `static/plan.js` — 오늘의 할일에서 타이틀과 할일을 날짜 화면 한 곳에서 입력하고 체크하도록 변경, `/today/add` 제거
- `templates/plan.html`, `templates/_plan_editor.html` — 할 일 계획 화면을 오늘의 할일과 같이 쓰도록 분리
- `templates/base.html` — 오늘의 할일 메뉴 활성 표시 단순화
- `test_today.py` — 한 화면 입력에 맞게 수정
- `plan-today-todo.md`, `checklist-today-todo.md`, `context-notes-today-todo.md`, `claude_logs/오늘의-할일.md` — 작업 기록

## 2026-12-28 | 999ea77

- `dho_webapp.py`, `templates/today.html`, `templates/base.html` — 날짜별로 타이틀을 만들고 그 안에 할일을 담는 "오늘의 할일" 메뉴 추가
- `templates/plan.html`, `static/plan.js` — 오늘의 할일 타이틀의 날짜 옮기기, 화면을 떠날 때 저장하지 않은 변경 저장
- `test_today.py` — 오늘의 할일 테스트
- `plan-today-todo.md`, `checklist-today-todo.md`, `context-notes-today-todo.md`, `claude_logs/오늘의-할일.md` — 작업 기록

## 2026-12-27 | c839513

- `extension/`, `dev/test_extension.js` — 보낸 항목을 자동으로 저장하고, 확인이 필요한 경우에는 멈춤
- `plan-`, `checklist-`, `context-notes-extension.md`, `claude_logs/브라우저-확장.md` — 작업 기록

## 2026-12-27 | 8d63bb5

- `extension/`, `dev/test_extension.js` — ssjoy 목록의 각 줄에서도 그 항목을 보낼 수 있는 버튼 추가
- `plan-`, `checklist-`, `context-notes-extension.md`, `claude_logs/브라우저-확장.md` — 작업 기록

## 2026-12-27 | d89d629

- `dho_webapp.py`, `list_filter.py` — 퀘스트 목록의 필요 스킬을 액션 스킬·패시브 스킬·언어 열로 나누고 난이도·기한(일)·보상 호칭·보상 테크닉·선행 발견/퀘스트 열을 뺌
- `list_filter.py` — 퀘스트 필터에 액션 스킬·패시브 스킬을 넣고 난이도를 뺌
- `test_list_filter.py`, `test_quest_list.py` — 스킬 종류별 열·필터 테스트
- `plan-list-filter.md`, `checklist-list-filter.md`, `context-notes-list-filter.md`, `claude_logs/목록-상단-필터.md` — 작업 기록

## 2026-12-27 | acdcbb8

- `test_produce_button.py`, `test_transmutation_produce.py` — ADMIN_TOKEN을 다른 테스트와 같은 값으로 맞춰 전체 실행 때 다른 테스트가 302로 깨지던 것 수정
- `claude_logs/테스트-토큰-통일.md` — 작업 기록

## 2026-12-27 | b0814d7

- `dho_webapp.py` — 장비품 목록에 스킬 보너스·장비효과 열을 넣고 필요 악명·필요 호칭·거래 불가 열을 뺌
- `dho_webapp.py`, `list_filter.py`, `templates/category.html` — 스킬 보너스로 필터하면 고른 스킬 수치(여러 개면 합계)가 큰 순으로 정렬
- `test_list_filter.py` — 스킬 수치 합계 정렬 식 테스트
- `plan-list-filter.md`, `checklist-list-filter.md`, `context-notes-list-filter.md`, `claude_logs/목록-상단-필터.md` — 작업 기록

## 2026-12-24 | 2c57348

- `static/plan.js`, `static/plan_done.js`, `static/plan_route.js`, `static/style.css`, `templates/plan.html` — 할 일 계획에 담은 도시에 할 일을 체크박스로 추가
- `goal_guide.py`, `dho_webapp.py` — 도시 단계를 '도시'로 표시, 한눈에 보기에 도시와 남은 할 일 넣기
- `static/plan.js`, `templates/plan_list.html`, `templates/saved_list.html`, `templates/plan.html` — '새 계획'을 빈 화면으로 시작, 작성 중인 계획 이어서 쓰기
- `test_plan.py`, `test_plan_done.py`, `test_goal_guide.py` — 도시 할 일과 새 계획 테스트
- `checklist-`, `context-notes-todo-plan.md`, `claude_logs/할-일-계획.md` — 작업 기록

## 2026-12-24 | a95281b

- `dho_webapp.py` — 수정 화면에서 고친 항목도 최근 등록·수정순에 나오게 시각 기록, 원본 수정 안내는 `raw_updated_at`으로 판단
- `test_paste_item.py` — 수정 시각 기록과 안내 테스트
- `plan-`, `checklist-`, `context-notes-recent-items.md`, `claude_logs/최근-수정-항목-누락.md` — 작업 기록

## 2026-12-24 | 132d236

- `scraper.py`, `scrape_hidden_tabs.py`, `backfill_hidden_tabs.py`, `turbo_stream.py`, `sync_*.py`, `Dockerfile.sync`, `requirements-sync.txt`, `test_sync.py` — 닫힌 원본 사이트의 크롤러와 주기 동기화 삭제
- `dho_webapp.py`, `templates/base.html`, `templates/item_import.html` — 링크로 등록(`/import`)과 동기화 전용 `/admin/run-full-pipeline`, `/admin/known-items` 삭제
- `Dockerfile`, `requirements.txt` — 링크로 등록만 쓰던 Playwright와 Chromium 삭제
- `docker-compose.yml`, `deploy.sh`, `.github/workflows/deploy.yml`, `.env.example` — sync 서비스와 `SYNC_*` 설정 삭제
- `templates/refined_form.html` — 다시 크롤링된다는 안내 문구 수정
- `test_auth.py`, `test_public.py` — 권한 테스트를 새 항목 화면 기준으로 변경
- `README.md`, `CLAUDE.md`, `NEXT_STEPS.md`, `plan-data-sync.md` — 제거 내용 반영
- `plan-`, `checklist-`, `context-notes-remove-origin-crawl.md`, `claude_logs/원본-크롤링-제거.md` — 작업 기록

## 2026-12-24 | 78043ae

- `extension/` — ssjoy 상세 화면을 우리 사이트 등록·수정 화면에 채우는 크롬·엣지 확장 프로그램
- `dev/test_extension.js` — 확장 프로그램 동작 테스트
- `plan-`, `checklist-`, `context-notes-extension.md`, `claude_logs/브라우저-확장.md` — 작업 기록

## 2026-12-24 | af087fa

- `templates/refined_form.html`, `test_paste_item.py` — 이미 있는 항목을 새 항목 화면에 붙여넣어 수정 화면으로 넘어갈 때 안내가 나오지 않던 것 수정
- `ssjoy_html.py`, `dho_webapp.py` — 획득 방법처럼 입력 칸이 없는 표도 붙여넣어 바뀌면 저장 전에 알림

## 2026-12-24 | 63fabda

- `ssjoy_html.py`, `Dockerfile` — 붙여넣은 ssjoy HTML을 원본 형식으로 읽는 모듈
- `dho_webapp.py`, `templates/refined_form.html` — 새 항목·수정 화면에서 HTML을 붙여넣어 칸 채우기, 원본과 함께 저장
- `test_ssjoy_html.py`, `test_paste_item.py`, `CLAUDE.md` — 테스트와 테스트 목록
- `plan-`, `checklist-`, `context-notes-paste-html.md`, `claude_logs/HTML-붙여넣기.md` — 작업 기록

## 2026-12-24 | dd44785

- `dho_webapp.py`, `templates/produce.html`, `templates/_produce_macros.html` — 변성연금 생산 페이지(`/transmutation/<id>/produce`), 재료를 변성연금으로 펼치기, 소피아 합계
- `templates/produce_cart.html`, `static/produce_cart.js` — 생산 담기에 변성연금 담기, 검색, 저장, 공유(`t<id>`)
- `templates/item.html`, `templates/category.html` — 변성연금 상세·목록과 획득 방법 표에 생산 버튼
- `templates/api_docs.html` — `t<변성연금 id>` 안내
- `test_transmutation_produce.py`, `dev/fake_data.py` — 테스트와 가상 변성연금
- `plan-`, `checklist-`, `context-notes-transmutation-produce.md`, `claude_logs/변성연금-생산.md` — 작업 기록

## 2026-12-24 | a527ec1

- `dho_webapp.py` — 생산품 상세의 '획득 방법 — 레시피 생산' 표에 레시피별 생산 페이지로 가는 '생산' 칸 추가
- `templates/category.html` — 레시피 목록에 '생산' 칸 추가
- `test_produce_button.py`, `dev/fake_data.py` — 테스트와 가상 레시피
- `claude_logs/레시피책-생산-버튼.md` — 작업 기록

## 2026-12-23 | c33241a

- `build_wikijs_pages.py` — 위키 문서의 사라진 원본 이미지를 웹앱의 필드 지도 그림으로 바꾸고 표식 정보 출처 추가
- `dho_webapp.py`, `templates/_field_map_svg.html`, `templates/_field_map.html` — 깃발까지 그린 지도 한 장 주소(`/field-maps/<필드 번호>.svg`), 원본 이미지가 어느 필드 지도인지 찾기
- `templates/item.html` — 퀘스트, 보물지도, 발견물 상세의 깨진 이미지도 필드 지도로 표시
- `test_field_map_page.py` — 테스트
- `plan-`, `checklist-`, `context-notes-field-maps.md`, `claude_logs/필드-지도.md` — 작업 기록

## 2026-12-23 | 7ae56ff

- `field_maps.json` — 필드 173곳의 지도 파일 이름, 땅 범위, 깃발 위치와 이름 연결표
- `field_map.py`, `templates/_field_map.html` — 필드 지도에 깃발과 이름표를 그리고 아래에 표식 정보 출처(대항온인포) 표시
- `dho_webapp.py`, `templates/item.html`, `templates/_quest_stops.html` — 필드 상세와 공략 정류지의 깨진 원본 이미지를 필드 지도로 교체, 지도 그림 경로 추가
- `Dockerfile`, `docker-compose.yml`, `deploy.sh`, `.gitignore`, `.dockerignore` — 지도 그림 폴더(`field_maps/`)를 저장소와 이미지에서 빼고 볼륨으로 연결
- `test_field_map.py`, `dev/fake_data.py`, `CLAUDE.md`, `README.md` — 테스트, 가상 필드, 안내
- `plan-`, `checklist-`, `context-notes-field-maps.md`, `claude_logs/필드-지도.md` — 작업 기록

## 2026-12-23 | d1af1e6

- `templates/search.html` — 검색 결과 카테고리 필터를 기본 해제로 변경, 하나도 고르지 않으면 전체·고르면 해당 카테고리만 표시
- `claude_logs/검색-결과-태그-토글.md` — 작업 기록

## 2026-12-23 | 8a521ac

- `static/plan_done.js`, `static/plan.js`, `static/plan_route.js`, `dho_webapp.py`, `completion.py` — 할 일 계획의 체크를 고른 캐릭터의 완료 기록과 연결(이미 완료한 퀘스트·발견물은 자동 체크)
- `templates/plan.html`, `templates/plan_route.html` — 완료 기록 안내 문구와 스크립트
- `test_plan_done.py`, `test_plan.py`, `test_completion.py`, `dev/fake_data.py`, `CLAUDE.md` — 테스트와 가상 발견물, 테스트 목록
- `context-notes-`, `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 작업 기록

## 2026-12-23 | 02fc3bc

- `refined_edit.py` — 표 입력 오류의 행 번호를 헤더를 뺀 데이터 행으로 표시

## 2026-12-23 | 02d13ef

- `dho_webapp.py`, `templates/refined_form.html`, `refined_edit.py` — 새 항목 등록을 카테고리별 정제 칸으로 입력, 게임 ID 지정과 중복 확인
- `static/table_input.js` — 등록 화면의 표를 칸별로 입력(행 추가·삭제, 엑셀 붙여넣기)
- `test_item_new.py`, `dev/fake_data.py` — 등록 테스트와 가상 데이터
- `plan-`, `checklist-`, `context-notes-new-item-form.md`, `claude_logs/새-항목-등록-화면.md` — 작업 기록

## 2026-12-23 | 7cac0da

- `static/plan_route.js`, `templates/plan_route.html`, `templates/_quest_stops.html`, `dho_webapp.py` — 할 일 계획 한눈에 보기의 행동마다 체크박스와 저장(모두 체크하면 단계 완료), 저장한 계획은 GET으로도 열기
- `static/plan.js`, `templates/plan.html` — 한눈에 보기 체크 유지, 화면을 떠나기 전 저장, 뒤로 왔을 때 최신 체크 표시
- `test_plan.py`, `dev/fake_data.py` — 한눈에 보기 테스트, 가상 도시와 이어지는 퀘스트
- `context-notes-`, `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 작업 기록

## 2026-12-23 | e235c99

- `templates/plan.html`, `static/plan.js` — 할 일 계획에서 고른 캐릭터의 체크박스를 빼기(✕) 버튼으로 변경
- `context-notes-`, `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 작업 기록

## 2026-12-23 | bb25fee

- `static/plan.js`, `templates/plan.html` — 할 일 계획 단계 체크박스를 하나로 합침(고른 캐릭터 모두 끝내야 완료, 체크하면 모두 완료)
- `context-notes-`, `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 작업 기록

## 2026-12-23 | c8d7b07

- `static/plan.js`, `templates/plan.html`, `dho_webapp.py`, `test_plan.py` — 할 일 계획 단계마다 고른 캐릭터별 체크와 진행 수(계획에 저장, 저장 한도 10만 자)
- `context-notes-`, `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 작업 기록

## 2026-12-23 | a7f215c

- `dho_webapp.py`, `templates/plan.html`, `static/plan.js`, `test_plan.py` — 공개 사이트 할 일 계획에서도 로그인한 본인에게 캐릭터 선택 표시
- `context-notes-`, `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 작업 기록

## 2026-12-23 | b51134c

- `templates/plan.html`, `static/plan.js`, `static/style.css` — 할 일 계획 캐릭터 선택을 드롭다운으로 바꾸고 고른 캐릭터만 표시
- `context-notes-`, `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 작업 기록

## 2026-12-23 | 4ca09f0

- `templates/plan.html`, `static/plan.js`, `dho_webapp.py` — 할 일 계획 진행 순서 위에 함께 진행할 캐릭터 체크박스 목록(계획에 저장, 남의 공개 계획·복사본에는 넘기지 않음)
- `test_plan.py` — 캐릭터 목록·저장·숨김·복사 테스트
- `context-notes-`, `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 작업 기록

## 2026-12-23 | c9f3751

- `static/ship_exclusive_skill.js`, `test_ship_exclusive_skill.py` — 전용함 스킬 제한을 원본 '제외 선박' 칸 기준으로 수정(집중장전, 장갑열화탄, 증기기관)
- `checklist-`, `context-notes-ship-exclusive-skill.md`, `claude_logs/전용함-스킬-조건.md` — 작업 기록

## 2026-12-23 | aa9141c

- `draft_ship_schema.py`, `test_ship_exclusive_cost.py` — 선박스킬 정제에 `전용함 조선 랭크`, `전용함 건조증` 추가(재적재 필요)
- `templates/ship_build.html`, `dho_webapp.py` — 전용함 스킬 섹션에 조선 랭크와 건조증 장수 표시, 건조증은 결산 비용에 합산
- `dev/fake_data.py`, `CLAUDE.md` — 가상 값과 DB 없는 테스트 목록 추가
- `plan-`, `checklist-`, `context-notes-ship-exclusive-skill.md`, `claude_logs/전용함-스킬-조건.md` — 작업 기록

## 2026-12-22 | c80c8e2

- `templates/ship_build.html`, `dho_webapp.py` — 선박 빌드에 전용함 스킬 섹션 추가(하나 선택, 재료는 결산에 합산, 저장)
- `static/ship_exclusive_skill.js`, `test_ship_exclusive_skill.py` — 선박 크기·추진 방식별 전용함 스킬 제한과 테스트
- `dev/fake_data.py` — 전용함 스킬 확인용 가상 스킬과 재료
- `CLAUDE.md` — DB 없는 테스트 목록에 `test_ship_exclusive_skill` 추가
- `plan-`, `checklist-`, `context-notes-ship-exclusive-skill.md`, `claude_logs/전용함-스킬-조건.md` — 작업 기록

## 2026-12-22 | 42f8c51

- `claude_logs/전용함-스킬-조건.md` — 전용함 스킬의 선박별 장착 조건 조사 기록

## 2026-12-22 | 5f8041b

- `templates/base.html`, `static/public_theme.css` — 공개 화면 메뉴를 좁은 화면에서 다시 ☰ 버튼으로 접고, 펼치면 아이콘과 글자를 함께 표시
- `context-notes-public-mobile.md`, `claude_logs/상단-메뉴-정리.md` — 결정과 작업 기록

## 2026-12-22 | 737a4d0

- `templates/base.html` — 공개 화면 메뉴에 아이콘 추가, 992px 미만에서는 접는 메뉴 버튼 대신 아이콘만 표시
- `static/public_theme.css` — 메뉴의 선박 아이콘 모양 추가, 쓰지 않게 된 메뉴 버튼 규칙 삭제
- `context-notes-public-mobile.md`, `claude_logs/상단-메뉴-정리.md` — 결정과 작업 기록

## 2026-12-22 | 4362514

- `static/public_theme.css`, `templates/ship_build.html` — 휴대폰에서 표가 있는 공개 화면이 옆으로 넘치던 문제 수정, 그레이드 선택칸을 한 줄에 하나씩
- `static/public_theme.css` — 공개 화면의 버튼·배지·빨간 글자·흐린 링크를 읽히는 색으로 변경, 선박 빌드 증감 색 변수 추가
- `templates/ship_build.html` — 증감 숫자 색을 변수로 변경(전체 기능 사이트는 그대로)

## 2026-12-22 | 7f0ad03

- `claude_logs/public-design-review.md` — 공개 페이지 디자인 검토 결과 기록(코드 변경 없음)

## 2026-12-22 | ce26ccf

- `dho_webapp.py` — 공개 비교 화면에서 선박 재질 선택이 사라지던 문제 수정(비교 값을 읽을 때는 공개 화면에서도 항목 링크를 모두 만든다)
- `test_public.py` — 공개 비교의 재질 변경이 기존 화면과 같은지 테스트 추가
- `context-notes-compare-material.md`, `claude_logs/비교-선박-재질-맞추기.md` — 원인과 결정 기록

## 2026-12-22 | 4e8e48d

- `checklist-cloud-dev.md`, `claude_logs/cloud-dev.md` — 클라우드 개발 환경 병합 기록

## 2026-12-22 | 3c54e85

- `dev/setup_cloud.sh`, `dev/fake_data.py`, `dev/shot.js` — 클라우드 컨테이너에 가상 데이터 DB와 웹앱·챗봇 개발 환경을 갖추는 스크립트, 화면 캡처 스크립트 추가
- `CLAUDE.md` — 테스트 절에 클라우드 개발 환경 안내 추가
- `plan-cloud-dev.md`, `checklist-cloud-dev.md`, `context-notes-cloud-dev.md`, `claude_logs/cloud-dev.md` — 클라우드 개발 환경 작업 기록

## 2026-12-22 | 1a4f64e

- `static/public_theme.css` — 공개 화면의 검색 결과 레이어(비교·퀘스트·생산)가 투명하게 나와 아래 내용과 겹치던 것을 불투명 배경으로 수정
- `claude_logs/public-theme.md` — 검색 결과 배경 작업 기록

## 2026-12-21 | 3ea2ab0

- `test_refined_source.py` — 폼 파서가 name 없는 select(시세 계산기)를 건너뛰게 해 KeyError로 깨지던 테스트 6개 수정

## 2026-12-21 | 4a5f87b

- `templates/base.html` — 상단 메뉴 버튼에 Bootstrap Icons 아이콘 추가, 992px 미만에서는 글자를 숨기고 아이콘만 표시

## 2026-12-21 | 689c799

- `templates/base.html` — 상단 메뉴 제목을 "대항해시대 온라인 도우미"로 줄이고, 검색·버튼을 한 묶음으로 감싸 좁은 화면에서도 정렬되게 함

## 2026-12-21 | 0a19f93

- `templates/ship_build.html` — 최종 결과 표 줄바꿈 없앰(재질 드롭다운을 카드 머리로, 필요 선원 열 제외, 글자·여백 축소, 넘치면 가로 스크롤)
- `claude_logs/ship-final-nowrap.md` — 최종 결과 줄바꿈 작업 기록

## 2026-12-21 | 0b0147d

- `claude_logs/ship-skill-add.md` — 재료 링크·툴팁 병합·배포 기록

## 2026-12-21 | fcfd348

- `templates/ship_build.html`, `dho_webapp.py` — 스킬 추가의 스킬 이름에 스킬 설명 툴팁
- `claude_logs/ship-skill-add.md` — 스킬 설명 툴팁 기록

## 2026-12-21 | 576b14a

- `templates/ship_build.html` — 허용 계정은 강화 재료 결산의 재료 이름을 재료 상세(새 탭) 링크로
- `claude_logs/ship-skill-add.md` — 결산 재료 링크 기록

## 2026-12-21 | cc9009b

- `claude_logs/ship-skill-add.md` — 스킬 추가 병합·배포 기록

## 2026-12-21 | 910114c

- `templates/ship_build.html`, `dho_webapp.py` — 강화 위에 스킬 추가 섹션, 고른 스킬 재료를 강화 재료 결산에 합산
- `plan-ship-skill-add.md`, `checklist-ship-skill-add.md`, `context-notes-ship-skill-add.md`, `claude_logs/ship-skill-add.md` — 스킬 추가 작업 기록

## 2026-12-21 | f082413

- `claude_logs/선박-빌드-페이지.md` — 개조 범위 강화 반영 병합·배포 기록

## 2026-12-21 | a820bea

- `templates/ship_build.html` — 선실·포실 개조 범위와 입력칸을 강화 최종 + N만큼 옮겨 게임 목수 화면과 맞춤
- `plan-ship-build.md`, `checklist-ship-build.md`, `claude_logs/선박-빌드-페이지.md` — 개조 범위 강화 반영 기록

## 2026-12-21 | b7ab77a

- `claude_logs/선박-빌드-페이지.md` — 강화 뒤 선실·포실 개조 범위 인게임 확인 기록

## 2026-12-21 | 6192d50

- `claude_logs/선박-빌드-페이지.md` — 선실·포실 강화와 개조 범위 조사 기록

## 2026-12-21 | c4250c8

- `claude_logs/선박-빌드-페이지.md` — 적재량과 선실·포실 개조 범위 조사 기록

## 2026-12-21 | c2046a3

- `claude_logs/ship-enh-actual.md` — 실측값 상한 수정 배포 기록

## 2026-12-21 | 6bbfb70

- `claude_logs/ship-enh-actual.md` — 실측값 상한 수정 병합 기록

## 2026-12-21 | 37b80f6

- `templates/ship_build.html` — 수정 전에 상한을 넘겨 저장한 실측 회차의 증가분을 빌드를 열 때 다시 계산

## 2026-12-20 | 0f3d982

- `templates/ship_build.html` — 실측·중간부터 시작 입력을 상한 없는 강화 창 숫자 기준으로, 현재 값에 상한 넘은 강화 창 숫자 표시

## 2026-12-20 | 9d933d7

- `claude_logs/선박-적재-페널티-경계.md` — 적재 페널티 수정 배포 기록

## 2026-12-20 | 0e532de

- `claude_logs/선박-적재-페널티-경계.md` — 적재 페널티 수정 main 병합 기록

## 2026-12-20 | 92c0163

- `templates/ship_build.html` — 적재량 안전 범위 아래 끝을 올림으로(페널티 없는 가장 낮은 값)

## 2026-12-19 | d18a138

- `templates/ship_build.html` — 적재 페널티 단계를 랭크%를 넘은 만큼의 올림으로(21.00% = 1단계)

## 2026-12-19 | 7d77882

- `templates/ship_build.html` — 적재 페널티 5단계 상한을 없애 최저값(25% 초과)에서 6단계가 나오게

## 2026-12-19 | c9c3d42

- `templates/ship_build.html` — 적재 페널티 1단계를 랭크% 초과부터로(랭크 20이면 20% 초과 21% 미만 1단계)

## 2026-12-20 | fe52abf

- `checklist-chat-tool-steps.md`, `claude_logs/chat-tool-steps.md` — 도구 과정 접기 chat 배포 기록

## 2026-12-20 | 9004bfa

- `checklist-chat-tool-steps.md`, `claude_logs/chat-tool-steps.md` — 도구 과정 접기 병합 기록

## 2026-12-20 | 5b4b441

- `chat/app/components/tool-steps.tsx`, `chat/app/page.tsx`, `chat/app/globals.css` — 도구 호출을 접힌 진행 표시 한 줄로 묶고, 누르면 호출별 입력·결과를 펼쳐 보이게
- `plan-chat-tool-steps.md`, `checklist-chat-tool-steps.md`, `context-notes-chat-tool-steps.md`, `claude_logs/chat-tool-steps.md` — 작업 기록

## 2026-12-18 | e32058b

- `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 수주 단계 수정 병합·배포 기록

## 2026-12-18 | 1fe5995

- `checklist-todo-plan.md`, `context-notes-todo-plan.md`, `claude_logs/할-일-계획.md` — 수주 단계 누락 기록

## 2026-12-18 | 2c31089

- `dho_webapp.py`, `test_quest_route.py` — 공략 첫 정류지가 의뢰 도시(안 건물)여도 맨 앞에 "퀘스트 수주"를 붙여, 연속 퀘스트 한눈에 보기에서 수주 단계가 빠지지 않게

## 2026-12-17 | 8646a1a

- `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 세로 스크롤 수정 병합·배포 기록

## 2026-12-17 | eed95a7

- `checklist-todo-plan.md`, `context-notes-todo-plan.md`, `claude_logs/할-일-계획.md` — 세로 스크롤 두 개 기록

## 2026-12-17 | 8240d3f

- `static/style.css` — 본문 스크롤 상자(.shell-main)를 position:relative로, 할 일 계획 등에서 페이지 세로 스크롤이 두 개 생기던 것 수정

## 2026-12-17 | 909d347

- `checklist-public-mobile.md`, `claude_logs/공개-사이트-모바일.md` — 공개 사이트 휴대폰 화면 main 병합 기록

## 2026-12-17 | 4fc0e6f

- `templates/base.html`, `static/public_theme.css` — 공개 사이트 휴대폰: 위 메뉴 접기, 페이지 전체 스크롤, 터치 입력칸 16px
- `templates/ship_build.html` — md 미만에서 선박·최종 결과 표를 세로로 돌리고 최종 결과 고정 해제
- `plan-public-mobile.md`, `checklist-public-mobile.md`, `context-notes-public-mobile.md`, `claude_logs/공개-사이트-모바일.md` — 공개 사이트 휴대폰 화면 계획·기록

## 2026-12-17 | 2ba5219

- `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 가지 번호·공략 수주 이름 병합·배포 기록

## 2026-12-17 | 4a492fa

- `checklist-todo-plan.md`, `context-notes-todo-plan.md`, `claude_logs/할-일-계획.md` — 퀘스트 공략 수주 이름 기록

## 2026-12-17 | ee46f8c

- `dho_webapp.py` — 퀘스트 공략·통합 공략에도 수주·보고 줄에 "계열:퀘스트 이름"(name_quest_steps)

## 2026-12-17 | 3aac34f

- `checklist-todo-plan.md`, `context-notes-todo-plan.md`, `claude_logs/할-일-계획.md` — 공략 가지 번호 단계 기록

## 2026-12-17 | c03cda9

- `quest_route.py`, `templates/_quest_stops.html`, `dho_webapp.py`, `test_quest_route.py` — 공략의 '1-1.', '1-2.' 가지 번호 단계도 읽어 '1-1.'로 표시(한눈에 보기는 이어 붙인 번호)

## 2026-12-17 | 6952a3f

- `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 수주·보고 퀘스트 이름 병합·배포 기록

## 2026-12-17 | 83e24f9

- `dho_webapp.py` — 목표 공략·할 일 계획 한눈에 보기: 퀘스트 수주·보고 줄에 "계열:퀘스트 이름"(quest_guide에 계열 추가)

## 2026-12-17 | d2fba7e

- `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 한눈에 보기·지도 보기 병합·배포 기록

## 2026-12-17 | 38ac5c8

- `dho_webapp.py`, `templates/plan_route.html`, `templates/plan.html`, `static/plan.js` — 할 일 계획 진행 순서에 한눈에 보기·지도 보기(목표 공략 동선 계산을 goal_route_build로 나눠 같이 씀)

## 2026-12-17 | fceacb8

- `.env.example` — webapp 로그인·GA 환경변수(SECRET_KEY, GOOGLE_CLIENT_ID/SECRET, ALLOWED_EMAILS, GA_MEASUREMENT_ID) 예시 추가

## 2026-12-17 | b86a5d8

- `checklist-chat-webapp-api.md`, `checklist-chat-conversations.md`, `claude_logs/chat-webapp-api.md`, `claude_logs/chat-conversations.md` — 챗봇 계산 도구·대화 목록 병합 기록

## 2026-12-17 | 7537f54

- `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 목표 순서 바꾸기 병합·배포 기록

## 2026-12-17 | f9609ae

- `static/plan.js`, `templates/plan.html` — 할 일 계획: 담은 목표를 ▲▼로 옮기고, 옮기면 진행 순서도 목표별로 다시 묶기

## 2026-12-17 | d7e3b0d

- `static/plan.js` — 할 일 계획: 새로 만든 단계는 insertBefore로 넣기(붙지 않은 노드에 moveBefore를 불러 Chrome에서 계산 오류가 나던 문제)

## 2026-12-17 | c6ef7d8

- `checklist-todo-plan.md`, `claude_logs/할-일-계획.md` — 할 일 계획 병합·배포 기록

## 2026-12-17 | 27911e7

- `checklist-todo-plan.md`, `context-notes-todo-plan.md`, `claude_logs/할-일-계획.md` — 할 일 계획 구현 기록
- `templates/base.html`, `templates/goal_guide.html`, `templates/public_index.html` — 할 일 계획 메뉴(공개 위쪽 메뉴·전체 왼쪽 메뉴), 공개 첫 화면 카드, 목표 공략의 '계획에 담기' 버튼
- `templates/plan.html`, `templates/plan_list.html`, `static/plan.js`, `static/style.css`, `static/public_theme.css` — 할 일 계획 화면: 목표 담기·직접 쓴 할 일, 체크, 손잡이 끌기와 ▲▼로 순서 바꾸기(선행 위로는 막기), 수량 합, 내 계획·공개 계획 목록
- `dho_webapp.py`, `templates/saved_list.html` — 할 일 계획 서버: progress_plans 테이블, 목록·새 계획·보기·계산·담기 검색·저장·복사·삭제 경로(공개 사이트 포함), 저장 목록에 '할 일 계획' 탭
- `goal_guide.py`, `test_goal_guide.py` — 할 일 계획용 여러 목표 계산(plan_many): 담은 순서, 겹치는 단계 하나, 선행 끄기, 준비 수량 합
- `plan-todo-plan.md`, `checklist-todo-plan.md`, `context-notes-todo-plan.md` — 할 일 계획 기록

## 2026-12-17 | ac91511

- `templates/public_index.html`, `static/public_theme.css` — 공개 첫 화면: 기능 카드를 목록(ul/li)으로, 키보드 초점에도 카드 강조(들뜨는 움직임은 움직임 줄이기 설정이 아닐 때만), 소개·설명 글을 낱말 중간에서 끊지 않게, 소개 문구와 목표 공략 설명 문구 정리
- `templates/index.html` — 목록에 role="list"(Safari가 스타일 없앤 목록의 의미를 지우는 문제)
- `checklist-home-skills.md`, `context-notes-home-skills.md` — 공개 첫 화면 적용 기록

## 2026-12-17 | 478c936

- `templates/index.html`, `static/style.css` — 전체 사이트 첫 화면: 숨김 h1, 링크 묶음을 목록(ul/li)으로, 최근 항목을 자르지 않고 두 줄(이름 / 분류 · 날짜, time), 키보드 초점에도 배경, 개수 천 단위 쉼표, 제목 "최근 등록·수정한 항목"
- `plan-home-skills.md`, `checklist-home-skills.md`, `context-notes-home-skills.md` — 첫 화면 스킬 적용 기록

## 2026-12-17 | e6d4333

- `templates/_rate_calc.html`, `static/rate_calc.js`, `static/style.css` — 기준 시세 계산기 합계 줄: 컬럼 이름 빼고 첫 칸에 "합계", 숫자 더 크게(한글 단위는 아래 줄), 아래 막대(줄 수·합계 복사) 삭제, 창 너비 480px
- `dho_webapp.py`, `templates/base.html` — 공개 사이트에도 기준 시세 계산기: 위 메뉴 "시세 계산기" 버튼, `/public/rate-calc/bases`(비로그인은 쿠키 저장)
- `test_user_settings.py` — 공개 사이트 버튼·저장 테스트

## 2026-12-17 | deb6741

- `static/rate_calc.js`, `templates/_rate_calc.html`, `static/style.css` — 기준 시세 계산기 두캇(1번 컬럼) 합계 옆에 한글 단위 "( 525억 )" 표시, 합계 이름 뒤 " :"

## 2026-12-17 | b3c00e4

- `static/rate_calc.js`, `templates/_rate_calc.html`, `static/style.css` — 기준 시세 계산기 합계를 표 안 각 컬럼 바로 아래 줄(스크롤해도 붙어 있음)로 옮기고, 브라우저에 저장된 예전 기본 이름(1번·2번 컬럼)을 두캇·ㄱㅈ로 바꿈

## 2026-12-17 | eda8751

- `static/rate_calc.js`, `templates/_rate_calc.html`, `static/style.css` — 기준 시세 계산기 컬럼 이름 기본값 두캇·ㄱㅈ, 기준값 기본 100억 = 12000, 합계를 각 컬럼 아래에 조금 큰 글씨로, 창 너비 440px

## 2026-12-17 | 83fd3ab

- `dho_webapp.py` — `GET/POST /rate-calc/bases`: 기준 시세 계산기의 게임 서버별 기준값을 계정(user_settings `rate_calc_bases`)에, 비로그인은 쿠키에 저장
- `templates/_rate_calc.html`, `static/rate_calc.js` — 기준 시세 계산기 떠 있는 창(두 칸 환산·줄 자동 추가·합계·되돌리기·복사, 서버 선택, 끌어 옮기기). 입력 줄·컬럼 이름·소수 자리·창 상태는 브라우저 저장
- `templates/base.html`, `static/style.css` — 왼쪽 메뉴 맨 아래 "기준 시세 계산기" 버튼과 창(전체 사이트만)
- `test_user_settings.py` — 서버별·계정별 저장, 잘못된 값 거부, 비로그인 쿠키, 메뉴 버튼 테스트
- `plan-rate-calc.md`, `checklist-…`, `context-notes-…` — 작업 계획과 결정 기록

## 2026-12-17 | 95f1070

- `dho_webapp.py`, `templates/settings.html` — API 키에 쓰임새 칸(API·챗봇). 챗봇 키는 발급한 사람으로 `/auth/check`를 통과하고, `/api/v1`은 API 키만 받는다
- `test_auth.py`, `test_api.py` — 챗봇 키 확인, 쓰임새별 거절 테스트
- `chat/lib/conversations.ts` — 사용자별 대화·메시지 테이블(처음 쓸 때 생성), 목록·저장·옮기기·요약 유사도 조회
- `chat/lib/chat-pipeline.ts` — 1·2단계 답변 파이프라인을 route에서 옮김, 모델에는 최근 12개 메시지의 글만
- `chat/lib/conversation-router.ts` — 대화 고르기(이름 → 5분 안 → 요약 유사도 → gpt-5-mini → 새 대화), 답 뒤 제목·요약 갱신
- `chat/lib/ask.ts`, `chat/app/api/ask`, `chat/app/api/conversations` — 질문하기(data-route·data-done 스트림), 새 대화로 옮기기, 대화 목록·메시지·제목·삭제 API. `chat/app/api/chat/route.ts` 지움
- `chat/proxy.ts` — Authorization 키도 확인, 확인된 이메일을 x-dho-user로 넘김, API 오류를 {error:{code,message}}로
- `chat/app/page.tsx` — 대화 목록, 새 대화, 이름 바꾸기·지우기, 알맞은 대화 찾기 체크
- `chat/lib/dho-db.ts` — embedQuery 내보내기
- `chat/VOICE_API.md`, `chat/README.md` — 음성 비서와 같이 쓰는 API 정리
- `plan-chat-conversations.md`, `checklist-…`, `context-notes-…` — 작업 계획과 결정 기록

## 2026-12-17 | e17be88

- `chat/lib/webapp-api.ts` — 웹앱 /api/v1 계산 API(비교·레시피 생산·여러 레시피 생산·퀘스트 동선)를 챗봇 전용 키로 내부 호출하고, 지도·선택지 등 화면 전용 값을 빼서 2단계에 넘길 만큼 줄임(6만 자 상한)
- `chat/app/api/chat/route.ts` — 도구 compare_items, plan_recipe_production, plan_multi_production, get_quest_route 추가, 1단계·2단계 프롬프트에 언제 쓰는지와 결과 읽는 법 안내
- `docker-compose.yml`, `.env.example`, `chat/.env.local.example` — DHO_CHAT_API_KEY(챗봇 전용 API 키)
- `chat/README.md` — 계산 도구 목록
- `plan-chat-webapp-api.md`, `checklist-…`, `context-notes-…` — 작업 계획과 결정 기록

## 2026-12-17 | 47318e9

- `static/ship_enh_recommend.js` — 추천 계산에 cashRule 인자(false면 기본 + 2번째 줄부터의 캐시 줄 규칙을 끈다)
- `templates/ship_build.html` — 추천 토글 옆 재료 추천 옵션(기본·일반·커스텀). 일반은 캐시 재료 없이 일반 재료만, 재료를 직접 고르면 커스텀, 다시 기본·일반을 고르면 그 규칙의 추천으로. 저장 빌드에 rec_option·rec_rule
- `test_ship_enh_recommend.py` — cashRule false 테스트
- `plan-ship-rec-option.md`, `checklist-…`, `context-notes-…` — 작업 계획과 결정 기록

## 2026-12-17 | 6d17d23

- `templates/ship_build.html` — 추천 강화 토글을 모두 끄면 추천이 넣은 재료를 비우고 추천이 덧붙인 줄을 지워 기본 강화 횟수로(직접 넣은 재료·직접 추가한 줄·실측 줄은 남김)

## 2026-12-17 | 7911931

- `dho_webapp.py` — 선박 강화 재료 캐시 판별을 '획득처에 레시피 생산·판매NPC·변성연금이 없으면 캐시'로 변경(델핀 스톰 세일 등 메모리얼 앨범·가나돌·침몰선·획득처 없음 재료가 캐시로)
- `test_ship_builds.py` — 캐시 판별 규칙 테스트 추가
- `plan-추천-강화-토글-캐시-판별.md`, `checklist-…`, `context-notes-…` — 작업 계획과 결정 기록

## 2026-12-17 | 82d9b87

- `templates/ship_build.html` — 자동 강화 추천이 기본 강화를 넘는 직접 추가(+)한 줄의 빈 칸을 채우지 않도록. + 를 눌러도 기존 추천 줄과 최종 값이 그대로 남음

## 2026-12-17 | ee1066e

- `static/ship_enh_recommend.js` — 자동 강화 추천 재료 비용을 '우선순위 × 목표를 채우는 몫'으로 바꿔, 강화 횟수가 정해지면 개수와 상관없이 즐겨찾기 → 일반 → 캐시, 같은 등급은 설정한 재료 순서로 고름. 순서가 앞선 재료는 성능이 낮아도 후보에서 빼지 않음
- `test_ship_enh_recommend.py` — 일반 재료끼리 개수가 아니라 설정한 재료 순서로 고르는지 테스트 추가

## 2026-12-17 | 316747e

- `static/ship_enh_recommend.js` — 자동 강화 추천에서 강화 횟수가 정해진 뒤에는 즐겨찾기 재료를 칸을 더 써도 일반 재료보다 먼저 쓰도록(재료 비용 즐겨찾기 1 → 0.01)
- `test_ship_enh_recommend.py` — 줄 수가 정해지면 즐겨찾기로 빈 칸을 채우는지, 즐겨찾기 때문에 줄이 늘지 않는지 테스트 추가

## 2026-12-17 | 694acd5

- `dho_webapp.py` 선박 목록 열 순서를 내구도, 총 돛수치, 세로돛, 가로돛으로
- `test_ship_list.py` 바뀐 열 순서에 맞춤
- `claude_logs/ship-list-sail-order.md` 기록

## 2026-12-17 | 5c8367a

- `NEXT_STEPS.md` — 진행 중·예정 작업이 없도록 제목과 단계 2·4 상태를 완료로, Phase 3부터 이어가라는 문장 삭제
- `claude_logs/next-steps-삭제.md` 기록

## 2026-12-17 | 0733c31

- `NEXT_STEPS.md` — 파일을 되살리고 아직 안 한 작업(`[ ]` 항목 3개, "다음 단계 5" 절)만 삭제
- `CLAUDE.md`, `README.md` — `NEXT_STEPS.md` 참조 되돌림
- `claude_logs/next-steps-삭제.md` 기록

## 2026-12-17 | 94ca427

- `NEXT_STEPS.md` — 갱신이 멈춘 다음 작업 문서 삭제
- `CLAUDE.md`, `README.md` — `NEXT_STEPS.md`를 가리키던 줄 정리
- `claude_logs/next-steps-삭제.md` 기록

## 2026-12-16 | 59db0b1

- `templates/base.html`, `static/public_theme.css` 공개 화면 제목 글꼴을 Black Han Sans에서 더 잘 읽히는 Jua로
- `context-notes-public-theme.md`, `plan-public-theme.md`, `claude_logs/public-theme.md` 기록

## 2026-12-16 | 8c775e2

- `static/public_theme.css` 외부 공개 페이지 전용 밤바다 테마(남색 바탕·하늘색 강조·산호색 버튼, 배너·기능 카드 모양)
- `templates/base.html` 공개 화면에만 다크 모드·밤바다 테마·제목 글꼴을 붙이고 로고 앞에 배 아이콘
- `templates/public_index.html` 공개 첫 화면을 바다 그림 배너와 아이콘 기능 카드로
- `plan-public-theme.md`, `checklist-public-theme.md`, `context-notes-public-theme.md`, `claude_logs/public-theme.md` 기록

## 2026-12-16 | 7bc053d

- `templates/ship_build.html` 최종 결과 첫 칸 머리를 '구분'으로, 재질 드롭다운은 이름과 재질 효과만(재료 성능 뺌)
- `context-notes-ship-material-effect.md`, `claude_logs/ship-material-effect.md` 기록

## 2026-12-16 | e27d9d7

- `templates/ship_build.html` 최종 결과 첫 줄의 기본 재질 칸을 재질 드롭다운으로 — 고르면 완료하지 않은 회차의 재질 칸을 바꾸거나 첫 회차 일반 1에 넣음
- `context-notes-ship-material-effect.md`, `claude_logs/ship-material-effect.md` 기록

## 2026-12-16 | e6f9dca

- `dho_webapp.py` 선박 빌드 강화 재료에 재질 내구도·세로돛·가로돛 %를 같이 읽고, 재료 정렬 설정의 재질 카테고리를 재질 효과별 소제목으로 나눔
- `ship_material_order.py`, `test_ship_material_order.py` 재질 효과 글자와 재질 카테고리 안 순서(내구도 높은 순 → 돛 높은 순 → 저장 순서)
- `templates/ship_build.html` 강화 일반 칸 드롭다운에서 재질 재료를 재질 효과별 하위 묶음으로 나누고 이름 옆에 `[내구도 N% · 돛 N%]`
- `templates/settings.html` 재료 정렬 안내에 재질 효과별 묶음 설명
- `plan-ship-material-effect.md`, `checklist-ship-material-effect.md`, `context-notes-ship-material-effect.md`, `claude_logs/ship-material-effect.md` 기록

## 2026-12-16 | 2a5c623

- `static/ship_enh_cost.js`, `test_ship_enh_cost.py` 강화 회차별 특수조선 강화 허가증 장수(소형 1·중형 2·대형 3씩, 10장 상한)와 두캇(0)
- `templates/ship_build.html` 강화 재료 결산 비용 줄에 허가증·두캇(앞 회차 묶음 제외, 완료·남음 나눔)
- `CLAUDE.md` DB 없는 테스트 목록에 `test_ship_enh_cost` 추가
- `context-notes-ship-enh-summary.md`, `claude_logs/ship-enh-summary.md` 기록

## 2026-12-16 | 09969f4

- `templates/ship_build.html` 강화 재료 결산 표를 카드 폭에 꽉 채우고(칸 이름 한 번, 합계·안내는 표 아래 줄), 맨 아래 비용 줄(값 미정) 추가
- `context-notes-ship-enh-summary.md`, `claude_logs/ship-enh-summary.md` 기록

## 2026-12-16 | 46a8f94

- `checklist-rescue-jobchange.md`, `claude_logs/부관-구조-직업-전직.md` 테스트·미리보기 기록

## 2026-12-16 | ed1f3ac

- `completion.py`, `dho_webapp.py`, `templates/item.html` 캐릭터별 기록에 부관 '구조'(구조 칸 예인 부관만)·직업 '전직' 추가 — `character_completions`에 같이 저장, 버튼·팝업 이름만 다름
- `test_completion.py`, `test_completions.py` 구조·전직 테스트
- `plan-rescue-jobchange.md`, `checklist-rescue-jobchange.md`, `context-notes-rescue-jobchange.md` 계획·기록

## 2026-12-16 | fb82a0f

- `templates/ship_build.html` 선박 빌드 맨 아래 '강화 재료 결산' 카드: 강화 줄 재료(추천 포함)를 재료별 개수로, 실측 완료 회차가 있으면 완료·남음, 앞 회차 묶음은 세지 않고 안내
- `plan-ship-enh-summary.md`, `checklist-ship-enh-summary.md`, `context-notes-ship-enh-summary.md`, `claude_logs/ship-enh-summary.md` 계획·기록

## 2026-12-16 | eee1967

- `templates/ship_build.html` 선박 빌드 '중간부터 시작': 이미 한 강화 횟수·강화 창 누적 + N·적용 재질을 한 번에 넣는 묶음 줄, 뒤 회차 번호·계산·실측·자동 추천·저장(`enh_start`) 연동
- `dho_webapp.py`, `test_ship_builds.py` 빌드 복사 때 `enh_start`도 제외
- `checklist-ship-enh-start.md`, `context-notes-ship-enh-start.md`, `claude_logs/ship-enh-start.md` 구현 기록

## 2026-12-16 | cf20487

- `plan-ship-enh-start.md`, `checklist-ship-enh-start.md`, `context-notes-ship-enh-start.md`, `claude_logs/ship-enh-start.md` 선박 빌드 중간부터 시작 계획 기록

## 2026-12-16 | 54badc8

- `dho_webapp.py` 선박 목록에서 주세로돛·부세로돛·주가로돛·부가로돛 열을 빼고 '총 돛수치'(세로돛 + 가로돛, 너도밤나무 체크 시 환산 합) 열 추가
- `test_ship_list.py` 선박 목록 열·총 돛수치 테스트
- `context-notes-ship-list-filter.md`, `claude_logs/선박-목록-돛-열.md` 기록

## 2026-12-16 | e433729

- `completion.py` 캐릭터 완료 체크 연결 규칙(퀘스트·보물지도·침몰선·레거시 → 발견물, 테마 → 레거시, 앨범 → 보물지도, 레거시 전부 → 테마)
- `dho_webapp.py` `character_completions` 테이블, 상세 화면 캐릭터별 완료 상태 계산, POST `/completions`(본인 캐릭터만)
- `templates/item.html`, `static/completion.js` 퀘스트·침몰선·보물지도·레거시·레거시 테마·메모리얼 앨범·발견물 상세에 '완료' 버튼과 캐릭터 체크 팝업
- `test_completion.py`(DB 없음), `test_completions.py`(DB) 테스트
- `Dockerfile` `completion.py` 추가, `CLAUDE.md` DB 없는 테스트 목록에 `test_completion` 추가
- `plan-character-completion.md`, `checklist-character-completion.md`, `context-notes-character-completion.md`, `claude_logs/캐릭터-완료-체크.md` 기록

## 2026-12-16 | a8a9212

- `ship_material_order.py` 일반 칸 재료 섹션은 올려 주는(기대값 +) 성능을 깎는 성능보다 먼저 봄(금고 선실 → 창고 등 11개)
- `test_ship_material_order.py` + 성능 우선 테스트
- `claude_logs/ship-material-dislike.md` 기록

## 2026-12-16 | c9f6137

- `templates/settings.html`, `dho_webapp.py` 설정 '재료 즐겨찾기·비선호' 화면에 비선호 목록(칸별, 빼기)
- `test_ship_builds.py` 설정 화면 비선호 목록 테스트
- `checklist-ship-material-dislike.md`, `context-notes-ship-material-dislike.md`, `claude_logs/ship-material-dislike.md` 기록

## 2026-12-16 | 4897a28

- `templates/ship_build.html` 선박 빌드 강화 칸에 비선호(🚫) 버튼 — 비선호 재료는 추천에서 쓰지 않고 드롭다운 맨 아래 '비선호' 묶음에 보임
- `dho_webapp.py` 비선호 재료 저장(계정·쿠키, 즐겨찾기 POST가 dislikes도 받음, 즐겨찾기와 상호 배타)
- `test_ship_builds.py` 비선호 저장 테스트
- `plan-ship-material-dislike.md`, `checklist-ship-material-dislike.md`, `context-notes-ship-material-dislike.md`, `claude_logs/ship-material-dislike.md` 기록

## 2026-12-16 | cb2835a

- `templates/ship_build.html` 선박 빌드 실측 입력 칸을 한 번에 하나만 열게(열린 칸이 있으면 다른 줄의 완료·수정·완료 취소를 막음)
- `context-notes-ship-enh-actual.md`, `claude_logs/ship-enh-actual.md` 기록

## 2026-12-15 | fc38d6f

- `draft_ship_schema.py` 선박 정제 칸 주세로돛·부세로돛·주가로돛·부가로돛(너도밤나무 기준, 공지 6척은 공지 값, 나머지 부돛 0·주돛 역산), 기본 재질 돛 배율을 읽는 prepare_ship
- `build_refined_ship.py` prepare_ship 사용
- `dho_webapp.py` 선박 빌드 조회에 주돛·부돛 칸(재적재 전에는 null)
- `static/ship_sail.js`, `templates/ship_build.html` 정제 칸이 있으면 돛을 정확히 계산, 없으면 범위. 시드는 정제 규칙으로 옮김
- `test_ship_sail.py` 정제 칸 규칙 테스트 추가, 새 계산 방식으로 변경
- `plan-ship-sail-parts.md`, `checklist-ship-sail-parts.md`, `context-notes-ship-sail-parts.md`, `claude_logs/선박-돛-주돛-부돛.md` 2단계 기록

## 2026-12-15 | 6435cb2

- `dho_webapp.py` 목표 공략 한눈에 보기를 저장 종류에서 뺌(사용자 결정), 이미 저장·공유한 한눈에 보기 항목은 이름표만 남겨 열리게
- `templates/saved_list.html`, `templates/goal_route.html`, `templates/_save_bar.html` 한눈에 보기 저장 관련 부분 되돌림
- `test_saved.py` 한눈에 보기는 저장 막대 없음·저장 거부로 테스트 변경

## 2026-12-15 | 03cbc53

- `dho_webapp.py` 목표 공략·한눈에 보기를 저장 종류에 추가(한눈에 보기는 출발 도시를 입력에 고정), 저장 목록에 내 선박 빌드를 섞어 보여 주는 "선박 빌드" 탭
- `templates/saved_list.html` 선박 빌드 줄(공개 여부·최근 수정, 빌드 화면으로), 빈 목록 안내
- `templates/goal_route.html`, `templates/_save_bar.html` 한눈에 보기 재계산 폼이 수정 중인 저장 항목(saved=)을 유지
- `test_saved.py` 목표 공략 저장·저장 목록 선박 빌드 테스트
- `plan-saved-more.md`, `checklist-saved-more.md`, `context-notes-saved-more.md` 계획·체크리스트·결정 메모

## 2026-12-15 | 2065462

- `templates/ship_build.html` 실측 입력 중인 회차를 파란 테두리로 감싸고 재료 칸을 흐리게, 입력 상자는 파란 바탕·'✎ 강화 N 실측 입력' 제목·큰 입력 칸으로

## 2026-12-15 | 71a2aa8

- `templates/ship_build.html` 현재 값 괄호를 '1856 (140 / 285)'(실측 / 강화 최종 + N)로, 막대에 다음 회차 기대치를 옅은 구간으로 덧붙임

## 2026-12-15 | 97c3afd

- `templates/ship_build.html` 현재 값 칸 막대 아래에 다음 회차(완료 안 한 첫 회차) 기대치 '다음 +60', 마우스를 올리면 재료 범위

## 2026-12-15 | a00819d

- `templates/ship_build.html` 현재 값 줄을 완료 회차가 없어도 항상 표시(강화 전), 칸 표기를 '1856 (140 / 145)'(값 (실측 / 최종까지))로, 아래에 실측 ÷ 강화 최종 + N 막대

## 2026-12-15 | c4bff11

- `templates/ship_build.html` 강화 완료 버튼을 '완료' 글자에서 줄 맨 앞 ✓ 버튼으로(완료 회차 채운 초록, 다음 회차 초록 테두리, 그 뒤 흐린 회색, 읽기 전용은 완료 회차만)

## 2026-12-15 | d652c29

- `templates/ship_build.html` 강화 회차별 실측 입력(완료·수정·완료 취소, 강화 창 누적 + N, 기대 대비 결과 줄), 강화 최종 막대 실측·계획 두 색, 현재 값 줄(실측 · 최종까지), 자동 추천이 완료 회차 고정
- `dho_webapp.py` 빌드 복사 때 실측 강화값(enh_actual) 제외
- `plan-ship-enh-actual.md`, `checklist-ship-enh-actual.md`, `context-notes-ship-enh-actual.md`, `claude_logs/ship-enh-actual.md` 계획·결정 기록

## 2026-12-14 | 84f5815

- `static/ship_sail.js` 세로돛·가로돛을 주돛·부돛으로 나눠 재질 배율을 각각 내림해 더하는 계산(대만 공지 6척은 정확, 나머지는 범위)
- `templates/ship_build.html` 너도밤나무 줄과 최종 결과의 세로돛·가로돛을 새 돛 계산으로, 모르면 '227~228'처럼 범위
- `test_ship_sail.py` 돛 계산 테스트, `CLAUDE.md` DB 없는 테스트 목록에 추가

## 2026-12-15 | 5f4bfdd

- `templates/ship_build.html` 최종 결과 맨 윗줄·강화 최종 줄의 선실·포실·창고를 적재 변경 뒤 값으로(인게임 강화 창과 같게), 선실·포실 강화의 창고 합산은 선박 정보 표기 줄만

## 2026-12-14 | c157b32

- `templates/ship_build.html` 강화 카드 제목 되돌림(안내 문구만 삭제)

## 2026-12-14 | cafedd0

- `templates/ship_build.html` 강화 카드 제목과 추천 강화 횟수 안내 문구 삭제(못 채우는 경고만 표시)

## 2026-12-14 | 9ab53af

- `templates/ship_build.html` 강화 추천 목표에 내구도 맥스 추가(맨 앞)

## 2026-12-14 | 3601072

- `static/ship_enh_recommend.js` 추천이 남은 칸을 채울 때 상한에 찬 목표는 더 올리지 않음(돛 넘침), 다 찼으면 칸을 비움
- `test_ship_enh_recommend.py` 넘침 테스트 추가, 즐겨찾기 테스트 기대값 수정

## 2026-12-14 | 04c459f

- `templates/ship_build.html` 강화 제목 아래 강화 수치 삭제(최종 결과 표와 중복), 추천 목표 버튼을 한 줄로(좁으면 가로 스크롤)
- `templates/ship_build.html` 빌드 저장 때 추천 목표 버튼 상태와 추천이 채운 칸·줄을 함께 저장하고 열 때 복원

## 2026-12-14 | 5e531f5

- `list_filter.py` 여러 개 고르는 참조 칸(refs·amounts) AND 검색 인자 and=1 — 기본은 하나라도(OR), 체크하면 모두 가진 항목만
- `templates/category.html` 검색 버튼 옆에 AND 체크박스(refs·amounts 칸이 있는 목록만)
- `dho_webapp.py` AND 체크 상태를 화면에 넘김
- `test_list_filter.py` AND 조건·주소 인자 테스트

## 2026-12-14 | a723cd6

- `templates/ship_build.html` 선박 빌드 강화에 '강화 횟수 초기화' 버튼(추천 목표 끄고 기본 강화 횟수만큼 빈 줄로)

## 2026-12-14 | 042b8ad

- `list_filter.py` 스킬 보너스 필터를 고른 스킬 중 하나라도 올려 주는 장비로(OR) 변경
- `templates/category.html` 스킬 보너스 필터 설명 주석
- `test_list_filter.py` amounts 조건 테스트를 OR로

## 2026-12-14 | b751a3d

- `list_filter.py` 장비 목록 필터에서 복장예절·거래 불가 빼고 '스킬 보너스' 추가(참조×수치 목록 종류 amounts — 고른 스킬을 모두 올려 주는 장비만), FILTERS 튜플로 칸을 한 줄에(성별·직업 계열, 공격력·방어력)
- `dho_webapp.py` 스킬 보너스 선택지를 스킬 계열(모험·교역·전투)별로 묶음
- `templates/category.html` 같은 줄 칸을 나란히 놓고 혼자인 칸은 colspan, 스킬 보너스는 직업 우대 스킬처럼 계열별 한 줄씩
- `test_list_filter.py` amounts 종류·조건·선택지 쿼리, 튜플 줄 번호 테스트

## 2026-12-14 | 038c386

- `list_filter.py` 참조 목록 칸(→city[] 등) 필터 종류 refs 추가, 퀘스트 목록 필터에 '의뢰 장소'(고른 도시 중 하나라도 의뢰 장소면 남김)
- `dho_webapp.py` 선택지 없는 refs 칸은 필터 표에서 뺌
- `templates/category.html` `static/style.css` 목록 필터 체크박스를 같은 너비 칸 격자로 정렬
- `test_list_filter.py` refs 종류·조건·선택지 쿼리 테스트

## 2026-12-14 | 4961a52

- `dho_webapp.py` 목표 공략·한눈에 보기를 공개 페이지(/public/<분류>/<id>/guide, /guide/route)에도 등록, 공개 목표 검색 페이지 /public/goal, 공개에서는 레시피 외 단계·스킬 링크를 글자만
- `templates/goal_guide.html` `templates/goal_route.html` `static/goal_guide.js` 공개 화면은 이동 경로를 목표 검색으로, 스킬 링크 없음, 퀘스트 '공략' 버튼은 공개 퀘스트 공략으로
- `templates/goal_search.html` 공개 목표 검색 페이지 신규
- `templates/base.html` `templates/public_index.html` 공개 상단 메뉴·홈 카드에 '목표 공략'
- `test_public.py` 공개 목표 공략·검색 페이지 200과 링크 누출 없음 테스트
- `plan-public-goal.md` `checklist-public-goal.md` `context-notes-public-goal.md` 작업 계획·체크리스트·결정 기록

## 2026-12-14 | 7f8e9db

- `static/ship_enh_recommend.js` 선박 빌드 자동 강화 추천을 정수계획(단체법 + 분기 한정)으로 — 최소 강화 횟수(30줄 상한 없음, 안전 상한 60), 기본 + 2번째 줄부터 줄마다 캐시 재료 1개, 목표 하나를 깎는 재료(대 라틴·대 스퀘어세일)도 사용, 남은 칸은 목표 성능을 더 올리는 재료로 채움, 줄 배치까지 계산
- `templates/ship_build.html` 추천에 줄별 빈 칸·직접 넣은 캐시 유무를 넘기고 줄별 결과를 넣음, 캐시 줄 안내, 맨 뒤 추천 줄만 지움(직접 고친 줄 번호 유지)
- `test_ship_enh_recommend.py` `CLAUDE.md` 추천 계산 테스트(node, DB 없음) 추가, 테스트 목록에 넣음

## 2026-12-14 | 13dcbf3

- `list_filter.py` 선박·직업 외 목록의 상단 필터 — 카테고리별 필터 칸 목록(FILTERS), 칸 타입으로 값 고르기·범위·예/아니오·모두 포함 필터
- `dho_webapp.py` `templates/category.html` 나머지 정제 목록 맨 위에 직업 목록과 같은 모양의 필터 표(이름 검색 포함)
- `test_list_filter.py` `CLAUDE.md` `Dockerfile` 필터 단위 테스트(DB 없음) 추가, 새 모듈 COPY

## 2026-12-14 | e9e6bd4

- `templates/ship_build.html` 선박 빌드 자동 추천 목표를 돛·조력·선회·내파·장갑·선실·포실·창고 맥스 8개로 나눔(이동 맥스 대신, 여럿 함께 켜기)

## 2026-12-14 | 516a42c

- `templates/ship_build.html` 선박 빌드 최종 결과 '강화 최종' 줄에 채움 막대(+ N / 강화 상한)와, 상한에 닿은 성능은 넘친 만큼 진해지는 바탕

## 2026-12-14 | 55d67b7

- `templates/ship_build.html` 선박 빌드 강화 회차마다 초기화·삭제 버튼 — 기본 강화 회차 안은 초기화만, 넘는 회차는 삭제도

## 2026-12-14 | 1a6470a

- `templates/ship_build.html` 선박 빌드 자동 추천 — 이동 맥스·창고 맥스를 체크박스처럼 함께 켤 수 있게 하고, 켜진 목표들의 성능을 모두 상한까지 채움

## 2026-12-14 | 8bd47d2

- `templates/ship_build.html` 선박 빌드 자동 추천 — 드롭다운 대신 목표 토글(이동 맥스·창고 맥스). 켜 두면 직접 넣은 재료를 포함해 추천 칸을 다시 계산하고, 추천 칸을 직접 바꾸면 그 재료를 기준으로 나머지를 다시 채움
- `static/ship_enh_recommend.js` 목표 성능을 못 올리거나 다른 재료보다 나을 게 없는 재료를 미리 빼 계산을 줄임

## 2026-12-14 | 353d541

- `static/ship_enh_recommend.js` 자동 강화 추천 — 즐겨찾기 아닌 캐시 재료는 일반 재료로 못 올리는 성능을 채울 때만 고름

## 2026-12-14 | 96f64a7

- `templates/ship_build.html` 선박 빌드 — 강화 머리글 오른쪽 위 추천 버튼(이동 맥스: 세로돛·가로돛·선회·내파, 창고 맥스: 창고)으로 강화 상한을 채우는 재료 자동 입력
- `static/ship_enh_recommend.js` 자동 강화 추천 계산(즐겨찾기 우선, 모자라면 강화 줄 추가, 적재 페널티 포함)

## 2026-12-14 | e9a7860

- `templates/ship_build.html` 선박 빌드 — 강화 칸 드롭다운 옆 ☆로 재료 즐겨찾기 넣기·빼기, 드롭다운은 최근 선택 → 즐겨찾기 → 일반 → 캐시 순
- `dho_webapp.py` 선박 빌드 즐겨찾기 저장 API(`/ship-build/favorites`, 로그인은 계정·비로그인은 쿠키)와 설정 화면 재료 즐겨찾기 목록
- `ship_material_order.py` 즐겨찾기 목록 정리 함수와 단위 테스트

## 2026-12-14 | 6cf8afe

- `templates/ship_build.html` 선박 빌드 — 선회 용량 증감은 다시 앞 숫자(▲▼)로, 첫 줄은 적재 페널티와 강화를 따로 표시(339 - 25 + 185)

## 2026-12-14 | a3e7ed7

- `templates/ship_build.html` 선박 빌드 — 용량 %에 따른 선회 증감도 강화 수치(+ N, 상한 계산 포함)에 넣음

## 2026-12-14 | cdbc611

- `templates/ship_build.html` 선박 빌드 — 적재 페널티(세로돛·가로돛·조력·내파)를 앞 숫자가 아니라 강화 수치(+ N, 상한 계산 포함)에 넣음

## 2026-12-14 | f8fbfd6

- `templates/ship_build.html` 선박 빌드 — 선실·포실 개조는 최종 결과의 선박 정보 표기 줄에만 반영(첫 줄·강화 최종은 개조 전 값)

## 2026-12-14 | 781e581

- `templates/ship_build.html` 선박 빌드 — 선박 정보 표기의 선실·포실은 강화 전 값(강화분은 창고로 넘어감)

## 2026-12-14 | 52fea31

- `templates/ship_build.html` 선박 빌드 — 선실·포실 강화의 적재량 변화를 창고 + N이 아니라 창고 앞 숫자에 반영(창고 강화치·상한과 분리)

## 2026-12-14 | afe15aa

- `templates/ship_build.html` 선박 빌드 — 선실·포실 강화 변화만큼 최종 결과 표의 창고(총 적재량)도 더하거나 뺌

## 2026-12-14 | a1b789d

- `templates/ship_build.html` 선박 빌드 — 조력은 갤리선만 그레이드로 오르게(범선은 형식 누적 조력과 그레이드 상한 상승에서 조력 제외)

## 2026-12-14 | b356488

- `templates/ship_build.html` 선박 빌드 — '최종 적용' 줄을 '강화 최종'(1750(+180) 표기)으로, 합한 값만 보이는 '선박 정보 표기' 줄 추가

## 2026-12-14 | 05de83d

- `templates/ship_build.html` 선박 빌드 — 최종 결과 첫 줄은 상한 없이 합한 값, 강화 상한 아래 '최종 적용' 줄에 상한까지만 적용한 값

## 2026-12-14 | 82bcb83

- `templates/ship_build.html` 선박 빌드 — 형식 누적 수치를 다시 강화 상한 안으로, 앞 숫자(▲)에서 빼고 + N에 합쳐 표시

## 2026-12-14 | 38cc2cc

- `templates/ship_build.html` 선박 빌드 — 형식 누적 수치를 강화 상한 밖으로 되돌림(+ N만 상한까지, 인게임 확인)

## 2026-12-14 | 868b8b4

- `templates/ship_build.html` 선박 빌드 — 강화 재료 드롭다운 위쪽 '최근 선택'에 같은 칸 종류(돛·포문·일반)에서 마지막에 고른 재료를 한 번 더 표시

## 2026-12-14 | 581b2cb

- `templates/ship_build.html` 선박 빌드 — 강화 상한 줄 머리를 '강화 상한 (조타 숙련도 최대)'로(그레이드 상한은 숙련도 최대일 때만 열림)

## 2026-12-14 | 5c8db21

- `templates/ship_build.html` 선박 빌드 — 형식 누적 수치도 강화 상한 안에서 계산(누적 수치를 먼저 채우고 남은 만큼 + N), 강화 합계에 '쓴 양 / 상한' 표시

## 2026-12-14 | 2605220

- `templates/ship_build.html` 선박 빌드 — 강화 상한을 그레이드만큼 올림(1G당 내구 5, 돛 2.5, 조력·선회·내파·장갑 0.5, 선실·포실·창고 1, 누적 후 버림), 상한 줄과 + N 제한에 적용

## 2026-12-14 | c7fc48b

- `templates/ship_build.html` 선박 빌드 — 최종 결과 표 아랫줄에 성능별 강화 상한 표시

## 2026-12-13 | ee3ae78

- `dho_webapp.py` 스킬 상세 — 우대 직업도 표 대신 한 줄로(전문은 '(전문)')

## 2026-12-13 | 27c0237

- `dho_webapp.py` 직업 상세 — 우대 스킬을 표 대신 한 줄로(목록과 같은 처리를 refined_value로 옮김)

## 2026-12-13 | d14bde6

- `dho_webapp.py` 직업 목록 — 우대 스킬을 개수와 상관없이 한 줄로(7개 이상이면 표로 그려지던 문제), 전문은 '(전문)'

## 2026-12-13 | c90705b

- `dho_webapp.py`·`templates/category.html` 직업 목록 필터 — 우대 스킬 체크박스를 스킬 계열별(모험·교역·전투, 그 밖은 뒤) 줄로 나눔

## 2026-12-13 | 1c10cc0

- `job_list_filter.py`·`test_job_list_filter.py` — 직업 목록 필터(계열, 필요 레벨 모험·교역·전투·합계 n ~ N, 우대 스킬 모두 포함) 인자·SQL 조건
- `dho_webapp.py` 직업 목록 — 필터 조건·건수·선택지, 열은 계열·우대 스킬·모험/교역/전투/합계 Lv(전직 비용·추천장 제외)
- `templates/category.html` 직업 목록 — 선박과 같은 상단 필터 표, 목록 열 구분선·고정 헤더
- `Dockerfile` — job_list_filter.py COPY

## 2026-12-13 | 6c7b2f5

- `templates/category.html` 선박 목록 — 맨 앞 체크박스 열(헤더에 비교 버튼), 부품 슬롯 뒤 빌드 버튼 열
- `static/compare.js` — 목록에서 체크한 항목만으로 비교 목록을 바꾸고 비교 페이지로 이동(data-compare-replace)
- `dho_webapp.py` 선박 목록 — 용도·선박 크기 열 제외

## 2026-12-13 | 7eb2f46

- `ship_list_filter.py`·`test_ship_list_filter.py` — 필요 레벨 필터를 n ~ N(이상·이하, 한쪽만 가능, 요구 없는 배는 0)으로 변경
- `templates/category.html` 선박 목록 — 필터를 한 표로(첫 행 제목·값 6칸, 필요 레벨·선박 이름·기본성능은 제목 + 값 2칸), 레벨 입력 두 칸
- `static/style.css` — 필터 그리드·칸 상자 스타일을 표 제목 칸 스타일로 교체
- `plan/context-notes-ship-list-filter.md` — 레벨 범위·표 배치 결정 기록

## 2026-12-13 | d34eac6

- `templates/category.html` 선박 목록 — 필터를 칸 이름·값 영역으로 나누고 첫 열(용도·필요 레벨·선박 이름) 너비 맞춤, 이름 검색을 필터 안으로, 표 칸 구분선·이름/기본 재질/부품 슬롯 외 가운데 정렬
- `static/style.css` — 선박 필터 그리드·칸 스타일, 선박 목록 헤더 고정(separate 테두리)

## 2026-12-13 | 437ceb2

- `ship_list_filter.py` — 선박 목록 필터(용도·크기·추진 방식, 필요 레벨 이하/이상, 너도밤나무 기본성능) SQL 조건·주소 인자 모듈 신규
- `test_ship_list_filter.py` — 필터 인자 해석·SQL 조건·주소 인자 단위 테스트
- `dho_webapp.py` 선박 목록 — 필터 조건·건수·너도밤나무 기준 내구도·세로돛·가로돛(표시·정렬) 반영
- `templates/category.html` — 선박 목록 맨 위 필터 카드, 정렬·페이지·이름 검색에서 필터 유지
- `Dockerfile` — ship_list_filter.py COPY
- `CLAUDE.md` — DB 없이 되는 테스트 목록에 test_ship_list_filter 추가
- `plan/checklist/context-notes-ship-list-filter.md` — 선박 목록 필터 계획·결정 기록

## 2026-12-13 | 2984a16

- `dho_webapp.py` 선박 목록 — 최대 조타 숙련도·건조 일수·건조 조선 랭크·건조 조건·강화 횟수·기본 강화·재강화·강화 상한 열 제외, 필요 레벨을 모험·교역·전투 Lv 정렬 열로 분리, 부품 슬롯은 보조돛·선측포만 표시

## 2026-12-13 | 72d403c

- `templates/item.html` — 선박 상세의 위키 버튼 옆에 '빌드' 버튼(`/ship-build/new?ship=<id>`) 추가
- `templates/ship_build.html` — 새 빌드 주소의 `?ship=` 선박을 바로 선택

## 2026-12-13 | a8ddd98

- `ship_material_order.py` — 일반 칸 세부 카테고리(내구도·선회·내파·장갑·선실·창고·포실·돛·조력·재질) 추가, 일반 칸은 카테고리 순서가 먼저(여러 성능이면 앞선 성능, 기본 재질 있으면 항상 재질)
- `dho_webapp.py`, `templates/settings.html` — 재료 정렬 일반 탭을 카테고리별로 나눠 표시, 빈 목록은 번호 없이 안내
- `templates/ship_build.html` — 일반 칸 정렬 설명 주석 갱신(드롭다운은 일반/캐시 묶음 유지, 안에서 카테고리 순)
- `test_ship_material_order.py` — 카테고리 판정·정렬 테스트 추가

## 2026-12-13 | 3726a29

- `ship_material_order.py` — 선박 빌드 강화 칸(돛·포문·일반)별 재료 순서 계산 모듈 신규(저장 순서 → 새 재료는 기본 순서로 뒤에)
- `dho_webapp.py` — 설정 "선박 빌드 > 재료 정렬" 화면·저장 라우트(사이트 전체, `app_settings.ship_material_order`), 선박 빌드 화면에 칸별 순서 전달, 강화 재료 조회를 함수로 분리
- `templates/settings.html` — 재료 정렬 메뉴·화면(칸별 탭, 일반/캐시 목록, 드래그·맨 위로·저장)
- `templates/ship_build.html` — 강화 드롭다운을 설정한 칸별 순서로 표시(일반/캐시 묶음 유지)
- `Dockerfile` — `ship_material_order.py` COPY
- `test_ship_material_order.py` — 순서 계산·저장값 검증 단위 테스트 신규(DB 불필요)
- `test_ship_builds.py` — 재료 정렬 저장·권한·화면 반영 테스트 추가
- `CLAUDE.md` — DB 없이 되는 테스트 목록에 `test_ship_material_order` 추가
- `plan-ship-material-order.md`, `checklist-ship-material-order.md`, `context-notes-ship-material-order.md` — 계획·결정 기록

## 2026-12-13 | 2dd447e

- `templates/base.html`, `templates/public_index.html` — 공개 사이트 타이틀 "생산·비교 도우미" → "대항해시대 온라인 도우미"(상단 로고·첫 화면 제목·탭 제목)

## 2026-12-13 | 3c7c6e2

- `templates/public_index.html` — 공개 첫 화면에 선박 빌드 카드 추가

## 2026-12-13 | 12ac78b

- `dho_webapp.py` — `ship_builds` 테이블, 선박 빌드 목록(내 빌드/공개 빌드 탭·페이징)·새 빌드·열기·저장·복사·삭제 라우트, 공개 사이트(/public/ship-build)에도 등록
- `templates/ship_build_list.html` — 선박 빌드 목록(상·하단 새 빌드 버튼) 신규
- `templates/ship_build.html` — 하단 저장 막대(이름·공개하기·저장·삭제 / 남의 빌드는 복사), 저장된 입력 상태 복원, 남의 빌드 읽기 전용, 공개 사이트에선 선박 상세 링크 없음
- `templates/base.html` — 공개 사이트 메뉴에 선박 빌드 추가, 좌측 메뉴 선박 빌드가 하위 주소에서도 활성
- `test_ship_builds.py` — 저장·수정·공개·복사·삭제·목록 테스트 신규
- `plan-ship-build-save.md`, `checklist-ship-build-save.md`, `context-notes-ship-build-save.md` — 계획·결정 기록

## 2026-12-13 | 081d62a

- `templates/ship_build.html` — 선박 선택 팝업 위에 최근 선택한 선박 5척 버튼(브라우저 localStorage, 누르면 바로 선택)
- `checklist-ship-build.md`, `context-notes-ship-build.md` — 최근 선택 항목·결정 기록

## 2026-12-12 | 194b783

- `templates/ship_build.html` — 강화 줄 삭제 버튼(남은 줄 번호 다시 매김) 추가, 최종 결과 섹션을 스크롤해도 위에 붙어 있게(sticky)

## 2026-12-12 | b6461a4

- `templates/ship_build.html` — 강화 재료 선택 후 아래에 나오던 적용 수치 줄 제거

## 2026-12-12 | 13cd6d0

- `dho_webapp.py` — 강화 재료에 캐시 여부(획득처가 아이템 사용) 추가
- `templates/ship_build.html` — 강화 재료를 일반/캐시로 나눠 보여주고 이름 옆에 성능 범위 표시, 값 입력 없애고 중간값 고정 적용

## 2026-12-12 | 617a8c2

- `dho_webapp.py` — 선박 빌드에 강화 재료(돛·포문·일반·재질), 기본 재질 배율, 선박의 기본 강화·강화 상한 전달
- `templates/ship_build.html` — 강화 섹션 추가(1회 = 돛 1·포문 1·일반 2, 기본 강화 수만큼 + 추가), 재료 강화와 그레이드 보너스를 합쳐 강화 상한까지 `+ N`, 마지막 재질 재료로 기본 재질 변경
- `plan-ship-build.md`, `checklist-ship-build.md`, `context-notes-ship-build.md` — 강화 섹션 계획·결정 기록

## 2026-12-12 | b8bd7a4

- `templates/ship_build.html` — 선실 최소값을 필요 선원의 120%(내림)로 변경, 기본 선실보다 높아지면 기본 선실로 제한

## 2026-12-12 | 3aeb302

- `templates/ship_build.html` — 선회 표 줄 대응 바로잡음(102%부터 -1), 용량 %(바뀐 적재량 ÷ 기본, 버림)로 찾도록 변경

## 2026-12-12 | 9f151d8

- `templates/ship_build.html` — 선회 계산을 임시 공식에서 위키 표(적재량 변경 %·기본 선회별 증감)로 교체

## 2026-12-12 | 3b9e2e3

- `templates/ship_build.html` — 적재 페널티에 조력 -1/단계 추가, 최종 결과 선회를 적재량 비율로 계산(임시 공식 내림(선회 × √(기본 적재량 ÷ 바뀐 적재량)))

## 2026-12-12 | 69ca190

- `templates/ship_build.html` — 적재 페널티로 최종 결과 수치가 0 아래로 내려가지 않게 함

## 2026-12-12 | fb7edc5

- `templates/ship_build.html` — 적재 페널티 효과 반영(1단계당 세로돛·가로돛 -5, 내파 -1, 최종 결과의 앞 숫자·▲▼에서 뺌)

## 2026-12-12 | e203788

- `templates/ship_build.html` — 적재 변경 : 그레이드 폭을 5:7로, 적재 변경 뒤 선실·포실·창고를 최종 결과의 앞 숫자와 (▲/▼N)에 반영

## 2026-12-12 | e48c888

- `templates/ship_build.html` — 적재량 증감 %를 라벨 옆 `적재량(+24.9%)`으로, 페널티를 범위 숫자 뒤 `(4단계)`로 줄여 표시

## 2026-12-12 | 64de136

- `templates/ship_build.html` — 적재량 증감 %·페널티가 없을 때 빈 줄이 남던 문제 수정

## 2026-12-12 | 1e28147

- `templates/ship_build.html` — 적재 변경에서 창고 표시 제거, 조선 랭크를 머리글로 이동, 적재량 증감 %를 페널티 줄로 옮김

## 2026-12-12 | 13c5eda

- `templates/ship_build.html` — 적재 변경의 범위 숫자를 입력칸 옆으로 옮기고 숫자를 누르면 그 값이 들어가게 함, 라벨 칸·입력칸 폭 줄이고 숫자 칸 기본 화살표 숨김

## 2026-12-12 | c70ffd3

- `templates/ship_build.html` — 적재 변경에 선실·포실 개조(기본 50%~150%, 선실은 필요 선원 이상)와 창고(= 적재량 − 선실 − 포실) 추가, 적재량에 0을 넣으면 기본값으로 돌아가던 문제 수정

## 2026-12-12 | ff53a18

- `templates/ship_build.html` — 적재 페널티 공식 변경(랭크 초과 1% 미만 없음, 1% 이상 2% 미만 1단계 … 5% 이상 5단계), 증감 %는 반올림 대신 버림 표시

## 2026-12-12 | 34107ec

- `templates/ship_build.html` — 적재 변경에 조선 랭크(1~20)와 적재량 조절(±랭크% 무페널티, ±5% 추가 시 페널티 1~5단계 표시) 추가

## 2026-12-12 | 347ec95

- `templates/ship_build.html` — "적재 변경" 섹션(제목만) 추가, 적재 변경 : 그레이드를 1:2 너비로 한 줄 배치, 그레이드 머리글 드롭다운이 줄바꿈되지 않게 정리

## 2026-12-12 | 4be216b

- `templates/ship_build.html` — 그레이드 섹션 배치 변경(머리글 오른쪽에 형식·그레이드, 보너스 3칸을 가로로 꽉 차는 상자로)

## 2026-12-12 | 38508e7

- `dho_webapp.py` — 선박 빌드에 그레이드 보너스(`refined.gradeBonus`) 목록을 분류별로 전달
- `templates/ship_build.html` — 그레이드 섹션에 보너스 드롭다운 3칸(1G·3G·6G부터 활성) 추가, 보너스 성능 강화를 선박 크기별로 최종 결과에 `+ N`으로 따로 표시

## 2026-12-12 | f9884ff

- `templates/ship_build.html` — 최종 결과 증감 색을 상승 빨강, 하강 파랑으로 변경

## 2026-12-12 | 0be684b

- `templates/ship_build.html` — 최종 결과 섹션을 기본 정보 바로 아래로 옮기고, 달라진 수치를 `409(▲10)`처럼 표시

## 2026-12-12 | fedbcbc

- `dho_webapp.py` — 선박 빌드에 선박 그레이드 누적 수치(`refined.gradePerformance`)를 크기·형식·그레이드별로 전달
- `templates/ship_build.html` — "선박 그레이드" 섹션(형식·그레이드 드롭다운) 추가, 고른 그레이드 누적 수치를 최종 결과에 더함

## 2026-12-12 | 1fc0cb6

- `templates/ship_build.html` — 선택 선박 아래 "최종 결과" 섹션 추가(100% 기준 값 × 적용 재질 배율, 지금은 기본 재질 적용)

## 2026-12-12 | 46afe73

- `templates/ship_build.html` — 기본 재질 칸에 재질 배율 표시(예: 철 (내구도 140%, 돛 95%), 배율이 모두 같으면 하나로)

## 2026-12-12 | 8d30fa1

- `dho_webapp.py` — 선박 빌드 조회에 기본 재질 이름과 재질 배율(내구도·세로돛·가로돛 %) 추가
- `templates/ship_build.html` — 선택 선박 표 첫 칸에 기본 재질, 너도밤나무(100%) 기준으로 되돌린 둘째 줄 추가

## 2026-12-12 | b850169

- `dho_webapp.py` — 선박 빌드 조회에 내구도·조력·장갑·선실·필요 선원·포실 추가
- `templates/ship_build.html` — 목록에서 선박을 클릭하면 팝업을 닫고 페이지에 선택한 선박 정보 카드 표시

## 2026-12-12 | c3b98fa

- `dho_webapp.py` — 선박 빌드 라우트에서 정제 선박 목록(`refined.ship`)과 크기·추진 방식 선택지 전달
- `templates/ship_build.html` — "선박 선택" 버튼과 검색 팝업(크기·추진 방식·선박명 AND, 결과 목록) 추가
- `plan-ship-build.md`, `checklist-ship-build.md`, `context-notes-ship-build.md` — 선박 빌드 작업 기록

## 2026-12-12 | 137f0bb

- `dho_webapp.py`, `templates/ship_build.html` — 선박 빌드 페이지(`/ship-build`) 뼈대 추가
- `templates/base.html` — 사이드바 chat.ai 위에 "선박 빌드" 버튼 추가

## 2026-12-10 | 12069cd

- `templates/item.html` — 레시피 책의 레시피 표에 레시피별 생산 페이지로 바로 가는 '생산' 칸 추가

## 2026-12-10 | 13320d8

- `CLAUDE.md` — claude.ai 등 다른 환경에서도 쓰는 작업 규칙
- `checklist-actions-deploy.md` — 시험 배포 완료 표시

## 2026-12-10 | a3a25b7

- `.github/workflows/deploy.yml` — GitHub Actions에서 Tailscale로 NAS에 배포하는 수동 실행 워크플로
- `README.md` — 집 밖에서 배포하는 방법
- `checklist/context-notes-actions-deploy.md` — SSH 키·환경·전송 방식 결정 기록

## 2026-12-10 | b315f56

- `checklist/context-notes-actions-deploy.md` — UGOS SSH 차단을 `tailscale serve`로 해결한 과정 기록

## 2026-12-10 | e92d80b

- `plan/checklist/context-notes-actions-deploy.md` — GitHub Actions 외부 배포 계획·진행 상황·결정 노트

## 2026-12-10 | e266034

- `compare.py`, `templates/compare.html` — 비교 페이지 선박 스킬을 스킬마다 한 행으로 맞추고 칸에는 재료만 표시
- `test_compare.py` — 스킬 행 맞춤·고친 정제 값 재료 분리 테스트
- `templates/api_docs.html` — 비교 API의 선박 스킬 구조 설명
- `plan/checklist/context-notes-compare.md` — 선박 스킬 행 맞춤 계획·결정 노트

## 2026-12-09 | 82349b8

- `draft_item_schema.py`, `draft_person_schema.py` — 장비효과·스킬 → 장비 역방향 목록 정렬에서 수치 없는 장비를 뒤로(NAS 재적재 TypeError)
- `test_linked_amounts.py` — 수치 없는 장비가 섞인 역방향 목록 정렬 테스트

## 2026-12-09 | 112925b

- `draft_item_schema.py` — `linked_amounts`가 원본에 수치가 없으면 수치 None으로 링크를 남김(보이저 재킷 (육지 이동속도) 장비효과 파싱 실패)
- `test_linked_amounts.py` — 수치 있는/없는 장비효과 테스트

## 2026-12-09 | 3d20c55

- `draft_adventure_schema.py` — 선행 퀘스트 제외 체인에 항해자 양성학교 군인과정 추가
- `test_quest_chain.py` — 군인과정 체인 제외 테스트

## 2026-12-09 | 871ef1b

- `draft_adventure_schema.py` — 퀘스트 `연속 퀘스트`를 원문 줄 순서대로(자기 자신 포함), 바로 앞 단계를 `필요 조건` `선행 퀘스트`로 추가(항해자 양성학교 모험과정 체인 제외)
- `goal_guide.py` — 목표 공략이 `선행 퀘스트`도 선행으로 따라감
- `dho_webapp.py` — 퀘스트 목록 선행 칸에 `선행 퀘스트` 포함
- `test_quest_chain.py`, `test_goal_guide.py` — 연속 퀘스트 순서·앞 단계·같은 이름·제외 체인, 목표 공략 선행 퀘스트 테스트
- `plan/checklist/context-notes-quest-chain.md` — 연속 퀘스트 선행 계획·결정 노트

## 2026-12-03 | 07bf750

- `dho_webapp.py` — 해역조사 예비 점 색(보라, `SURVEY_SPARE_COLOR`)과 예비에 닿는 선 점선(`_survey_lines` → 실선·점선), 전체 지도에 예비 점, 그리기 데이터에 예비 여부
- `templates/item.html` — 해역 상세 지도 예비 점 보라·예비 선 점선(나머지 선은 실선)
- `static/sea_survey_edit.js`, `templates/sea_survey_edit.html` — 편집 지도 예비 점 보라·예비 선 점선, 범례
- `templates/category.html` — 해역조사 전체 지도 범례에 예비
- `static/sea_survey_draw.js` — 내 지도에 그리기 예비 점 보라·예비 선 점선
- `test_sea_survey.py` — 예비 점선·그리기 데이터 예비 여부 테스트

## 2026-12-02 | a0e3153

- `static/sea_survey_capture.js` — 캡처 팝업을 닫으면(적용·닫기) 화면 공유 종료, 초당 5장 제한, 첫 프레임 대기 1초 제한
- `templates/sea_survey_edit.html` — 안내 문구(팝업을 닫으면 공유도 끝남)

## 2026-12-02 | f23790e

- `dho_webapp.py` — 화면 캡처 좌표 읽기 글자 샘플 테이블 `sea_survey_glyphs`와 API `GET/POST /sea/survey/glyphs`
- `static/sea_survey_capture.js` — 창만 허용·원본 해상도 캡처·1:1 표시, 원본 해상도 글자 나누기 → 숫자 샘플로 읽기(없으면 OCR), 적용 시 샘플 학습
- `templates/sea_survey_edit.html` — 캡처 팝업 전체 화면·안내 문구·샘플 API 주소
- `test_sea_survey.py` — 글자 샘플 API·캡처 팝업 테스트

## 2026-12-02 | 5a8eeec

- `static/sea_survey_capture.js` — 좌표 인식 개선: 가장 어두운 채널 Otsu 이진화(청록 배경 흰 글자), 괄호 허용·'X, Y' 모양 우선 해석, 한 줄 모드, 새로 읽을 때 이전 X·Y 지움

## 2026-12-02 | 405e727

- `static/sea_survey_capture.js` — 게임 창 화면 공유(처음 한 번만 선택, 유지)로 스샷 → 영역 드래그 → Tesseract.js로 좌표 숫자 읽기 팝업
- `static/sea_survey_edit.js`, `templates/sea_survey_edit.html` — 경로 표 행마다 화면 버튼, 읽은 X·Y를 그 점에 적용

## 2026-12-01 | e7a8a3e

- `build_sea_survey.py` — 종류 이름 '경유' → '경유지'(CSV 적재, 이미 있는 테이블은 UPDATE)
- `dho_webapp.py` — 해역조사 종류 `시작/경유지/예비`(SURVEY_KINDS), 저장 API를 [{x, y, kind}] 한 줄 경로로(시작은 0번 하나, 앞 순서 = 순서 − 1)
- `static/sea_survey_edit.js`, `templates/sea_survey_edit.html` — 종류 선택(시작으로 바꾸면 맨 위로·원래 시작은 경유지), 손잡이로 행 끌어 순서 바꾸기, 앞 점 열 제거, 예비 색, 새 점은 선택한 점 바로 뒤
- `templates/item.html` — 해역 상세 지도에 예비 점 노란색
- `test_sea_survey.py` — 종류 변경·예비·시작 규칙 테스트

## 2026-12-01 | db64146

- `build_sea_survey.py` — 테이블이 이미 있으면 CSV로 덮어쓰지 않음(DB가 원본), `--reset`으로 CSV 재적재
- `dho_webapp.py` — 해역조사 경로 편집 화면 `/sea/<id>/survey/edit`과 저장 API(PUT `/sea/<id>/survey`, 검증·통째 교체·순서 재부여)
- `templates/sea_survey_edit.html`, `static/sea_survey_edit.js` — 지도에서 점 추가·이동·삭제, 표에서 좌표·앞 점 수정, 해역 경계 표시
- `templates/item.html` — 해역 상세 '경로 수정' 링크, 경로 없는 해역은 '경로 추가' 링크
- `test_sea_survey.py` — 저장·검증 실패·권한·재적재 건너뜀·편집 화면 테스트

## 2026-12-01 | b37d803

- `templates/_sea_survey_draw.html` — 내 지도에 그리기 UI 조각(전역 팝업·공개 페이지 공용)
- `templates/base.html` — 좌측 메뉴 '교역품 매각 단가' 위 '내 지도에 해역조사 그리기' 버튼 + 전역 팝업, 공개 상단 메뉴 '해역조사'
- `templates/category.html` — 해역 목록 전용 그리기 팝업 제거(버튼은 전역 팝업을 연다)
- `templates/public_index.html`, `templates/sea_survey_draw.html` — 공개 첫 화면 '해역조사 지도 그리기' 카드와 페이지(/public/sea-survey/draw)
- `dho_webapp.py` — 공개 `/public/sea-survey/draw`·`draw.json`, `sea_survey_draw_data()`, 해역별 조사 점 조회 공용 함수
- `static/sea_survey_draw.js` — 경로 데이터를 이미지 고를 때 받아 오기(지연 로딩), 팝업·페이지 공용
- `test_sea_survey.py` — 공개 JSON·좌측 버튼·공개 카드/페이지 테스트
- `plan-sea-survey.md`, `checklist-sea-survey.md`, `context-notes-sea-survey.md` — 추가 범위 기록

## 2026-12-01 | db1e686

- `dho_webapp.py` — `sea_survey_overview()`: 해역 목록용 해역조사 전체 지도·그리기 데이터, 조사 점 배치·선 공용 함수로 분리
- `templates/category.html` — 해역 목록 상단 '해역조사 전체 지도'·'내 지도에 그리기' 버튼과 팝업
- `static/sea_survey_draw.js` — 고른 지도 이미지에 조사 경로를 canvas로 그려 PNG 저장(이동·배율 조정, 이음매 처리, 서버 전송 없음)
- `templates/_produce_macros.html`, `static/route_map.js` — 지도 팝업 제목·점 크기(data-r) 옵션(기본값은 그대로)
- `test_sea_survey.py` — 전체 지도 데이터·목록 버튼 테스트
- `plan-sea-survey.md`, `checklist-sea-survey.md`, `context-notes-sea-survey.md` — 추가 범위 기록

## 2026-12-01 | 322eaa7

- `sea_survey/` — 해역조사 데이터(해역 125개 조사 경로, 점 419개) 추가(`항로_해역_데이터/`에서 이름 변경), 확인용 PNG는 .gitignore
- `sea_survey/links.csv`, `regions.csv`, `data.json` — 게임 Y 좌표 `game_y_est`(=(px_y−17.75)×4)를 `game_y`(=px_y×4)로 이름·값 교체
- `sea_survey/README.md`, `링크_그리기_방법.md` — 제목·Y 좌표 검증 근거·적재 안내 갱신
- `build_sea_survey.py` — links.csv → `refined.sea_survey` 적재(해역 이름으로 refined.sea 연결, 모르는 이름이면 실패)
- `build_refined_all.py` — 마지막 단계로 해역조사 재적재
- `dho_webapp.py` — `sea_survey()`: 해역 상세에 조사 경로 지도(가로 순환 이음매 처리)·점 목록
- `templates/item.html` — 해역 상세 '해역조사 경로' 지도 + 좌표 표
- `test_sea_survey.py` — 적재 연결·이음매·점 하나 경로·상세 렌더링 테스트
- `Dockerfile`, `deploy.sh` — 적재 스크립트·CSV 이미지에 포함, 확인용 PNG는 전송 제외
- `plan-sea-survey.md`, `checklist-sea-survey.md`, `context-notes-sea-survey.md` — 계획·체크리스트·결정 노트

## 2026-11-30 | 76d167c

- `dho_webapp.py` — 목표 공략 한눈에 보기(`/<category>/<id>/guide/route`): 레시피 재료를 합쳐 처음에 한 번에 사는 구입 동선 + 공략 순서대로 퀘스트(보고 포함)·투자 답례 등 장소·생산·획득을 이은 동선과 지도, 중간 재료 레시피 책 안내
- `templates/goal_route.html` — 한눈에 보기 페이지(출발 도시, 필요 재료 표, 생산 담기 링크, 동선·지도)
- `templates/goal_guide.html` — '한눈에 보기' 버튼(선택 유지)
- `templates/_quest_stops.html` — 단계 배지(공략 단계 번호·준비)
- `test_goal_route.py` — 파티쉐 한눈에 보기 순서·버튼·404 테스트
- `plan-goal-route.md`, `checklist-goal-route.md`, `context-notes-goal-route.md` — 계획·체크리스트·결정 노트

## 2026-11-30 | d6a99e3

- `goal_guide.py` — 목표 공략: 직업 → 추천장(면허장) → 획득 퀘스트, 필요 레벨·전직 비용은 기타 조건, 면허장 단계 이름 '추천장'
- `dho_webapp.py` — 직업 상세에 '목표 공략' 버튼
- `test_goal_guide.py` — 직업 테스트
- `plan-goal-guide-craft.md`, `checklist-goal-guide-craft.md` — 직업 범위 추가

## 2026-11-30 | 7639922

- `goal_guide.py` — 목표 공략: 퀘스트 '준비 아이템'(수량)도 선행으로, 획득처 '레시피 생산' → 레시피 → 레시피 책까지 따라감, 레시피 단계에 만들 아이템·재료
- `dho_webapp.py` — 목표 공략이 아이템 획득처(refined.item_acquisitions)를 읽도록(그동안 비어 있었음), 레시피 단계 '생산 계획' 링크(횟수 = 준비 수량)
- `templates/goal_guide.html` — 필요 수량(× N), 레시피 단계 '생산 계획' 버튼·안내
- `test_goal_guide.py` — 준비 아이템·레시피·레시피 책 테스트
- `plan-goal-guide-craft.md`, `checklist-goal-guide-craft.md`, `context-notes-goal-guide-craft.md` — 계획·체크리스트·결정 노트

## 2026-11-30 | 05fb475

- `dho_webapp.py` — 정제 상세 '선행 발견/퀘스트'의 스킬 이름(괄호 안·'< 낚시 3', 레벨 없는 것 포함)에 스킬 링크(정제 데이터·역링크는 그대로)
- `test_quest_list.py` — 스킬 링크 확인

## 2026-11-30 | 7cd9f75

- `dho_webapp.py` — 정제 상세 '선행 발견/퀘스트'를 원본 구조대로(항목 머리 줄 + 연계 퀘스트 번호 목록, 택일 표시, 랭크·난이도 ★N), 앞 줄에 붙은 첫 연계 퀘스트 분리
- `test_quest_list.py` — 선행 원문 나누기·링크·★ 표시 테스트
- `plan-prereq-display.md`, `checklist-prereq-display.md`, `context-notes-prereq-display.md` — 계획·체크리스트·결정 노트

## 2026-11-30 | 079a2e3

- `goal_guide.py`, `dho_webapp.py` — 목표 공략: 획득 방법 표에 없어도 퀘스트 '보상 아이템'으로 주는 아이템이면 그 퀘스트를 출처로(권리서), 획득 정보가 없는 선택지(막힘)는 자동 선택에서 뒤로
- `static/goal_guide.js` — 필요 스킬이 없을 때 '없음' 줄이 표 칸에서 어긋나던 표시 수정
- `test_goal_guide.py` — 보상 퀘스트·막힌 선택지 테스트

## 2026-11-30 | 411dad5

- `goal_guide.py` — 목표 항목까지의 선행 발견물·퀘스트 그래프, 하나만 하면 되는 곳 자동 선택(사용자 선택 > 원문 힌트 > 최소 단계), 순서·요약
- `dho_webapp.py` — `/<category>/<id>/guide` 목표 공략 페이지, 항목 상세 '목표 공략' 버튼, 완료 기록(`dho-goal-done`) 계정 동기화
- `templates/goal_guide.html`, `static/goal_guide.js` — 요약(남은 단계·지금 할 일·필요 스킬 최고 레벨·기타 조건) + 체크 목록
- `templates/item.html`, `static/user_state.js`, `static/style.css`, `Dockerfile` — 버튼·로그아웃 정리·스타일·이미지 포함
- `test_goal_guide.py` — 목표 공략 단위 테스트

## 2026-11-30 | b20f180

- `sell_price_app/digit_templates.json` — 실사용 저장으로 숫자 모양 11개 학습(0·1·2·5·6·7·8)

## 2026-11-27 | 94494cd

- `dho_webapp.py` — 카테고리 이름을 검색어 끝에 붙여도('조선공 연구', '철광석 교역품') 그 카테고리로 좁힘, 앞뒤 둘 다면 앞 단어 우선
- `test_search.py` — 카테고리 접미어 검색 테스트

## 2026-11-26 | 4f2e038

- `dho_webapp.py` — 검색어 첫 단어가 카테고리 이름이면('직업 조선공', '교역품 철광석') 그 카테고리 안에서만 나머지 글자를 검색
- `test_search.py` — 카테고리 접두어 검색 테스트

## 2026-11-18 | 3bff46a

- `quest_route.py` — 도시 단계에 좌표가 있으면 도시 이름과 좌표를 같이 남김(도시에서 본 바다 지점), 도시 안 단계와는 합치지 않음, 아래 줄 좌표는 단계 하나인 도시 정류지만
- `dho_webapp.py` — 첫 정류지가 의뢰 도시 + 좌표(바다 지점)면 수주 단계를 붙임
- `templates/_quest_route_body.html` — 동선 설명 문구 '장소 링크' → '장소 이름'
- `test_quest_route.py` — 도시 + 좌표 정류지 테스트

## 2026-11-18 | bdb744b

- `quest_route.py` — 글 속 좌표('(12950, 6055 근처)', '좌표 3123,3878 부근', '515, 2164 근처' 등)도 바다 지점 좌표로 읽음(`_coord`), 좌표 있는 '출항 후' 단계는 그 바다 지점으로
- `test_quest_route.py` — 글 속 좌표·좌표 아닌 숫자 쌍 테스트

## 2026-11-18 | 7335d0e

- `quest_route.py` — '장소. 행동'처럼 마침표도 장소 구분자로 처리, 장소 없는 '출항 후 …' 단계는 앞 도시의 '<도시> 출항 후' 정류지(depart)로
- `test_quest_route.py` — 마침표 구분·출항 정류지 테스트

## 2026-11-18 | fe1a02b

- `quest_route.py` — 공략 장소를 크롤링 원본 링크 대신 정제 장소 테이블(city/field/sea/dungeon/privateFarm) 이름으로 판별, 공백 무시, 같은 이름이 둘 이상이면 판별 안 함(`place_index`)
- `build_refined_adventure.py` — 퀘스트 동선 적재가 정제 장소·정제 의뢰 장소를 사용
- `dho_webapp.py` — 공략 수정 시 동선 재생성(`refresh_quest_route`)도 정제 장소 사용
- `test_quest_route.py` — 정제 이름 판별·공백 무시·가장 긴 이름·중복 이름 테스트
- `plan/checklist/context-notes-quest-route-refined.md` — 플랜 문서

## 2026-11-18 | 94313fe

- `dho_webapp.py` — 설정 > 사이트 관리 > 공유 링크(`/settings/shares`): 공유 페이지 전체·24시간·7일·종류별 건수, 최근 100건 목록
- `templates/settings.html` — 공유 링크 메뉴·현황 섹션
- `test_user_settings.py` — 공유 링크 화면 테스트
- `plan/checklist/context-notes-share-stats.md` — 플랜 문서

## 2026-11-18 | 6fcb8a8

- `dho_webapp.py` — 외부 개발자용 JSON API `/api/v1`(카테고리·목록·상세·검색·비교·레시피 생산·생산 담기·퀘스트 동선·통합 공략), API 키 인증(401 JSON)
- `dho_webapp.py` — `api_keys` 테이블, 설정 > 사이트 관리 > API 키 발급·폐기(`/settings/api-keys`)
- `dho_webapp.py` — 비교·생산·퀘스트 계산을 `*_data()` 함수로 분리해 화면과 API가 같이 사용
- `templates/api_docs.html` — API 문서 페이지(`/api/docs`, 인증 없음)
- `templates/settings.html` — API 키 메뉴·목록·발급 폼
- `test_api.py` — API 인증·조회·계산·키 발급/폐기 테스트
- `plan/checklist/context-notes-public-api.md` — API 플랜 문서

## 2026-11-18 | 2cbbfe8

- `dho_webapp.py` — 퀘스트 통합 공략을 저장·공유 종류에 추가(SAVE_KINDS), 기본 저장 이름 "퀘스트 통합 공략: 퀘스트 이름"
- `static/quest_cart.js` — 저장·공유 화면 스냅샷에서는 담기 목록을 건드리지 않음
- `static/quest_report.js` — 공유 화면에서는 보고 옵션을 다시 켜지 않음
- `static/share_view.js` — 공유 화면에서 퀘스트 검색·빼기·비우기 숨김
- `test_public.py`, `test_saved.py` — 퀘스트 통합 공략 공유·저장 테스트
- `plan/checklist/context-notes-quest-save.md` — 저장·공유 플랜 문서

## 2026-11-18 | 8f66074

- `dho_webapp.py` — 퀘스트 통합 공략 보고 옵션(`return=1` 의뢰 장소로 돌아가 보고, `report=도시` 보고 도시), 보고 정류지를 붙여 동선 계산(`with_report_stop`)
- `templates/quest_combo.html` — 의뢰 장소 돌아가기 체크박스·보고 도시 선택
- `static/quest_report.js` — 돌아가기 체크 시 보고 도시 비활성, 옵션 바꾸면 바로 다시 계산
- `static/quest_cart.js` — 퀘스트를 빼거나 더해도 보고 옵션 유지
- `test_quest_route.py` — 보고 정류지·흑해 먼저 들르는 순서·옵션 화면 테스트
- `plan/checklist/context-notes-quest-report.md` — 보고 옵션 플랜 문서

## 2026-11-17 | 9e5c87e

- `dho_webapp.py` — 공개 페이지도 정제 데이터 사용(비교·선박 재질·생산·레시피 목록·상세의 공개 모드 예외 제거, PUBLIC_REFINED_ENDPOINTS 제거)
- `templates/item.html` — 공개 화면에서 정제 값이 보이면 원본 데이터 섹션 숨김
- `templates/category.html` — 공개 화면에서 '원본으로 보기' 토글 숨김
- `test_public.py` — 공개 정제 데이터 사용 테스트
- `plan/checklist/context-notes-public-quest.md` — 공개 정제 전환 내용 추가

## 2026-11-17 | f7efd86

- `dho_webapp.py` — 공개 페이지에 퀘스트 통합 공략(`/public/quest/route`) 등록, 공개 퀘스트 공략·검색에서만 정제 데이터 읽기(`PUBLIC_REFINED_ENDPOINTS`)
- `templates/base.html` — 공개 상단 메뉴에 "퀘스트" 버튼, 공개 화면에도 quest_cart.js
- `templates/public_index.html` — 공개 홈에 퀘스트 공략 카드
- `templates/quest_combo.html` — 공개 화면 안내 문구에서 퀘스트 페이지 담기 버튼 언급 제외
- `test_public.py` — 공개 퀘스트 통합 공략·검색 테스트
- `plan-public-quest.md`, `checklist-public-quest.md`, `context-notes-public-quest.md` (신규) — 공개 퀘스트 공략 플랜

## 2026-11-17 | c29e858

- `sync_apply.py` — `/import` 요청에 ADMIN_TOKEN 헤더 추가(11-10 게이트 도입 후 403으로 전부 실패하던 문제), 실패 항목 목록 반환
- `sync_check.py` `mark_failed` — 반영 실패 항목의 updated_at을 비워 다음 스캔에서 다시 diff로 잡히게 함
- `sync_scheduler.py` — 반영 후 실패 항목을 `mark_failed`로 표시
- `test_sync.py` (신규) — 토큰 헤더·실패 항목 재diff 테스트

## 2026-11-16 | 79480f1

- `dho_webapp.py` `refined_category_list` — 퀘스트 목록에서 보상금·선금·보고 경험치·보고 명성 열을 빼고 필요 스킬·선행 발견/퀘스트 열 표시
- `test_quest_list.py` — 퀘스트 목록 열·선행 발견/퀘스트 추출 테스트

## 2026-11-16 | 18b2cbb

- `dho_webapp.py` `attach_point_maps` — 공략 좌표가 있는 정류지에 주변 지도(좌표 점·범위 안 항구) 정보를 붙임
- `templates/_quest_stops.html` — 정류지 아래에 공략 좌표를 찍은 작은 지도 표시

## 2026-11-16 | 1963e58

- `quest_route.py` — 단계 줄에 좌표가 없으면 바로 아래 보충 줄의 '× x, y' 좌표를 바다 지점 정류지 좌표로 사용
- `test_quest_route.py` — 다음 줄 좌표·도시 단계 좌표 무시 테스트

## 2026-11-16 | 6e748d7

- `dho_webapp.py` `attach_place_maps`(← `attach_landing_images`) — 필드·던전 정류지에 입구 경로(1차 필드 등)와 경로 장소들의 필드 지도도 붙임
- `templates/_quest_stops.html` — 2차 필드 등은 "(도시 → 1차 필드 → 정류지)" 경로 표시, 지도마다 장소 이름 캡션

## 2026-11-16 | 6da5ae4

- `dho_webapp.py` `attach_landing_images` — 상륙지만이 아니라 모든 필드(도시 외곽·2차 필드 포함)·던전 정류지에 '이미지'(필드 지도) 표시

## 2026-11-16 | 5e7e1d5

- `dho_webapp.py` `attach_landing_images` — 퀘스트 공략(팝업·공략 페이지·통합 공략)의 상륙지 정류지에 상륙지 문서 '이미지' 속성 그림을 붙임
- `templates/_quest_stops.html` — 정류지 아래에 상륙지 이미지 표시

## 2026-11-16 | 51890cc

- `sell_price_app/app.py` — 자동 모드로 재작성: 0.7초마다 게임 창을 PrintWindow로 받아(앞으로 가져오지 않음) 도시 화면이면 항구 자동 선택, 매각창이면 품목을 읽어 두 번 같게 읽힌 확실한 값은 자동 저장, 처음 보는 이름·숫자만 확인 칸([확인]/[무시]), 저장 목록 두 번 클릭으로 수정
- `sell_price_app/extract.py` — 매각창 판별 `is_sell_screen`, 흰 글씨만 남겨 읽는 도시 이름 `read_city_name`
- `sell_price_app/fixtures/banner_*.png`, `sell_price_app/test_extract.py`, `sell_price_app/README.md` — 판별 테스트·사용법

## 2026-11-16 | 2493297

- `sell_price_app/extract.py` — 가격 줄 후보를 숫자가 있는 OCR 줄 전체로 넓힘(전체 OCR이 '%'를 '彊'로 읽어 피혁·밀 행이 빠지던 문제), 사전에 없는 숫자를 OCR로 추정했는지 행에 표시
- `sell_price_app/app.py` — 추정한 숫자 칸 노란 배경 + "노란 칸 숫자 확인" 안내(안내 문구 한 칸으로 합침)
- `sell_price_app/digit_templates.json` — 6으로 잘못 학습된 8 모양 바로잡음, 실사용 학습분 반영
- `sell_price_app/name_templates.json` — 실사용으로 기억한 품목명 반영
- `sell_price_app/fixtures/faru_sell.png`, `sell_price_app/test_extract.py` — 파루 표본(피혁 행·8) 회귀 테스트

## 2026-11-16 | 14a85aa

- `sell_price_app/extract.py` — 품목명 칸 글자 픽셀(흰·파란 글씨만) 기억·비교(`learn_name`/`match_name`, 겹침 0.8 이상·1px 어긋남 허용, 고친 이름은 이전 기억 대체), 품목명 칸을 가격 숫자 위치 기준으로 고정
- `sell_price_app/app.py` — 기억한 이름을 OCR보다 먼저 채우고 "기억한 이름" 표시, 저장할 때 고른 이름으로 학습
- `sell_price_app/name_templates.json` (신규) — 확인된 6개 품목(쿠엔카 타일·밀·닭·피혁·철광석·머스켓총) 글자 모양
- `sell_price_app/test_extract.py`, `sell_price_app/README.md` — 이름 기억 테스트·설명

## 2026-11-16 | 6fb2500

- `dho_webapp.py` — 교역품 매각 단가 조회 화면 `/sell-prices`(항구·문화권 선택, 교역품 이름 거르기, 저장된 데이터의 항구·문화권만 선택지)
- `templates/sell_prices.html` (신규) — 교역품·항구·문화권 링크, 100% 단가, 관측 매각가(시세), 저장 시각 표
- `templates/base.html` — 사이드바에 "교역품 매각 단가" 링크
- `test_sell_prices.py` — 조회 화면 표시·거르기·비허용 접근 테스트

## 2026-11-16 | 6b81b1e

- `sell_price_app/` (신규) — 게임 매각 화면 캡처 → 100% 매각 단가 추출 → 항구 선택 → API 저장 데스크톱 앱(tkinter, Windows OCR, 숫자 모양 사전 `digit_templates.json`, 표본 테스트 `test_extract.py`)
- `.gitignore` — 앱 개인 설정·캡처 제외
- `plan-sell-price.md`, `checklist-sell-price.md`, `context-notes-sell-price.md` (신규) — 계획·진행·결정 기록

## 2026-11-16 | 305cebd

- `dho_webapp.py` — 교역품 100% 매각 단가 테이블 `trade_sell_prices`(항구·문화권·교역품, 기동 DDL)와 API `/api/sell-prices/meta`·`/api/sell-prices`(ADMIN_TOKEN, 서버가 100% 단가·문화권 계산 후 upsert, 토큰 틀리면 403)
- `test_sell_prices.py` (신규) — 저장·덮어쓰기·문화권 조회·입력 검증·인증 테스트

## 2026-11-16 | 48a5b0d

- `dho_webapp.py` — 공략 첫 정류지가 의뢰 장소(같은 좌표 포함)가 아니면 맨 앞에 "퀘스트 수주" 자동 정류지 추가(의뢰 장소 여럿이면 첫 장소에 가장 가까운 곳), 모드 "accept"
- `templates/_quest_route_body.html`, `templates/quest_combo.html` — "수주 단계 자동 보충" 배지와 안내
- `test_quest_route.py` — 사그레스 수주(1806027), 가장 가까운 의뢰 장소(15898), 의뢰 도시 안 건물은 그대로(16023) 테스트, 올리브 납품 기대값 갱신

## 2026-11-16 | ddbde77

- `dho_webapp.py` — 일반 검색 결과(/search)의 퀘스트에도 수주 위치, 수주 위치 조회를 `quest_place_labels`로 묶어 검색 두 곳이 같이 씀
- `templates/search.html` — 퀘스트 이름 앞에 수주 위치("[리스본] 안전대책")
- `test_quest_route.py` — 일반 검색 결과 수주 위치 테스트

## 2026-11-16 | 2cb8d82

- `static/quest_cart.js`, `static/compare.js` — 검색 결과 퀘스트 수주 위치를 이름 앞에 표시("[리스본] 안전대책")

## 2026-11-16 | 1a3a29e

- `dho_webapp.py` — 이름 검색(/compare/search) 결과의 퀘스트에 수주 위치 `place`("[리스본]", 3곳 넘으면 "외 N") 추가
- `static/quest_cart.js`, `static/compare.js` — 검색 결과 퀘스트 이름 옆에 수주 위치 표시
- `test_quest_route.py` — 수주 위치 글자·같은 이름 퀘스트(안전대책) 구분 테스트

## 2026-11-15 | f8a8c9a

- `dho_webapp.py` — 퀘스트 통합 공략 `/quest/route?items=A,B`(최대 2개, 각 퀘스트 단계 순서 유지·항로+정류지 벌점 최소로 끼워 넣기), 단일 공략 계산 `quest_guide` 분리, 담기 목록 계정 저장 키 `dho-quest`
- `templates/quest_combo.html` (신규) — 통합 공략 페이지(담은 퀘스트·검색·빼기, A/B 단계 배지 동선·지도, 퀘스트별 구입처·원문)
- `templates/_quest_stops.html`, `templates/_quest_purchases.html` (신규) — 정류지 목록·구입처를 단일/통합 공략이 같이 쓰도록 분리
- `static/quest_cart.js` (신규), `templates/item.html`, `templates/base.html`, `static/user_state.js` — 퀘스트 상세 "공략 담기", 네비 "퀘스트" 개수
- `test_quest_route.py` — 끼워 넣기·순서 유지·좌표 없는 정류지·정류지 벌점·통합 공략 페이지 테스트
- `plan/checklist/context-notes-quest-combo.md` (신규) — 계획/체크리스트/결정 기록

## 2026-11-15 | 941819d

- `dho_webapp.py` — 목적지에서 전달만 하는 단순 납품 공략(구입 안내 없음)에 의뢰 장소 수주·추천 구입처 구입 단계를 자동 보충
- `templates/_quest_route_body.html` — "구입 단계 자동 보충" 배지, 보충 단계 "자동" 표시
- `test_quest_route.py` — 보충 번호 잇기, 올리브 납품(364043) 보충·구입 안내 있으면 보충 안 함 테스트

## 2026-11-15 | 0a0297f

- `dho_webapp.py` — 공략 없는 퀘스트 자동 공략(의뢰 장소 → 추천 구입처 → 목적지, 설명에 나오는 도시 인물 링크)과 준비 아이템 구입처(항로 거리순 최적 1 + 대안 2) 계산
- `templates/_quest_route_body.html` — 자동 공략 배지, 준비 아이템 구입처, 공략 없음 안내·퀘스트 설명 표시
- `test_quest_route.py` — 구입처 순위·출발지 선택·자동 공략 정류지·로즈마리 납품 테스트
- `plan/checklist/context-notes-quest-auto-guide.md` (신규) — 계획/체크리스트/결정 기록

## 2026-11-15 | 1e39724

- `dho_webapp.py` — 정보 수정 화면 저장 시 여러 줄 칸 줄바꿈(CRLF)을 LF로 통일(손대지 않은 칸이 수정본으로 저장되던 문제)
- `test_webapp_comments.py` — CRLF로 보낸 그대로의 폼이 수정본을 만들지 않는지 테스트

## 2026-11-15 | c59838b

- `quest_route.py` — 공략 좌표 `x:5680, y:4285` 표기 인식·단계 글에서 제거(붙여넣은 이미지 줄은 바로 위 단계 보충 줄)
- `build_refined_adventure.py` — 퀘스트 동선을 크롤링 원본 대신 웹앱 수정본이 반영된 정제 공략으로 생성
- `dho_webapp.py` — 정보 수정 화면에서 퀘스트 공략 저장 시 그 퀘스트 동선만 바로 다시 생성(`refresh_quest_route`)
- `templates/_quest_route_body.html` — 공략 팝업 단계 글·보충 줄·공략 원문에 위키 이미지 표시
- `test_quest_route.py` — 수정본 좌표·이미지 줄 파싱, 저장 시 동선 갱신 테스트
- `plan/checklist/context-notes-quest-route-images.md` (신규) — 계획/체크리스트/결정 기록

## 2026-11-15 | 5249b8c

- `templates/refined_form.html`, `dho_webapp.py` — 정보 수정 화면 설명·텍스트 칸에 Ctrl+V 이미지 붙여넣기(댓글 이미지 업로드 경로 재사용)
- `static/comment_paste_image.js` — 붙여넣기 대상을 `textarea`에서 `data-image-url`이 붙은 모든 입력칸으로(짧은 텍스트 칸은 `<input>`)
- `dho_webapp.py`, `templates/item.html` — 상세 페이지 설명·정제 텍스트 값에서 위키 에셋 주소 이미지 Markdown만 `<img>`로 표시(`with_images`)
- `test_webapp_comments.py` — 수정 화면 붙여넣기 속성, `with_images` 렌더링·이스케이프 테스트
- `plan/checklist/context-notes-edit-paste-image.md` (신규) — 계획/체크리스트/결정 기록

## 2026-11-15 | 95c8227

- `templates/item.html`, `static/quest_route_popup.js` — 퀘스트 상세 공략 버튼을 페이지 이동 대신 팝업으로(본문을 `?partial=1`로 처음 열 때 한 번 불러옴, 동선 보기 지도를 닫으면 공략 팝업으로 복귀)
- `templates/_quest_route_body.html`, `templates/quest_route.html`, `dho_webapp.py` — 공략 본문을 공략 페이지와 팝업이 같이 쓰는 조각으로 분리, `/quest/<id>/route?partial=1`은 본문만 응답

## 2026-11-15 | eeb2b91

- `build_wikijs_pages.py` — DB 커넥션을 autocommit으로(열린 트랜잭션이 items_core 잠금을 쥐어 webapp 기동 ALTER와 모든 조회가 멈추던 문제)

## 2026-11-15 | 8575744

- `dho_webapp.py` — 퀘스트 공략 동선 `/quest/<id>/route`(정류지 좌표: 도시·필드 입구·해역 좌표/경계 중심, 지도: 바다 항로 실선 + 항구↔바다 지점 점선, 같은 자리 점 합치기), 지도 범위 계산을 `_map_frame`으로 분리
- `templates/_produce_macros.html` — 동선 보기 팝업을 `route_map_modal` 매크로로 분리(범례는 caller, 점 색 `color`·점선 `dashes` 지원), 생산 화면 출력 변화 없음
- `templates/quest_route.html` — 퀘스트 공략 동선 페이지 신규(정류지 목록·행동 태그·지도 팝업·공략 원문)
- `templates/item.html` — 퀘스트 상세에 "공략" 버튼
- `test_quest_route.py` — 지도 함수 테스트(해역 중심 순환, 행동 태그, 같은 자리 점 합치기, 바다 지점 점선)
- `Dockerfile` — `quest_route.py` 포함(정제 재적재용)

## 2026-11-15 | a3e92ab

- `quest_route.py` — 퀘스트 공략(번호 단계 + 장소 링크) → 정류지 목록 파서 신규(연속 같은 장소 묶기, 바다 지점 좌표, 의뢰도시 → 의뢰 장소)
- `test_quest_route.py` — 공략 파서 단위 테스트 신규
- `build_refined_adventure.py` — `refined.quest_route(item_id, stops)` 적재
- `plan-quest-route.md`, `checklist-quest-route.md`, `context-notes-quest-route.md` — 퀘스트 공략 동선 계획·기록 신규

## 2026-11-15 | 8e1eb36

- `build_wikijs_pages.py` — 위키 페이지를 정제 데이터로(웹앱 상세와 같은 배치, `refined_compare_parts` 재사용, 정제 없으면 원본), 웹앱 import를 커넥션 전에
- `build_embeddings.py` — 아이템 임베딩을 정제 검색 글자(`refined.search`)로(없으면 `items_search`)
- `dho_webapp.py` — `refined_compare_parts`의 원본 속성에 이미지 포함
- `test_refined_source.py` — 정제 수정이 위키 마크다운에 반영되는지 테스트 추가
- `plan-wiki-refined.md`, `checklist-wiki-refined.md`, `context-notes-wiki-refined.md` — 위키·임베딩 정제 재생성 계획·기록 신규

## 2026-11-14 | f8757ef

- `chat/lib/dho-db.ts` — 챗봇 도구가 정제 데이터를 읽게: 이름 찾기 `refined.search`(이름 일치 우선), 상세는 정제 행 + 획득처·판매 목록(참조는 이름), 역링크 `refined.backlinks`, 지역 판매처는 정제 도시·판매 목록, 테이블 찾기·스키마에 refined 테이블(정제 테이블이 없으면 원본)
- `chat/app/api/chat/route.ts` — 정제 테이블 우선·획득_방법(획득처/판매) 구조 안내
- `plan-chat-refined.md`, `checklist-chat-refined.md`, `context-notes-chat-refined.md` — 챗봇 정제 전환 계획·기록 신규

## 2026-11-14 | 1befb65

- `refined_index.py` — 정제 데이터로 검색 글자(`refined.search`)·역링크(`refined.backlinks`) 생성 신규(원본 링크는 사용자가 그 자리 정제 칸을 고치지 않은 동안 유지), 상세 배치 규칙(`source_parts`/`attr_matches`) 이전
- `build_refined_all.py` — 정제 재적재 끝에 검색·역링크 재생성
- `dho_webapp.py` — 검색·'이 항목을 참조하는 곳'을 정제 테이블로(없거나 공개 페이지면 원본), 정제 수정 저장 때 그 항목 검색·역링크 갱신
- `Dockerfile` — `refined_index.py` 추가
- `test_refined_source.py` — 수정 → 검색·역링크 반영 테스트 추가
- `test_search.py` — 정제 검색 테이블 기준으로 비교

## 2026-11-14 | 93e9595

- `dho_webapp.py` — 생산(레시피 계획·레시피 생산·생산 담기)을 정제 데이터로: 정제 레시피(`_refined_produce_recipe`), 재료 조달(`produce_sources`: 정제 획득처·판매 목록), 장소 좌표(정제 도시·농장·필드), 레시피 상세 계획을 정제 레시피로(`refined_recipe_plan`)
- `templates/_recipe_plan.html` — 레시피 생산 계획 블록 분리(정제·원본 영역 공용) 신규
- `templates/item.html` — 정제 영역 '필요' 표 뒤에 생산 계획, 레시피도 원본 영역 접음
- `test_refined_source.py` — 정제 레시피 수정이 생산 계산·계획에 반영되는지 테스트 추가

## 2026-11-14 | 8d3b694

- `dho_webapp.py` — 비교를 정제 데이터로(`refined_compare_parts`, 상세와 같은 배치, 선박 재질 %는 정제 기본 재질), 표시 목록의 표 항목에 헤더·행 데이터 추가(`_table_entry`), 원본 행 읽기를 `load_item_rows`로 분리
- `test_refined_source.py` — 정제 수정이 비교에 반영되는지 테스트 추가

## 2026-11-14 | 28f5b1c

- `dho_webapp.py` — 판매 표 분류를 아이템 정제 정보로 '카테고리 >> 분류'(`item_classes`, 교역품은 '( 카테고리 N )'), 교역품 판매 분류순 정렬, 대문자 테이블 이름 확인 버그 수정
- `templates/item.html` — 교역품 판매 표에 분류 칸 추가·판매자 역할 칸 제거, 상인 판매 분류 칸을 '카테고리 >> 분류'로

## 2026-11-14 | 2e60f8d

- `dho_webapp.py` — 항목 상세를 원본 화면 배치 그대로 두고 값만 정제 데이터로 교체(`refined_display`, 획득처는 원본 '획득 방법' 자리에 종류별 원본 헤더 표), 안 쓰게 된 관계 목록 계산 제거
- `templates/item.html` — 정제 영역을 원본과 같은 마크업(속성 줄 + 전체 폭 표)으로
- `context-notes-refined-source.md` — 원본 배치 유지 규칙 기록

## 2026-11-14 | 442eb9f

- `refined_db.py` — 사용자 수정 칸 `refined.overrides`(재적재해도 유지) 생성·재적재 때 덮어쓰기, 매개변수 쿼리용 칸 이름 '%' 처리
- `build_refined_all.py` — 6개 그룹 전체 재적재 스크립트 신규(웹앱 파이프라인 마지막 단계)
- `refined_edit.py` — 정제 값 ↔ 수정 화면 글자 변환기 신규(참조 이름·이름#번호, 시대, 표 탭 구분, 묶음 값)
- `dho_webapp.py` — 정제 수정 화면(`refined_item_edit`, 고친 칸만 overrides 저장·정제 행 즉시 반영·되돌리기·채집 구분), 원본 수정은 `?raw=1`, 상세 '수정됨' 표시, 파이프라인에 정제 재적재, 목록 칸 이름 '%' 처리
- `templates/refined_form.html` — 정제 수정 화면 신규(기존 수정 화면과 같은 모양)
- `templates/item.html` — '수정됨' 표시, 원본 데이터의 '크롤링 원본 수정' 링크
- `Dockerfile` — 정제 모듈·재적재 스크립트 복사 추가
- `test_refined_edit.py`, `test_refined_source.py` — 값 왕복 테스트, 수정·재적재·되돌리기 흐름 테스트 신규
- `plan/checklist/context-notes-refined-source.md` — 정제 데이터 원본 전환 작업 문서 신규

## 2026-11-14 | b80daaf

- `dho_webapp.py` — 정제 목록 값(dict 목록)을 표로 표시(`_refined_table`, 레벨 묶음은 모험·교역·전투 칸으로 분리)

## 2026-11-14 | 26f8ca0

- `dho_webapp.py` — 카테고리 목록을 정제 칸 기준으로(`refined_category_list`, 정렬·검색·페이지 유지, `?view=raw` 원본 목록), 상세의 빈 값 숨김·정제가 원본보다 오래됨 안내, `/refined/<category>` 확인 페이지 제거
- `templates/item.html` — 정제 데이터를 본문으로(속성 | 값), 원본은 접힌 '원본 데이터'(레시피는 펼침)
- `templates/category.html` — 정제 칸 목록 표, '원본으로 보기'/'정제 데이터로 보기' 전환
- `templates/refined_list.html` — 삭제(목록이 대체)
- `plan/checklist/context-notes-refined-default-view.md` — 기본 화면 정제 데이터 전환 작업 문서 신규

## 2026-11-14 | 44cefb3

- `schema_draft.py` — 툴팁 아이콘 자리 '?'를 지우는 `no_tip()` 추가(구조화 값 전용, 자유 서술 제외)
- `draft_npc_schema.py`, `draft_item_schema.py`, `draft_ship_schema.py`, `draft_person_schema.py`, `draft_adventure_schema.py` — '?' 제거 적용('희귀?'→'희귀', '소비 공헌도?'→'소비 공헌도', '( ?3 )'→'( 3 )' 등)
- `draft_person_schema.py` — 부관 스킬 표를 필요 레벨·필요 능력치로 이름 붙임, 인물·스킬 그룹 규칙 확정
- `draft_adventure_schema.py` — 퀘스트 난이도(다른 페이지 참조의 첫 숫자, 4,324/5,052), 보물지도 '필드 탐색' 유지, 모험 그룹 규칙 확정
- `정제-스키마-초안-*.md` — 6개 그룹 재생성(확인 필요 0, 파싱 실패 0)
- `build_refined_person.py`, `build_refined_adventure.py` — 인물·스킬, 모험 그룹 적재 스크립트 신규(6개 그룹 전부 로컬 적재: 70개 카테고리 33,497건)
- `dho_webapp.py` — 전문 스킬·부관 스킬 표기, jsonb 키를 게임 화면 순서(모험·교역·전투, 항해장·감시 …)로 정렬

## 2026-11-14 | ce21000

- `draft_ship_schema.py` — 사용자 결정 반영('?' = 툴팁 → 버리고 최대 조타 숙련도 칸 추가, 선박재료 범위에 기대값(중간값)), 선박 그룹 규칙 확정
- `draft_person_schema.py` — '*' = 전문 스킬 반영(전문 참/거짓), 분류·호칭 효과 제안안 확정, 남은 질문 1건
- `정제-스키마-초안-선박.md`, `정제-스키마-초안-인물.md` — 재생성
- `build_refined_item.py` — 획득처 적재를 카테고리 단위로(다른 그룹 행 유지) 바꿔 선박·모험 그룹과 공유
- `build_refined_ship.py` — 선박 그룹 14개 카테고리 정제 테이블 + 획득처 적재 스크립트 신규
- `dho_webapp.py` — 범위 값('0~20 (기대 10)')·선박 스킬('스킬 (재료 + 재료)') 표기

## 2026-11-14 | 8b9183c

- `draft_item_schema.py` — 재료 셀 수량 파싱 보강(이름 속 쉼표·천 단위 쉼표는 링크 위치 기준, 수량 뒤 '*' 무시) — 아이템·선박 보고서 동일
- `draft_adventure_schema.py` — 모험 그룹 14개 카테고리 정제 스키마 초안(퀘스트 보상·필요 분해, 참조 표기에서 핵심 링크만, 교차 검증 7종) 신규
- `정제-스키마-초안-모험.md` — 모험 그룹 검증 보고서(파싱 실패 0, 확인 필요 5건) 신규

## 2026-11-14 | 7322fcb

- `draft_person_schema.py` — 인물·스킬 그룹 11개 카테고리 정제 스키마 초안(분류 기관/계열 분리, '*' 표시 링크, 스킬별 보너스 장비 역방향, 교차 검증 7종) 신규
- `정제-스키마-초안-인물.md` — 인물·스킬 그룹 검증 보고서(파싱 실패 0, 확인 필요 4건) 신규

## 2026-11-14 | 460082b

- `draft_item_schema.py` — 판매NPC 교차 검증을 `seller_pairs()`로 분리(다른 그룹 재사용, 보고서 동일), 획득처 표 모양 '해상 NPC/함대 수' 추가
- `draft_ship_schema.py` — 선박 그룹 14개 카테고리 정제 스키마 초안(분류 분리, 성능 칸, 선박 스킬·건조 도시, 교차 검증 5종) 신규
- `정제-스키마-초안-선박.md` — 선박 그룹 검증 보고서(파싱 실패 0, 확인 필요 4건) 신규

## 2026-11-14 | b2dd2ea

- `dho_webapp.py`, `templates/item.html` — 정제 패널에 획득처 표, jsonb 값 표기 정리(재료·생산품·스킬 수치·판매 이력), 공개 페이지에서 정제 화면 숨김
- `plan/checklist/context-notes-refined-world.md` — 아이템 그룹 적재 단계 추가

## 2026-11-14 | 42b2b85

- `build_refined_item.py` — 아이템 그룹 15개 카테고리 정제 테이블 + 획득처(`item_acquisitions`, 채집 구분 사용자 값 유지) 적재 스크립트 신규

## 2026-11-14 | a682c75

- `draft_item_schema.py` — 레시피 생산 획득처를 레시피 생산품과 합침('원본 표에 없음' 표시 841건), 아이템 그룹 규칙 확정(확인 필요 0)
- `정제-스키마-초안-아이템.md` — 재생성

## 2026-11-14 | 7915f2f

- `draft_item_schema.py` — 2차 결정 반영(곤봉 지팡이 원본 분류 유지, 장비효과 → 장비 목록 역방향 생성, 랭크 없는 지역 획득도 채집/조달), 남은 질문 1건
- `정제-스키마-초안-아이템.md` — 재생성

## 2026-11-14 | 30c4778

- `draft_item_schema.py` — 아이템 사용자 결정 반영(원 가격 유지, '?' 원문, 필요 명성, 채집/조달 + 채집 구분 칸), 남은 질문 4건으로 정리
- `정제-스키마-초안-아이템.md` — 재생성

## 2026-11-14 | aa75d09

- `draft_item_schema.py` — 아이템 그룹 15개 카테고리 정제 스키마 초안(기본 속성·관계, 획득처 19종 통합, 교차 검증 5종) 신규
- `정제-스키마-초안-아이템.md` — 아이템 그룹 검증 보고서(파싱 실패 0, 확인 필요 7건) 신규
- `plan/checklist/context-notes-data-structure.md` — 아이템 그룹 단계 추가

## 2026-11-14 | cbd7cbd

- `dho_webapp.py`, `templates/item.html` — 도시 '상인 판매'(교역품 외, 판매NPC별), 판매NPC 판매 품목 표, 판매 표가 있으면 중복 '판매 품목' 관계 숨김, 선행 조건·준비 아이템 표기 정리
- `plan/checklist/context-notes-refined-world.md` — NPC 그룹 적재 단계 추가

## 2026-11-14 | c09d51f

- `draft_npc_schema.py` — 판매NPC 판매 행 계산을 `sale_items()`로 분리(판매자 id·소속 도시 추가, 보고서 결과 동일)
- `build_refined_npc.py` — NPC 그룹 5개 카테고리 정제 테이블 + 판매NPC 판매 전체(`npc_sales`) 적재 스크립트 신규

## 2026-11-14 | c046311

- `dho_webapp.py` — 정제 계층 확인 화면: 항목 상세 '정제 데이터' 패널(정제 값·원본 값·관계·도시 교역품 판매), `/refined/<category>` 전체 표 라우트
- `templates/item.html`, `templates/category.html` — 정제 데이터 패널, '정제 데이터 보기' 버튼
- `templates/refined_list.html` — 정제 테이블 카테고리 전체 표 템플릿 신규
- `checklist/context-notes-refined-world.md` — 적재 결과·타입 결정 기록

## 2026-11-14 | c2f52bb

- `schema_draft.py` — 원본 항목 로더(`load_items`)·그룹 카테고리 조회·관계 링크 추출을 함수로 분리(보고서 결과 동일)
- `draft_world_schema.py` — 교역품 판매 합집합 계산을 `merge_trade_sales()`로 분리(보고서 결과 동일)
- `refined_db.py` — 확정 규칙을 로컬 Postgres `refined` 스키마 파생 테이블로 적재하는 공용 엔진 신규
- `build_refined_world.py` — 세계 그룹 11개 카테고리 정제 테이블 + 도시 교역품 판매(`city_trade_sales`) 적재 스크립트 신규
- `plan/checklist/context-notes-refined-world.md` — 세계 그룹 정제 테이블 + 웹앱 확인 작업 문서 신규

## 2026-11-14 | 52e62f6

- `draft_npc_schema.py` — 사용자 결정 반영: 교환 대가 확정, '?' 표기 원문 유지(특징 필드), 갑판전 '불가능'만 기록, 같은 이름 가나돌 단계 표시(선행 조건 순서), 가나돌 이미지 유지
- `정제-스키마-초안-NPC.md` — 확인 필요 0건으로 재생성

## 2026-11-14 | 1e4e7eb

- `draft_npc_schema.py` — NPC 그룹 5개 카테고리 정제 스키마 초안(기본 속성·관계, 판매 품목 거래 수단별 정리, 세계 그룹과 교차 검증) 신규
- `정제-스키마-초안-NPC.md` — NPC 그룹 초안 검증 보고서 (확인 필요 5건)
- `plan-data-structure.md`, `checklist-data-structure.md`, `context-notes-data-structure.md` — 3단계(NPC 그룹) 추가

## 2026-11-14 | 6af246b

- `schema_draft.py` — 그룹별 정제 스키마 초안이 공유하는 헬퍼·파싱 규칙(eras/price/amount)·보고서 엔진(build_report) 분리, 판매NPC 위치를 링크 경로로 해석하는 `npc_location()` 추가
- `draft_world_schema.py` — 공용 모듈 사용으로 정리, 판매NPC 장소 해석을 이름 접두 규칙에서 링크 경로(마지막 링크 = 위치)로 교체(보고서 결과 동일)

## 2026-11-14 | d58699a

- `draft_world_schema.py` — 기 없이 세기만 있는 시대를 정상 값으로 처리(표시 'N세기'), 확인 필요 0건으로 세계 그룹 규칙 확정
- `정제-스키마-초안-세계.md` — 재생성

## 2026-11-14 | 99e4719

- `draft_world_schema.py` — 시대 파싱 규칙 `eras()` 추가((세기, 기) 목록, 여러 시대·특수 시대 지원), 역사적사건·교역품 판매에 적용, 가격 없음 유지 결정 반영
- `정제-스키마-초안-세계.md` — 시대 목록 표시로 재생성

## 2026-11-14 | 4b5364d

- `draft_world_schema.py` — 도시 교역품 판매 관계(판매NPC + 도시 표 합집합, 역할 '교역품 상인', 가격 정수 저장·'N 두캇' 표시, 발전도/투자/공헌도 조건) 추가, 결정 사항 갱신
- `정제-스키마-초안-세계.md` — 교역품 판매 섹션 추가, 정기선 비용 두캇 표시로 재생성

## 2026-11-14 | 2a7460f

- `draft_world_schema.py` — 사용자 결정 반영(NPC 본거지 국가·오스만 국가 플래그 수동 보정, 시설 비고), 판매NPC 장소 해석을 '입구 도시 + 내륙 도시'까지 처리하도록 수정
- `정제-스키마-초안-세계.md` — 결정 사항 / 남은 확인 3건으로 재생성

## 2026-11-14 | 52b7af9

- `draft_world_schema.py` — 세계 그룹 11개 카테고리 정제 스키마 초안(기본 속성·파싱 규칙·관계)을 원본에 적용해 검증하는 스크립트 신규
- `정제-스키마-초안-세계.md` — 세계 그룹 초안 검증 보고서 (파싱 결과, 교차 검증 7종, 샘플, 확인 필요 7건)
- `plan-data-structure.md`, `checklist-data-structure.md`, `context-notes-data-structure.md` — 2단계(세계 그룹 초안) 추가

## 2026-11-14 | 19be8fa

- `data_structure_report.py` — 원본 계층을 분석해 카테고리 그룹 → 카테고리 → 속성/표 구조 보고서를 생성하는 스크립트 신규
- `데이터-구조-현황.md` — 70개 카테고리 구조 보고서 (속성 보유율·값 형태·표 헤더 구성·링크 대상)
- `plan-data-structure.md`, `checklist-data-structure.md`, `context-notes-data-structure.md` — 데이터 구조 정리 계획 문서 신규

## 2026-11-14 | fe276b8

- `chat/app/api/chat/route.ts` — 1단계(gpt-5-mini) 텍스트를 화면 스트림에서 제외(도구 호출만 표시), 사용자에게 되묻지 말라는 규칙 추가
- `chat/lib/dho-db.ts`, `chat/app/api/chat/route.ts` — 해역/지역/도시 키워드 + 품목 분류로 판매 NPC·품목을 찾는 `find_sellers_by_area` 도구 추가(`sellerNpc__판매 아이템` 기준, 수도 교역소 포함)
- `plan-chat-quality.md`, `checklist-chat-quality.md`, `context-notes-chat-quality.md` — 챗봇 품질 개선 계획 문서 신규

## 2026-11-13 | 18d174c

- `chat/app/api/chat/route.ts` — 2단계 DeepSeek를 `name: "deepseek"` + `.chat()`(Chat Completions)으로 호출해서, 두 번째 질문부터 OpenAI가 DeepSeek itemId를 거부하던 문제(대화 이어가기 불가) 수정

## 2026-11-13 | 54ebb9a

- `dho_webapp.py` — 게임 계정 저장 후 서버별 탭으로 돌아가는 미사용 분기 제거 (서버별 탭은 조회 전용)
- `test_game_accounts.py`, `context-notes-game-accounts.md` — 위 변경 반영

## 2026-11-13 | 13a3bf5

- `dho_webapp.py` — 게임 계정 관리: `game_accounts`·`game_characters` 테이블, 계정·캐릭터 추가/수정/삭제 라우트(본인 소유만), `/settings/account` 계정별·서버별 조회
- `templates/settings.html` — 계정 관리 페이지: 계정별/서버별 탭, 계정 추가 폼, 계정 카드(서버별 캐릭터·캐릭터 추가·수정·삭제), 서버별 캐릭터 표
- `test_game_accounts.py` — 게임 계정 CRUD·입력 검증·다른 사용자 차단·탭 조회 테스트
- `plan-game-accounts.md`, `checklist-game-accounts.md`, `context-notes-game-accounts.md` — 게임 계정 관리 기획·체크리스트·결정 노트

## 2026-11-13 | a02ff7e

- `dho_webapp.py` — 사용자 목록 페이지(`/settings/users`) 추가: 로그인으로 생성된 계정의 이메일·이름·권한·가입·마지막 로그인 (최근 로그인순)
- `templates/settings.html` — 설정 사이드바에 "사이트 관리 > 사용자" 메뉴와 사용자 목록 표 추가
- `test_user_settings.py`, `test_public.py` — 사용자 목록 표시·게이트 경로 테스트 추가

## 2026-11-13 | 292bbbc

- `dho_webapp.py` — 빈 계정 관리 페이지(`/settings/account`) 추가, `/settings` 진입 시 계정 관리로 리다이렉트
- `templates/settings.html` — 사이드바 계정 관리 그룹에 "계정 관리" 링크, 계정 관리 섹션("준비 중입니다.") 추가
- `test_user_settings.py`, `test_public.py` — 계정 관리 페이지 리다이렉트·게이트 경로 반영

## 2026-11-13 | 1bbd0a2

- `dho_webapp.py` — 설정을 메뉴별 페이지로 분리(`/settings/produce`, `/settings/search`), `/settings`는 생산 설정으로 리다이렉트, 저장 후 해당 메뉴 페이지로 복귀
- `templates/settings.html` — 사이드바 메뉴를 앵커 대신 하위 페이지 링크(현재 메뉴 active)로, 선택한 메뉴의 카드만 표시
- `templates/base.html` — ⚙ 버튼이 설정 하위 페이지에서도 active로 표시
- `templates/_produce_macros.html` — 생산 페이지의 "설정에서 변경" 링크를 생산 설정 페이지로
- `test_user_settings.py`, `test_public.py` — 설정 하위 페이지 분리 테스트 추가·경로 갱신

## 2026-11-13 | 5e51749

- `templates/base.html` — 사이드바 카테고리 메뉴를 `sidebar_nav` 블록으로 감싸 페이지별로 덮어쓸 수 있게 함
- `templates/settings.html` — 설정 페이지 사이드바를 계정 관리(비어 있음) / 생산(생산 동선) / 검색 결과(검색 결과 정렬 순서) 메뉴로 교체, 각 카드에 앵커 id 추가

## 2026-11-11 | 089a4b4

- `templates/base.html` — Google Fonts에서 Noto Sans KR(400·500·700) 로드
- `static/style.css` — 기본 폰트를 Noto Sans KR로 지정 (Spacelab Open Sans 대체)

## 2026-11-11 | ce6b2dd

- `templates/base.html` — 네비바를 Spacelab 파란 그라데이션(`bg-primary` + `data-bs-theme="dark"`)으로, 네비바 버튼을 `btn-secondary`로 변경
- `templates/*.html`, `static/*.js` — `btn-outline-*` 버튼을 꽉 찬 버튼으로 일괄 변경 (검색 결과 필터 토글 `btn-check` 라벨은 유지)
- `templates/item.html`, `static/compare.js`, `static/produce_cart.js` — 비교·생산 담기 토글을 안 담김 `btn-secondary` / 담김 `btn-primary`로 구분

## 2026-11-11 | 6ccecfb

- `templates/base.html` — OS 연동 라이트/다크 자동 전환 제거, 라이트 테마로 고정

## 2026-11-11 | 46bb0ba

- `templates/base.html` — Bootstrap 기본 CSS를 Bootswatch Spacelab 테마로 교체
- `claude_logs/bootswatch-spacelab-테마-적용.md` — 세션 로그(신규)

## 2026-11-11 | 7a6a3af

- `checklist-ga4-events.md`, `claude_logs/ga4-이벤트.md` — 배포 결과 기록

## 2026-11-11 | 9240a84

- `static/compare.js`, `static/produce_cart.js`, `static/share.js` — 공개 페이지 GA4 이벤트 `compare_add`·`produce_add`·`share` 전송
- `templates/item.html` — 비교·생산 담기 버튼에 이벤트용 이름·분류 data 속성
- `test_public.py` — 담기 버튼 data 속성 확인
- `plan/checklist/context-notes-ga4-events.md`, `claude_logs/ga4-이벤트.md` — GA4 이벤트 플랜·노트(신규)

## 2026-11-11 | fb60781

- `checklist-ship-skill-headers.md`, `claude_logs/선박-스킬-머리글.md` — 위키 청크 전체 재생성 결과 기록

## 2026-11-11 | 7360686

- `build_wiki_chunks.py` — 바뀐 위키 문서를 Wiki.js `pages.hash` 대신 제목+본문 md5로 감지(hash는 내용이 바뀌어도 그대로라 갱신이 청크에 반영되지 않았음)

## 2026-11-11 | 5c1a45d

- `checklist/context-notes-ship-skill-headers.md`, `claude_logs/선박-스킬-머리글.md` — 운영 적용 결과와 위키 청크 변경 감지 문제 기록

## 2026-11-10 | c54ef8a

- `build_structured_db.py` — 원본 선박 스킬 표의 한 칸 밀린 머리글(돛…c5)을 스킬·돛·포문·선박 재료 1·2로 바로잡는 `fix_shifted_headers`
- `fix_ship_skill_headers.py` — 저장된 선박 스킬 표 머리글을 고치는 일회성 스크립트(신규), `Dockerfile`에 포함
- `test_structured_parse.py` — 머리글 바로잡기 테스트(신규)
- `plan-ship-skill-headers.md`, `checklist-ship-skill-headers.md`, `context-notes-ship-skill-headers.md`, `claude_logs/선박-스킬-머리글.md` — 작업 문서

## 2026-11-10 | 63ce80b

- `claude_logs/공개-레시피-검색.md` — NAS 배포·운영 확인 기록

## 2026-11-10 | 57e9172

- `dho_webapp.py`, `templates/category.html` — 카테고리 목록 이름 검색(`q`, 공개 레시피 목록 포함), 정렬·페이지 이동에 검색어 유지
- `test_public.py` — 레시피 목록 검색 테스트
- `context-notes-public-page.md`, `claude_logs/공개-레시피-검색.md` — 작업 기록

## 2026-11-10 | 33e790d

- `checklist-share-link.md`, `claude_logs/결과-공유-링크.md` — 저장 결과 공유 NAS 배포·운영 확인 기록

## 2026-11-10 | 62fcef8

- `dho_webapp.py` — 저장 결과 화면에서 보고 있는 버전 공유(`saved_version_id`, 공개 화면 저장분은 저장 결과 그대로), `shared_results.computed_at`
- `templates/saved_view.html`, `static/share.js` — 저장 결과 화면 공유하기 버튼
- `templates/share_view.html` — 계산 시각을 `computed_at` 기준으로 표시
- `test_public.py` — 저장 결과 공유 테스트
- `checklist-share-link.md`, `context-notes-share-link.md`, `claude_logs/결과-공유-링크.md` — 작업 기록

## 2026-11-10 | c27752f

- `checklist-ga4.md`, `claude_logs/ga4-공개페이지.md` — NAS 배포·운영 확인 기록

## 2026-11-10 | 2042d25

- `dho_webapp.py`, `templates/base.html` — Google Analytics 4(gtag)를 외부 공개 페이지(/public)에만 붙임(`GA_MEASUREMENT_ID`)
- `test_public.py` — GA4가 공개 페이지에만 붙는지 테스트
- `plan-ga4.md`, `checklist-ga4.md`, `context-notes-ga4.md`, `claude_logs/ga4-공개페이지.md` — 작업 문서

## 2026-11-10 | 182cf20

- `checklist-share-link.md`, `claude_logs/결과-공유-링크.md` — NAS 배포·운영 확인 기록

## 2026-11-10 | 3f05d62

- `dho_webapp.py` — 결과 공유 링크: `shared_results` 테이블, `POST /public/share`(공개 화면 기준 스냅샷 저장, 같은 결과 재사용, 시간당 한도·크기 상한), `GET /public/s/<token>` 공유 페이지
- `templates/share_view.html`, `static/share_view.js` — 읽기 전용 공유 페이지(신규)
- `templates/_save_bar.html`, `static/share.js` — 공유하기 버튼과 주소 표시·복사(share.js 신규)
- `static/compare.js`, `static/produce_cart.js`, `static/route_check.js` — 공유 스냅샷 안에서는 작업 목록·정류지 체크를 건드리지 않음
- `templates/produce.html`, `templates/produce_cart.html` — 입력 안내문에 `data-input-hint`(공유 화면에서 숨김)
- `test_public.py` — 공유 테스트 추가
- `plan-share-link.md`, `checklist-share-link.md`, `context-notes-share-link.md`, `claude_logs/결과-공유-링크.md` — 작업 문서

## 2026-11-10 | f8ad1e7

- `checklist-public-page.md`, `claude_logs/외부-공개-페이지.md` — NAS 배포·운영 확인 기록

## 2026-11-10 | 6c8b1d4

- `dho_webapp.py` — 외부 공개 페이지 Blueprint(`/public`: 홈·비교·생산·레시피 목록/상세/생산 계획·저장 목록), 공개 화면 링크를 `/public` 주소로 바꾸는 `DhoFlask.url_for`, 항목 링크 `item_link`(공개 화면은 레시피만 링크), 저장 종류 `save_kind`, `/public` 밖은 허용 계정 전용 게이트
- `templates/public_index.html` — 공개 페이지 첫 화면(신규)
- `templates/base.html` — 공개 화면용 상단 메뉴, 사이드바 숨김
- `templates/item.html`, `templates/compare.html`, `templates/_produce_macros.html`, `templates/category.html` — 항목 링크를 `item_anchor`로, 공개 화면에서 편집·댓글·설정 링크 숨김
- `test_public.py` — 공개 페이지·게이트 테스트(신규)
- `test_auth.py`, `test_saved.py`, `test_user_settings.py`, `test_webapp_comments.py` — 기존 webapp 허용 계정 전용에 맞게 조정
- `plan-public-page.md`, `checklist-public-page.md`, `context-notes-public-page.md`, `claude_logs/외부-공개-페이지.md` — 작업 문서

## 2026-11-10 | 15f6190

- `dho_webapp.py`, `templates/base.html`, `templates/item.html`, `templates/_produce_macros.html`, `test_auth.py`, `test_user_settings.py`, `test_webapp_comments.py` — 외부 공개 범위 게이트(169cc86) 되돌림
- `checklist-public-gate.md`, `context-notes-public-gate.md`, `claude_logs/외부-공개-범위-제한.md` — 되돌림 기록

## 2026-11-10 | 78b3f59

- `checklist-public-gate.md`, `claude_logs/외부-공개-범위-제한.md` — NAS 배포·운영 확인 기록

## 2026-11-10 | 169cc86

- `dho_webapp.py` — 외부 공개 범위 게이트(`PUBLIC_ENDPOINTS` + `before_request`): 허용 계정 외에는 비교·생산·레시피 생산 계획, 목록·상세 열람, 로그인·저장 목록만 허용
- `templates/base.html`, `templates/item.html`, `templates/_produce_macros.html` — 비허용 사용자에게 검색창·설정·chat.ai·댓글 폼·설정 링크 숨김
- `test_auth.py`, `test_user_settings.py`, `test_webapp_comments.py` — 게이트 테스트 추가, 설정·댓글 테스트를 허용 계정 기준으로 조정
- `plan-public-gate.md`, `checklist-public-gate.md`, `context-notes-public-gate.md`, `claude_logs/외부-공개-범위-제한.md` — 작업 문서

## 2026-11-10 | f0ca057

- `claude_logs/챗봇-로그인-후-404-수정.md` — NAS 배포 확인 기록

## 2026-11-10 | 5f568e0

- `chat/proxy.ts` — 비로그인 안내의 "로그인하기" 복귀 경로를 `/chat-ai` → `/assistant`로 수정(로그인 후 nginx `/chat` 접두어 매칭으로 chat 컨테이너에 가서 404 나던 문제)

## 2026-11-09 | 8dafe6e

- `checklist-webapp-comments.md`, `context-notes-webapp-comments.md`, `claude_logs/webapp-댓글-소유권-전환.md` — NAS 배포·기존 댓글 2건 이전 기록

## 2026-11-09 | 1cd3f7d

- `wiki_comments.py` — 위키 댓글 수정/삭제(봇), wikidb 접근(`WikiDb`), webapp·위키 댓글 병합(`merge_comments`), webapp 댓글 → 위키 사본 동기화(`sync_comment`, 행 잠금), 최소 2자 검사
- `dho_webapp.py` — `item_comments` 테이블(webapp 댓글 원본), 댓글 작성을 webapp 저장 + 봇 사본으로 변경, 본인 댓글 수정/삭제 라우트, 항목 페이지 병합 목록과 미반영 댓글 백그라운드 재시도
- `templates/item.html` — 댓글 카드: 본인 댓글 수정/삭제, "위키 미반영"·"위키" 배지, 위키 조회 실패 시에도 webapp 댓글 표시
- `setup_wiki_comment_bot.py` — 봇 권한에 `manage:comments` 추가
- `migrate_wiki_bot_comments.py` (신규) — 봇이 직접 올렸던 위키 댓글을 webapp 댓글로 이전(멱등)
- `Dockerfile` — 이전 스크립트 포함
- `test_wiki_comments.py`, `test_webapp_comments.py` (신규) — 병합·수정/삭제·동기화·권한 테스트
- `plan-webapp-comments.md`, `checklist-webapp-comments.md`, `context-notes-webapp-comments.md` (신규), `claude_logs/webapp-댓글-소유권-전환.md` (신규) — 계획/체크리스트/결정/세션 기록

## 2026-11-09 | def745a

- `checklist-letsencrypt.md`, `context-notes-letsencrypt.md`, `claude_logs/웹앱-속도-저하-진단.md` — 회색 구름 전환 완료와 속도 측정 결과 기록

## 2026-11-09 | 9e3e754

- `plan-letsencrypt.md`, `checklist-letsencrypt.md`, `context-notes-letsencrypt.md` (신규) — Let's Encrypt 와일드카드 인증서 전환 계획/체크리스트/결정 기록
- `claude_logs/웹앱-속도-저하-진단.md` — Let's Encrypt 인증서 교체 기록

## 2026-11-09 | 94357e7

- `dho_webapp.py` — 검색 `get_search_results`를 카테고리별 반복 쿼리(N+1)에서 윈도 함수(`COUNT/ROW_NUMBER OVER PARTITION BY category`) 단일 쿼리로 변경, 라벨도 조인으로 함께 조회. 짧은 검색어 2~5초 → 0.2~0.3초
- `test_search.py` (신규) — 검색 결과 묶음(건수 합계, 카테고리당 상위 30건, more, 라벨) 테스트
- `plan-search-n1.md`, `checklist-search-n1.md`, `context-notes-search-n1.md` (신규) — 계획/체크리스트/결정 기록
- `claude_logs/웹앱-속도-저하-진단.md` — 검색 N+1 단일화 결과 기록

## 2026-11-09 | b5ea941

- `claude_logs/웹앱-속도-저하-진단.md` — 웹앱 속도 저하 원인 진단(Cloudflare LAX 라우팅, 검색 N+1 쿼리) 및 다음 작업 기록

## 2026-11-08 | ac32e81

- `templates/compare.html` — 최대값 대비 낮은 차이(▼n) 표시 색을 빨강에서 파랑(`text-primary`)으로

## 2026-11-08 | 1dd539b

- `dho_webapp.py` — 정적 파일 주소에 `?v=<수정 시각>` 자동 부여(`url_defaults`). 정적 파일 4시간 캐시 때문에 배포 후에도 옛 `compare.js`가 쓰여 재질 선택이 동작하지 않던 문제

## 2026-11-08 | ff62505

- `compare.py` — 선박 기본 재질 바꾸기: `parse_material_choices`, `ship_material_id`, `group_materials`, `apply_material`(내구도/세로돛/가로돛을 `표시값 × 새 재질% ÷ 원래 재질%`로 환산, 원래 값은 `orig`로 보존)
- `dho_webapp.py` — `/compare`에 `materials=<선박id>:<재질id>` 파라미터, 선박 기본 재질(shipBaseMaterial) 97종 로드
- `templates/compare.html` — 선박별 재질 선택(효과별 optgroup), 환산된 칸에 "(원래 n)" 표시, 모바일에서 항목 칸 줄바꿈
- `static/compare.js` — 재질 변경 시 URL 갱신, 항목 추가/빼기 때 남은 선박의 재질 선택 유지
- `test_compare.py` — 재질 환산·그룹·파라미터 파싱 테스트
- `plan-compare-material.md`, `checklist-compare-material.md`, `context-notes-compare-material.md` (신규) — 계획/체크리스트/결정 기록

## 2026-11-08 | 2cfbbf8

- `wiki_comments.py`, `dho_webapp.py` — 댓글 이미지 업로드 `POST /<category>/<id>/comments/image`: 댓글봇이 문서별 에셋 폴더(`dho/<category>/<id>/`)에 올리고 절대 주소 Markdown 반환(png/jpeg/gif/webp, 5MB)
- `static/comment_paste_image.js` (신규), `templates/item.html`, `static/style.css` — webapp 댓글 입력칸 Ctrl+V 이미지 붙여넣기, 댓글 이미지 폭 제한
- `static/wiki_paste_image.js` — 위키 보기 페이지 댓글 입력칸에서도 이미지 붙여넣기(사용자 본인 권한, 절대 주소)
- `install_wiki_refine.py` — injectBody 블록에 `wiki_paste_image.js` 추가
- `setup_wiki_comment_bot.py` — 댓글봇 권한에 `read:assets`, `write:assets` 추가
- `test_wiki_comments.py` — 폴더 이름·파일명·업로드 테스트

## 2026-11-08 | d8c9b52

- `wiki_comments.py` (신규) — Wiki.js 댓글 조회(비인증)·봇 계정 댓글 작성 GraphQL 클라이언트
- `dho_webapp.py`, `templates/item.html` — 항목 페이지에 위키 문서 링크(위키 버튼), 하단 위키 댓글 목록, Google 로그인 사용자 댓글 작성(`POST /<category>/<id>/comments`, 봇으로 올린 뒤 wikidb에서 작성자 이름을 webapp 사용자로 변경)
- `setup_wiki_comment_bot.py` (신규) — Wiki.js 댓글봇 그룹(읽기+댓글 쓰기)·봇 계정 멱등 생성
- `.env.example`, `Dockerfile` — `WIKI_COMMENT_BOT_EMAIL`/`WIKI_COMMENT_BOT_PASS` 추가, 새 모듈 이미지 포함
- `test_wiki_comments.py` (신규) — 댓글 조회/작성 응답 처리 테스트

## 2026-11-08 | fdaadba

- `wiki_refine.py` — AI 다듬기 지시문: 링크 규칙의 중복 문장 제거, 정보 정리형(표)·설명·팁형 예시 추가

## 2026-11-08 | a95ee30

- `wiki_refine.py`, `dho_webapp.py` — Wiki.js AI 다듬기를 로그인 사용자 전체가 아니라 편집 그룹(`WIKI_EDITOR_GROUPS`, 기본 Administrators·편집자)만 쓰게 제한(Google 자가 가입 대비)
## 2026-11-08 | ef3a07b

- `chat/proxy.ts` (신규) — chat 접근 제한: webapp `/auth/check`로 세션 확인, 허용 이메일만 통과, 비로그인·비허용은 안내 화면(API는 JSON 401/403)
- `dho_webapp.py` — `GET /auth/check`(200 허용, 401 비로그인, 403 비허용)
- `docker-compose.yml` — chat에 `WEBAPP_INTERNAL_URL` 추가
- `test_auth.py` — `/auth/check` 테스트

## 2026-11-08 | 2ef3717

- `dho_webapp.py` — 저장 목록: `saved_results`/`saved_versions` 테이블, 서버에서 결과 블록을 떠 저장(`render_snapshot`), 새로 저장·새 버전·같은 입력 재계산·이름 변경·삭제·항로 체크 저장 경로, 시각 표시 `kst` 필터
- `templates/saved_list.html`, `templates/saved_view.html`, `templates/_save_bar.html` (신규) — 저장 목록, 저장 항목 보기(버전 선택), 생산 담기·레시피 생산·비교 페이지 저장 막대
- `static/saved_view.js` (신규) — 저장 화면의 계산 폼을 원래 페이지로(`saved=<id>`)
- `static/route_check.js` — 저장 화면에서는 정류지 체크를 저장 항목(계정)에 저장
- `static/compare.js`, `static/produce_cart.js`, `static/style.css` — 저장 화면에서는 작업 목록을 건드리지 않고 빼기·검색 숨김
- `templates/base.html` — 결과 블록 표시, 저장 막대, 저장 목록 메뉴
- `templates/produce.html`, `templates/produce_cart.html`, `templates/_produce_macros.html` — 저장 위치 안내 문구(계정/브라우저/저장 항목)
- `test_saved.py` (신규) — 저장 목록 테스트 7개

## 2026-11-08 | 586d6ca

- `dho_webapp.py` — `user_client_state` 테이블, `PUT /me/state/<key>`(더 최신 값만 반영), 페이지에 로그인 사용자 목록 심기
- `static/user_state.js` (신규) — 작업 중 목록을 브라우저·계정 중 최신 쪽으로 맞추고 바뀌면 업로드, 로그아웃 시 브라우저 목록 비우기
- `static/compare.js`, `static/produce_cart.js`, `templates/base.html` — 계정 동기화 연결
- `test_user_settings.py` — 목록 동기화 API 테스트 3개
## 2026-11-08 | 54d4212

- `dho_webapp.py` — `user_settings` 테이블, 로그인 사용자별 검색 정렬·정박 페널티·생산 출발/도착지 저장(전역 설정은 기본값으로 유지), `/settings` 저장은 로그인 필요
- `templates/settings.html` — 비로그인 시 안내 문구와 읽기 전용
- `test_user_settings.py` (신규) — 사용자별 설정 테스트 6개
## 2026-11-08 | 8f354b1

- `dho_webapp.py` — 기동 시 테이블 생성을 advisory lock으로 직렬화(gunicorn 워커 동시 기동 시 SERIAL 시퀀스 충돌로 워커가 죽던 문제)

## 2026-11-08 | bb38d9f

- `dho_webapp.py` — Google 로그인(`/login`, `/auth/callback`, `/logout`), `users` 테이블, 허용 이메일만 항목 편집·신규·링크 등록(ADMIN_TOKEN 요청은 통과), ProxyFix·세션 쿠키 설정
- `templates/base.html`, `templates/category.html`, `templates/item.html` — 로그인/로그아웃 버튼, 편집 버튼은 허용 사용자에게만 표시
- `requirements.txt` — Authlib 추가
- `test_auth.py` (신규) — 로그인 세션·편집 권한 테스트 9개
- `plan/checklist/context-notes-google-login.md` (신규) — Google 로그인과 사용자별 데이터 플랜과 결정 기록

## 2026-11-05 | 29cf908

- `static/produce_form.js` (신규) — 생산 페이지 입력 처리: 값을 바꿔도 제출하지 않고 같은 재료 행 동기화, 창고 자동 채우기 조건, 재계산 버튼 강조
- `static/city_picker.js` — 도시를 골라도 바로 계산하지 않고 값과 버튼 글자만 변경
- `static/produce_cart.js` — 빼기·레시피 추가 시 재계산 전 입력값도 유지
- `templates/_produce_macros.html`, `templates/produce.html`, `templates/produce_cart.html` — 자동 계산 제거, 재계산 버튼을 입력 구역마다 배치

## 2026-11-05 | bd09564

- `templates/_produce_macros.html` — 도시 선택 팝업: 빠른 선택 버튼 "마르세유"를 원본 도시명 "마르세이유"로, 검색 별칭 제거

## 2026-11-05 | 9f6a5e6

- `static/city_picker.js` (신규) — 도시 선택 팝업(빠른 선택 버튼, 검색, 목록 클릭)
- `templates/_produce_macros.html` — 출발·도착 도시와 싣는 도시를 드롭다운에서 팝업으로 변경

## 2026-11-05 | 850d722

- `produce_cargo.py` (신규) — 동선을 따라 구매·중간 제작 시 창고 적재량 계산, 슬롯 비율 나누기
- `test_produce_cargo.py` (신규) — 적재 계산 단위 테스트 15개
- `dho_webapp.py` — 생산 담기: 교역품이 창고를 넘으면 초과량 벌점으로 동선 선택, 구입처 없는 재료의 싣는 도시(`join_at_`)
- `templates/_produce_macros.html`, `templates/produce_cart.html` — 정류지별 제작·출항 적재량, 슬롯별 구매량, 못 끝내는 제작 안내, 싣는 도시 선택
- `Dockerfile` — `produce_cargo.py` 복사 추가
- `plan/checklist/context-notes-cargo-craft.md` — 창고 초과 중간 제작 플랜과 결정 기록

## 2026-11-05 | fde9c54

- `dho_webapp.py` — 생산 동선: 상위 후보를 지역 탐색(도시 빼기·교체·합치기, 옮기기, 구간 뒤집기)으로 다듬기
- `plan/checklist/context-notes-route-improve.md` — 생산 동선 개선 플랜과 결정 기록

## 2026-11-05 | 1fd0837

- `templates/search.html` — 토글을 꺼도 상단 전체 건수는 그대로 유지

## 2026-11-05 | cf0ff3e

- `templates/search.html` — 검색 결과 카테고리 태그를 토글로 변경, 끄면 해당 결과 숨김·전체 건수 갱신

## 2026-11-01 | 5afc966

- `templates/_produce_macros.html` — 페이지 안 동선 지도를 "동선 보기" 버튼 + 팝업으로, 확대/축소 버튼·안내
- `static/route_map.js` (신규) — 팝업 지도 끌기 이동, 휠·두 손가락·더블클릭·버튼 확대/축소, 점·글자 화면 크기 유지
- `dho_webapp.py` — 동선 지도 배경을 양옆 한 장씩 더, 이동 범위(bounds)
- `checklist/context-notes-route-map.md` — 동선 보기 팝업 결정 기록

## 2026-11-01 | d391065

- `build_sea_distances.py` — 장소 쌍별 바다 경로(Douglas-Peucker로 줄임) `sea_paths.json`과 동선 지도 배경 `static/worldmap_route.png`도 생성
- `sea_paths.json`, `static/worldmap_route.png` (신규) — 경로 22,366개, 바다·육지·해안선 배경
- `dho_webapp.py` — 경로 로드(2바이트 정수 배열), 동선 결과에 지도 데이터(구간 선·정류지 번호·viewBox·가로 순환 배경)
- `templates/_produce_macros.html` — 동선 위 SVG 지도(출발·구매·생산 색 구분, 좁은 화면은 지도 칸 가로 스크롤)
- `Dockerfile` — 웹앱 이미지에 `sea_paths.json` 포함
- `plan/checklist/context-notes-route-map.md` (신규) — 동선 지도 계획·결정 기록

## 2026-11-01 | 14aa9fc

- `dho_webapp.py` — 구입 도시(`buy_at_`)·NPC 생산 도시(`make_at_`) 지정: 지정한 재료는 그 도시에서만 사고 지정한 생산은 그 도시에서만, 선택지 반환
- `templates/_produce_macros.html` — 구매 목록 "구입 도시" 선택, "생산 목록" 표와 "생산 도시" 선택
- `templates/produce.html`, `templates/produce_cart.html` — 생산 목록 표 추가
- `plan/checklist/context-notes-produce-cart.md` — 도시 지정 계획·결정 기록

## 2026-11-01 | 577e398

- `templates/_produce_macros.html` — 동선 정류지마다 완료 체크박스, 진행 개수, 체크 초기화 버튼
- `static/route_check.js` (신규) — 동선별 정류지 체크를 localStorage에 저장·복원
- `checklist/context-notes-produce-cart.md` — 동선 정류지 체크 결정 기록

## 2026-11-01 | 50f3bb1

- `dho_webapp.py` — 생산마다 기다릴 재료(deps) 기록, 동선에서 재료가 모이면 이미 들르는 생산 NPC 도시에서 바로 생산하거나 가장 싼 위치에 생산 도시를 끼워 넣기(단일 생산·생산 담기 공통)
- `checklist/context-notes-produce-cart.md` — 동선 중간 생산 결정·검증 기록

## 2026-11-01 | 915f0fc

- `dho_webapp.py` — `/produce` 생산 담기 라우트(담은 레시피 트리 여러 개, 구매·생산 합산, 동선, 창고 적재 확인), 생산 입력·출발/도착 쿠키 공용 함수로 분리, `/compare/search` category 필터
- `templates/_produce_macros.html` (신규) — 재료 트리·구매 목록·동선·레시피 책·출발/도착 선택 매크로(단일 생산과 공용), 같은 재료 여러 행의 조달·체크 동기화
- `templates/produce.html` — 매크로 사용으로 정리(출력 동일)
- `templates/produce_cart.html`, `static/produce_cart.js` (신규) — 생산 담기 페이지, 담기 토글·개수·검색 추가·빼기·비우기(localStorage)
- `templates/item.html`, `templates/base.html` — 레시피 "생산 담기" 버튼, 상단 "생산 (n)" 링크
- `plan/checklist/context-notes-produce-cart.md` (신규) — 생산 담기 계획·결정 기록

## 2026-11-01 | 007ad22

- `build_sea_distances.py`, `worldmap_mask.png` (신규) — 세계 지도 마스크(흰색 = 바다)의 8방향 격자 최단 경로로 장소 간 항로 거리표 생성
- `sea_distances.json` (신규) — 장소 212곳 항로 거리표
- `dho_webapp.py` — 생산 동선 구간 거리를 항로 거리표로, 표에 없는 좌표는 직선거리 폴백
- `templates/produce.html` — 총 거리 안내를 항로 기준으로
- `Dockerfile` — 웹앱 이미지에 `sea_distances.json` 포함
- `plan/checklist/context-notes-sea-route.md` (신규) — 항로 거리 계획·결정 기록

## 2026-11-01 | ce616f8

- `templates/produce.html` — 해적섬에만 생산 NPC가 있어 남는 정류지에 "해적섬" 경고 배지
- `checklist/context-notes-recipe-produce.md` — 해적섬 생산 처리 결정 기록

## 2026-11-01 | d7110cc

- `dho_webapp.py` — 도시 "분류"를 읽어 해적섬(나소·홀로·포트 로얄) 판매처를 동선 구매 후보에서 제외, 생산 NPC도 다른 장소가 있으면 해적섬 제외
- `checklist/context-notes-recipe-produce.md` — 해적섬 제외 결정과 검증 기록

## 2026-11-01 | 27592c7

- `dho_webapp.py` — 생산 동선 점수를 (총 거리 + 정박 페널티 × 정류지 수)로, 부분집합 그룹·최소 조합+1까지 탐색, `app_settings` 테이블과 `/settings/produce-stop-penalty` 저장 라우트
- `templates/settings.html` — 생산 동선 정박 페널티 입력 카드
- `templates/produce.html` — 총 거리 줄에 정박 페널티 안내와 설정 링크
- `plan/checklist/context-notes-recipe-produce.md` — 정박 페널티 결정과 비교 결과 기록

## 2026-11-01 | 02ddb82

- `dho_webapp.py` — 생산 NPC 표의 "시대" 열 파싱, 조달 선택지에 시대 전달
- `templates/produce.html` — 드랍다운 NPC 선택지·설명줄·동선 생산 NPC에 시대 표시

## 2026-11-01 | 53bb760

- `dho_webapp.py` — 생산 페이지 제작 방법 선택지를 레시피-NPC/레시피-책/생산-NPC/생산-길드로 구분, 레시피 책 생산 선택 시 동선 제외
- `templates/produce.html` — 조달 드랍다운에 "번호. 종류 — 레시피 (책)" 표시
- `plan/checklist/context-notes-recipe-produce.md` — 제작 방법 구분 결정 기록

## 2026-11-01 | bca8180

- `compare.py`, `test_compare.py` — 숫자 행에서 최대값 대비 차이(`▼n`) 계산과 테스트
- `templates/compare.html` — 원본 표 섹션은 가로 표(헤더=열, 항목=행)로, 최대값보다 낮은 칸에 `▼n` 표시, 빼기 버튼을 상단 항목 목록으로 이동
- `static/style.css` — 가로/세로 비교 표 스타일
- `context-notes-compare.md` — 가로 표·차이 표시 결정 기록

## 2026-11-01 | 7266635

- `compare.py`, `test_compare.py` (신규) — 여러 항목의 속성/표를 비교 섹션·행으로 합치는 순수 함수와 테스트 (한 행짜리 표는 헤더별로 펼침, 숫자 행 최대값 표시)
- `dho_webapp.py` — `/compare` 비교 페이지, `/compare/search` 이름 검색 JSON
- `templates/compare.html`, `static/compare.js` (신규) — 비교 표, 검색으로 추가, 빼기/모두 비우기, localStorage 비교 목록
- `templates/base.html` — 상단 "비교 (n)" 링크, compare.js 로드
- `templates/item.html` — 상세 페이지 "비교에 담기/빼기" 버튼
- `static/style.css` — 비교 표 첫 열 고정
- `Dockerfile` — `compare.py` 복사
- `plan-compare.md`, `checklist-compare.md`, `context-notes-compare.md` (신규) — 계획/체크리스트/결정 기록

## 2026-10-31 | 44656b8

- `checklist-wiki-paste-image.md`, `context-notes-wiki-paste-image.md` — NAS 배포·nginx `sub_filter` 적용 기록

## 2026-10-31 | ce0a42d

- `static/wiki_paste_image.js` (신규) — Wiki.js 편집기에서 클립보드 이미지 붙여넣기: 문서 경로별 에셋 폴더 생성/조회, `/u` 업로드, 자리 표시 → 이미지 링크 교체 (NAS nginx `sub_filter`로 `/e/` 페이지에 주입 예정)
- `plan-wiki-paste-image.md`, `checklist-wiki-paste-image.md`, `context-notes-wiki-paste-image.md` (신규) — 계획/체크리스트/결정 기록

## 2026-10-31 | 245bb4c

- `wiki_refine.py` — 지시문 재작성: "~한다"체 통일, 섹션별 문서 유형(절차형/정보 정리형/설명·팁형) 판단 후 유형별 구조 적용. 절차형은 개요 안내 상자·시작 전 확인 체크리스트·놓치기 쉬운 점 주의 상자·"**장소** — 할 일" 진행 순서, 같은 내용 반복 금지. 분류가 문맥과 안 맞는 링크 금지
- `dho_webapp.py` — `/wiki/refine`을 스트리밍 응답으로 변경: 즉시 응답을 시작하고 10초마다 공백을 보내 Cloudflare(100초)·nginx(60초) 제한에 걸리지 않게 함. 오류는 200 + `{"error"}`
- `context-notes-wiki-ai-refine.md` — 지시문 개선과 타임아웃 대응 기록

## 2026-10-31 | 44ef91f

- `wiki_refine.py` — 자유 문서는 `<!-- dho:user-content -->` 표식을 무시하고 전체를 다듬음 (guides 본문의 설명 문구 속 표식을 진짜 표식으로 오인하던 문제)
- `test_wiki_refine.py` — 자유 문서 표식 무시 테스트 추가
- `checklist-wiki-ai-refine.md`, `context-notes-wiki-ai-refine.md` — NAS 배포·실사이트 확인 기록

## 2026-10-31 | a5f03ea

- `wiki_refine.py` (신규) — Wiki.js 문서 AI 다듬기 로직: DB 항목 이름으로 링크 후보 추출, DeepSeek 호출, 후보에 없는 `/dho/` 링크 제거, 자동 생성 문서는 `<!-- dho:user-content -->` 아래만 다듬기
- `dho_webapp.py` — `POST /wiki/refine` 엔드포인트(Wiki.js JWT로 로그인 사용자 확인, `WIKIJS_PUBLIC_URL` origin만 CORS 허용)
- `static/wiki_refine.js` (신규) — Wiki.js 보기 페이지에 "AI 다듬기" 버튼(쓰기 권한자만), 원문/결과 비교 모달, 사용자 JWT로 저장(기존 제목/공개/태그/스크립트 유지)
- `install_wiki_refine.py` (신규) — Wiki.js Body HTML 주입에 스크립트 태그 설치(표식 블록 교체, 멱등)
- `Dockerfile` — `wiki_refine.py` 포함, gunicorn `--timeout 200`(DeepSeek 응답 대기)
- `.env.example` — `WEBAPP_PUBLIC_URL` 추가
- `test_wiki_refine.py` (신규) — 링크 후보/링크 검증/구역 분리 단위 테스트 13건
- `plan-wiki-ai-refine.md`, `checklist-wiki-ai-refine.md`, `context-notes-wiki-ai-refine.md` (신규) — 기능 계획/체크리스트/결정 기록

## 2026-10-31 | 22174aa

- `checklist-recipe-produce.md`, `context-notes-recipe-produce.md` — 제작 횟수 자동 채움 NAS 배포·실사이트 확인 기록

## 2026-10-31 | e26086a

- `templates/produce.html` — 보유량·계산 체크·조달을 바꾸면 제작 횟수를 창고 최대값으로 다시 채움(fill=1)

## 2026-10-31 | efe070d

- `checklist-recipe-produce.md`, `context-notes-recipe-produce.md` — 창고 적재 수정 NAS 배포·실사이트 확인 기록

## 2026-10-31 | bd7a29c

- `dho_webapp.py` — 생산 페이지 창고 계산을 구매할 교역품(하위 재료 포함, 보유량 뺀 부족분) 기준으로 변경. 최대 제작 횟수는 횟수별 구매 목록을 다시 만들어 탐색, 슬롯 적재량은 용량을 넘지 않게 분배. 재료별 조회 cache.
- `templates/produce.html` — 슬롯 입력 시 `fill=1` 제출로 서버가 제작 횟수를 최대값으로, 창고 적재 안내 문구.
- `plan/checklist/context-notes-recipe-produce.md`/세션 로그 — 결정 기록.

## 2026-10-31 | 835cd06

- `checklist/context-notes-recipe-produce.md`, `context-notes-recipe-planner.md`/세션 로그 — 경유지 최소화·창고 슬롯·교역품 한정 NAS 배포 및 실사이트 확인 기록.

## 2026-10-31 | 90e9ea3

- `dho_webapp.py` — 생산 페이지 창고 계산을 교역품만으로(`is_storage_material`). 선박재료·추가장갑 등은 제외 안내.
- `templates/produce.html` — 창고 적재 안내에 교역품 기준·제외 재료 표시.
- `templates/item.html` — 레시피 계획 섹션 창고 슬롯 계산을 교역품만으로 수정, 교역품 없으면 창고 입력칸 숨김.
- `plan/checklist/context-notes-recipe-planner.md`, `…-recipe-produce.md`/세션 로그 — 결정 기록.

## 2026-10-31 | dc0091d

- `dho_webapp.py` — 생산 페이지에 창고 슬롯 4칸 계산 추가(`plan_storage_slots`, 직접 재료 기준, 레시피 계획과 같은 규칙).
- `templates/produce.html` — 창고 수량 입력(입력 시 제작 횟수 최대로), 창고 적재 표.
- `plan/checklist/context-notes-recipe-produce.md`/세션 로그 — 결정 기록.

## 2026-10-31 | 43a58f5

- `dho_webapp.py` — 생산 동선을 정류지 수 1순위·거리 2순위로 변경. 같은 재료 묶음을 파는 도시를 그룹으로 묶어 최소 도시 조합(set cover)을 찾고, 순서/도시를 바꿔 생산·도착까지 이은 동선 중 가장 좋은 것을 고름(예전 탐욕법도 후보).
- `plan/checklist/context-notes-recipe-produce.md`/세션 로그 — 결정 기록.

## 2026-10-31 | f1aadec

- `checklist/context-notes-recipe-produce.md`/세션 로그 — 보유량 기능 NAS 배포 및 실사이트 확인 기록.

## 2026-10-31 | ff0b7c0

- `dho_webapp.py` — 생산 페이지에 재료 보유량(`have_`) 추가. 부족분(필요량 − 보유량) 기준으로 중간재 제작 횟수와 구매량 계산.
- `templates/produce.html` — 재료 표에 보유량 입력, 부족분 컬럼.
- `plan/checklist/context-notes-recipe-produce.md`/세션 로그 — 결정 기록.

## 2026-10-31 | cfa719f

- `checklist/context-notes-recipe-produce.md`/세션 로그 — 도착 도시·저장 기능 NAS 배포 및 실사이트 확인 기록.

## 2026-10-31 | e0357fc

- `dho_webapp.py` — 생산 페이지에 도착 도시(`end`) 추가. 마지막 NPC 생산 장소를 도착 도시까지 거리 포함해 고르고 도착 도시로 끝냄. 출발/도착 도시를 쿠키에 저장해 다음 방문 때 복원.
- `templates/produce.html` — 도착 도시 select, 도착 배지, 저장 안내.
- `plan/checklist/context-notes-recipe-produce.md`/세션 로그 — 결정 기록.

## 2026-10-31 | 65876b9

- `checklist/context-notes-recipe-produce.md`/세션 로그 — NPC 생산 동선 NAS 배포 및 실사이트 확인 기록.

## 2026-10-31 | 11e5fbb

- `dho_webapp.py` — 생산 페이지 동선에 NPC 생산 정류지 추가(레시피 "NPC" 표 = 레시피 책 생산 NPC). 하위 재료부터 가장 가까운 생산 NPC로 이동. 내륙 도시는 입구 도시 좌표, 개인 농장은 해역 좌표 사용. 레시피 책 목록은 레시피 책 생산만.
- `templates/produce.html` — 생산 방식(NPC/레시피 책) 표시, 동선에 생산 정류지와 입구 기준 표기.
- `plan/checklist/context-notes-recipe-produce.md`/세션 로그 — 결정 기록(판매처로 본 이전 판단 정정).

## 2026-10-31 | eb1171a

- `checklist/context-notes-recipe-produce.md`/세션 로그 — 체크박스 기능 NAS 배포 및 실사이트 확인 기록.

## 2026-10-31 | ce4a6c3

- `dho_webapp.py` — 생산 페이지에 `skip` 파라미터 추가. 제외한 재료는 펼치지 않고 구매 목록/동선에서 뺌.
- `templates/produce.html` — 재료 표 맨 앞에 계산 포함 체크박스(해제 = 이미 있는 재료), 제외 행 표시.
- `plan/checklist/context-notes-recipe-produce.md`/세션 로그 — 결정 기록.

## 2026-10-31 | 7dbdfd7

- `checklist/context-notes-recipe-produce.md`/세션 로그 — 생산 페이지 NAS 배포 및 실사이트 확인 기록.

## 2026-10-31 | d3e3ed0

- `dho_webapp.py` — `/recipe/<id>/produce` 생산 페이지 추가. 재료를 하위 재료까지 재귀 전개(재료별 구매/제작
  레시피 선택), 구매 목록 집계, 도시 좌표 기반 방문 순서(동선) 계산.
- `templates/produce.html` — 생산 페이지 템플릿(재료 트리, 구매 목록, 동선, 필요한 레시피 책).
- `templates/item.html` — 레시피 상세 헤더 "수정" 옆에 "생산" 버튼.
- `plan/checklist/context-notes-recipe-produce.md` — 설계/결정 기록.
- `claude_logs/레시피-생산-동선-페이지.md` — 세션 로그.

## 2026-10-23 | e37382c

- `checklist-recipe-planner.md`/세션 로그 — 창고 슬롯 기능 NAS 배포 및 실사이트 확인 기록.

## 2026-10-23 | f2fb638

- `templates/item.html` — 레시피 계획 섹션의 창고 수량 입력을 슬롯 4칸으로 변경. 슬롯마다
  ⌊용량 ÷ 1회 재료 합계⌋회분을 세트로 섞어 싣는 기준으로 슬롯별 재료 적재량 표와 최대 제작
  횟수(슬롯별 합) 계산 추가.
- `plan/checklist/context-notes-recipe-planner.md` — 슬롯 설계/결정 기록.
- `claude_logs/미커밋-정리-커밋-및-신규-브랜치.md` — 세션 로그.

## 2026-10-23 | 938320f

- `checklist-recipe-planner.md`/세션 로그 — 창고 수량 기능 NAS 배포 및 실사이트 확인 기록.

## 2026-10-23 | 284578f

- `templates/item.html` — 레시피 계획 섹션에 "창고 수량" 입력 추가. 재료 총량 기준 최대 제작
  횟수를 계산해 제작 횟수에 자동으로 채우고, 재료 표 열을 "구매 수량"으로 변경. 창고 초과 시
  경고색, 수량 미상 재료 제외 안내.
- `plan/checklist/context-notes-recipe-planner.md` — 창고 수량 설계/결정 기록.
- `claude_logs/미커밋-정리-커밋-및-신규-브랜치.md` — 세션 로그.

## 2026-10-23 | 08bfbf7

- `templates/base.html` — 사이드바에 `flex-shrink-0` 추가. 홈 화면처럼 본문이 넓으면 flex 축소로 240px 사이드바가 찌그러져 메뉴명이 세로로 줄바꿈되던 문제 수정.

## 2026-10-23 | cb3fff5

- `context-notes-recipe-planner.md`/세션 로그 — NAS 배포 및 실사이트 확인 결과 기록.

## 2026-10-23 | d5e1e93

- `dho_webapp.py` — `parse_recipe_materials()`/`parse_recipe_yield()`/`build_recipe_plan()` 추가,
  `item_detail()`이 recipe의 "필요" 표에 계획 데이터(재료별 1회 수량·링크, 생산품 수량) 부착.
- `templates/item.html` — 레시피 "필요" 표 아래 "계획" 섹션 추가. 제작 횟수를 입력하면
  재료별 총 필요량과 생산품 예상 생산량을 즉시 계산(수량이 없는 재료는 "수량 미상").
- `plan/checklist/context-notes-recipe-planner.md` — 설계 문서.
- `claude_logs/미커밋-정리-커밋-및-신규-브랜치.md` — 세션 로그.

## 2026-10-23 | 46eba67

- `무역_교역로_정리.md`/`w2884618981.xlsx` — 지역별 무역 교역로 정리 문서와 원본 스프레드시트 추가.

## 2026-10-23 | 4df3150

- `plan-data-sync.md`/`checklist-data-sync.md`/`context-notes-data-sync.md` — 원본 사이트
  주기적 동기화(신규/변경 항목 감지) 설계 문서 신규 작성. 목록 페이지 `.data` 엔드포인트
  (turbo-stream)로 상세 페이지 전수 스캔 없이 항목별 `updated_at`을 얻을 수 있음을 확인,
  기존 `/import`(overwrite) + `backfill_hidden_tabs.py` 배치 패턴 재사용 설계 정리.
- `turbo_stream.py` 신규 — dho-archive.vercel.app `.data` 엔드포인트(React Router 7
  single-fetch) 응답 디코더.
- `sync_check.py` 신규 — 카테고리 자동 발견 + `.data` 전수 스캔으로 신규/변경 항목 diff 산출,
  로컬 `sync_state.sqlite3`에 상태 기록.
- `sync_apply.py` 신규 — diff 목록을 webapp `/import`(overwrite)로 반영, 건수에 따라
  light_pipeline 분기 + 배치 종료 시 전체 파이프라인 자동 트리거.
- `sync_scheduler.py` 신규 — 컨테이너 상시 루프로 UTC 요일/시각 체크해서 주 2회 자동 실행.
- `dho_webapp.py` — `POST /admin/run-full-pipeline`(ADMIN_TOKEN 인증) 추가, 파이프라인
  워커에 `FINALIZE_SENTINEL` 분기(임베딩/Wiki.js `--all`/wiki_chunks 3단계만 실행) 추가.
- `Dockerfile.sync`/`requirements-sync.txt` 신규, `docker-compose.yml`에 `sync` 서비스
  + `sync_data` 볼륨 추가(webapp에 `ADMIN_TOKEN` 환경변수도 추가), `.env.example`에
  `ADMIN_TOKEN`/`SYNC_WEEKDAYS`/`SYNC_HOUR` 추가.
- `deploy.sh` — `sync` 서비스 단독 배포 타겟 추가.
- NAS 실배포 완료 + 배포 중 발견한 버그 3건 수정: (1) `Dockerfile.sync` CMD에 `-u`
  추가(파이썬 출력 버퍼링 때문에 `docker logs`가 비어보이던 문제), (2) `dho_webapp.py`에
  `GET /admin/known-items` 신규 추가 + `sync_check.py` diff 판정 로직 수정(bootstrap이
  원본-운영DB 간 기존 격차 53건을 못 잡던 설계 버그), (3) 로컬 `.env`에
  `ADMIN_TOKEN`/`SYNC_WEEKDAYS`/`SYNC_HOUR` 반영(NAS `.env`에 SSH로 직접 넣었던 값이
  배포 시 로컬 `.env`로 덮어써지던 문제). 상세: `context-notes-data-sync.md`.

## 2026-10-23 | 91c5bd8

- `plan-recent-items.md`/`checklist-recent-items.md`/`context-notes-recent-items.md`
  신규 — 홈 화면 최근 업데이트 문서 노출 설계 문서.
- `dho_webapp.py` — `get_recent_items()` 추가, `index()` 라우트가 `updated_at`
  기준 최근 수정 항목 상위 20건을 `recent_items`로 템플릿에 전달.
- `templates/index.html` — 카테고리 목록 위에 "최근 업데이트된 문서" 카드 추가
  (항목이 없으면 섹션 숨김). 세로 1줄1항목 목록이 공간을 너무 차지해서 카테고리
  그리드와 같은 방식(한 줄에 "제목 - 카테고리 - 날짜", 4열 그리드)으로 수정.

## 2026-08-19 | 7a55ef5

- (문서만) 숨은 탭 데이터 백필 전체 완료 기록 — NAS 백필 3,365/3,365건(오류 0),
  `build_embeddings.py`/`build_wikijs_pages.py --all`/`build_wiki_chunks.py`(전체
  강제 재동기화, 33,586 페이지·청크 133,605건) 전부 실행 완료. 코드 변경 없음,
  체크리스트/컨텍스트 노트 마무리만.

## 2026-08-19 | 7a5b281

- `build_wiki_chunks.py` — Windows 콘솔 인코딩(cp949) 크래시 수정
  (`sys.stdout.reconfigure(encoding="utf-8")`, 다른 스크립트와 동일 패턴)

## 2026-08-19 | 98178d4

- `dho_webapp.py` — `/import`에 `overwrite`(기존 항목도 원본으로 덮어쓰기)와
  `light_pipeline`(임베딩/Wiki.js 문서·청크 생성을 건너뛰고 파생 테이블만 갱신) 옵션 추가
- `dho_webapp.py` — `run_pipeline_async`를 큐 기반(프로세스당 전용 워커 스레드 1개)으로
  재작성. 이전엔 저장 요청마다 스레드를 새로 만들어 즉시 DB 커넥션을 열고 advisory
  lock을 기다렸는데, 저장이 짧은 시간에 몰리면(배치 백필) 대기 스레드마다 커넥션을
  붙든 채 쌓여 Postgres max_connections를 초과해 사이트 전체가 500 에러를 내는 사고가
  실제로 발생함(2026-08-20) — 큐로 바꿔서 동시 대기 커넥션을 gunicorn 워커 수로 묶음
- `backfill_hidden_tabs.py` — 신규. 탭 UI 뒤에 숨은 표/속성이 빠진 기존 항목(3,365건)을
  `/import`(overwrite+light_pipeline)로 재등록해 보완하는 백필 스크립트. 진행 상황은
  `dho_structured.sqlite3`의 `import_backfill_progress` 테이블에 기록해 재실행 시 이어감

## 2026-08-19 | 275f9b0

- `dho_webapp.py` — `/import`가 탭 UI 뒤에 숨은 표/속성(예: equippedEffect의 검/곤봉/
  지팡이... 8탭)을 Playwright로 마저 수집해서 합치도록 `_merge_hidden_tabs()` 추가.
  숨은 탭 마커(`scrape_hidden_tabs.INACTIVE_MARKER`) 감지 시에만 동작하고 일반
  페이지는 기존처럼 빠르게 처리됨
- `requirements.txt` — `playwright==1.61.0` 추가
- `Dockerfile` — Chromium 설치 단계(`playwright install --with-deps chromium`) +
  `scrape_hidden_tabs.py` 이미지 COPY 추가 (이미지 크기 약 1.9GB로 증가)

## 2026-08-19 | b3c64bc

- `dho_webapp.py` — 카테고리 목록 기본 정렬을 최근 등록/수정순(내림차순)으로 변경.
  `items_core.updated_at` 컬럼을 기동 시 idempotent하게 추가하고 `_save_item()`이
  저장할 때마다 채우도록 함. 명시적으로 이름/속성 컬럼을 클릭해 정렬하면 기존처럼
  오름차순 기본을 유지. 원본 크롤링 데이터(updated_at NULL)는 항상 뒤로 정렬됨
  (NULLS LAST)

## 2026-08-19 | d4f40a9

- `chat/app/api/chat/route.ts` — EXECUTION_SYSTEM_PROMPT에 지침 추가: 질문에 정식
  명칭인지 커뮤니티 은어인지 뜻이 불명확한 용어(예: "부스터")가 있으면 다른 도구보다
  먼저 semantic_search_wiki로 위키 용어집을 찾아보고, grounded_item으로 실제 아이템/
  스킬 이름을 확인한 뒤 그 이름으로 이어서 검색하도록 함

## 2026-08-19 | 87a2a29

- `dho_webapp.py` — 항목 저장(`item_new`/`item_edit`/`item_import`) 시
  `items_core`/`raw_attrs`/`raw_tables` 저장까지만 동기로 끝내고, 파생 테이블 8종 +
  임베딩 + Wiki.js 문서 생성/청크 임베딩을 백그라운드 스레드(`run_pipeline_async`)로
  자동 실행하도록 변경. 저장 요청이 겹쳐도 Postgres advisory lock으로 직렬화
- `build_embeddings.py` — 매번 전체 재생성하던 방식을 증분(새/변경 항목만 재임베딩,
  사라진 항목은 삭제)으로 바꾸고, 기존 전체 재생성은 `--full` 플래그로 유지
- `docker-compose.yml` — webapp 서비스에 Wiki.js 스크립트용 컨테이너 네트워크 주소
  (`WIKIJS_URL`/`WIKI_DATABASE_URL`) 추가
- `Dockerfile` — webapp 이미지에 `build_wikijs_pages.py`/`build_wiki_chunks.py` 추가
- `README.md` — 데이터 파이프라인 절을 동기/비동기 구분 + 임베딩 증분/Wiki.js 자동화
  반영해서 갱신

## 2026-08-19 | e2a48bb

- `Dockerfile` — webapp 이미지에 `build_structured_db.py`가 안 담겨서 `import
  build_structured_db`(직전 커밋의 `/import` 라우트가 씀)가 컨테이너 시작 시점에
  `ModuleNotFoundError`로 실패, NAS의 모든 요청이 500이 되던 버그 수정 (COPY 목록에 추가)
- `requirements.txt` — `build_structured_db.py`가 쓰는 `beautifulsoup4`가 webapp
  의존성 목록에 누락돼 있던 것도 같은 원인으로 함께 발견, 추가

## 2026-08-19 | feb0663

- `dho_webapp.py` — 원본 사이트 상세 페이지 링크를 붙여넣으면 즉석에서 fetch/파싱해
  등록하는 `/import` 라우트 추가 (`build_structured_db.extract_detail()` 재사용, 이미
  등록된 항목은 덮어쓰지 않음). `_save_item()`이 attrs의 links/images를 옵션으로 받도록 확장
- `templates/item_import.html` — 링크 등록 폼 신규 작성
- `templates/base.html` — nav bar에 "링크로 등록"(🔗) 버튼 추가

## 2026-08-17 | e52d493

- `README.md` — webapp/PostgreSQL/챗봇/Wiki.js/Docker 구성 전체를 반영해 갱신 (구성 표에
  Wiki.js 행 추가, 챗봇 2단계 LLM 구조 설명, 데이터 파이프라인에 Wiki.js 문서 생성+청크
  임베딩 단계 추가, 파일 구조에 build_wikijs_pages.py/build_wiki_chunks.py 추가)

## 2026-08-16 | a415426

- `chat/app/api/chat/route.ts` — 챗봇 2단계 LLM 구조의 역할을 재배치: 기존엔 gpt-5-mini가
  "계획"만 세우고 deepseek가 도구 실행+답변 작성을 전부 했는데, 이제 gpt-5-mini가 실제
  도구 호출(DB/위키 조회, SQL 실행)을 전담해 원본 자료를 모으고, deepseek는 도구 없이 그
  자료만으로 최종 답변을 작성(비싼 모델은 짧은 도구 호출 JSON만, 싼 모델이 긴 답변 텍스트를
  담당해 출력 토큰 비용 절감). `EXECUTION_SYSTEM_PROMPT`(gpt-5-mini, 자료 수집 전용,
  마지막에 답변 대신 짧은 완료 문구만)/`SYNTHESIS_SYSTEM_PROMPT`(deepseek, qty 정렬·
  similarity 필터링·wiki grounded_item 우선순위 등 자료 해석 규칙 포함)로 분리.
  질문 직후부터 응답이 안 보이던 문제(사용자 피드백)도 같이 해결: `createUIMessageStream`
  + `writer.merge()`로 1단계 도구 호출 진행상황을 실시간 스트리밍하고(`sendFinish: false`),
  끝나는 대로 2단계 답변을 같은 메시지에 이어붙여 스트리밍(`sendStart: false`) — 이전엔
  1단계가 끝날 때까지 화면에 아무것도 안 뜨던 것을 개선. `npm run build`/`npm run lint`
  통과 확인, NAS 재배포 완료(실사용 검증은 사용자 확인 필요).

- `chat/app/layout.tsx`/`globals.css`/`page.tsx`/`components/rich-content.tsx`/`logs/page.tsx`/
  `package.json`/`postcss.config.mjs` — chat app(Next.js)이 webapp의 Bootstrap 전환 이후
  스타일이 어긋나 있던 문제 수정. Tailwind CSS 완전 제거하고 webapp과 동일한 Bootstrap
  5.3.3 CDN + 기본 색상 + OS 자동 다크모드 감지 스크립트(`data-bs-theme`)로 전환. 헤더/메시지
  버블/도구호출 details/입력폼/마크다운·JSON 렌더링의 Tailwind 클래스를 Bootstrap 컴포넌트
  클래스로 재작성. `postcss.config.mjs`는 Tailwind 전용이라 삭제, `tailwindcss`/
  `@tailwindcss/postcss` devDependency 제거. 다크모드 감지 스크립트가 `<html>` 속성을 React
  밖에서 직접 바꿔 하이드레이션 경고가 떠서 `suppressHydrationWarning` 추가로 해소.
  `npm run build`/`npm run lint` 통과, Playwright 스크린샷으로 라이트/다크 렌더링 확인.
- `chat/app/api/chat/route.ts`/`.env.example`/`docker-compose.yml` — 챗봇 LLM 호출을
  2단계로 분리: 1단계(검색 계획)는 OpenAI `gpt-5-mini`가 도구 없이 텍스트 계획만 생성,
  2단계(실제 도구 호출 실행 + 최종 답변 정리)는 DeepSeek `deepseek-v4-flash`가 담당(기존
  9개 도구 그대로 바인딩). DeepSeek API가 OpenAI 호환이라 별도 패키지 없이 기존
  `@ai-sdk/openai`의 `createOpenAI()`를 baseURL만 바꿔 재사용. 임베딩(시맨틱 검색)은
  DeepSeek에 대응 API가 없어 계속 OpenAI(`text-embedding-3-small`) 유지. 신규 env
  `DEEPSEEK_API_BASE_URL`/`DEEPSEEK_API_KEY`/`DEEPSEEK_MODEL` 추가. NAS 배포 후 실사용
  중 연속 질문(2번째 턴부터) 시 `AI_APICallError: Invalid 'input[2].id'`(400)로 서버
  에러가 나는 버그 발견 — 1차로 1단계(계획) 호출에 텍스트 파트만 남기고 도구 호출/결과
  파트를 제거해봤지만 재현됨(불충분). 재확인 결과 진짜 원인은: 남은 텍스트 파트에도
  `providerMetadata`가 붙어 있고, `convertToModelMessages`가 이를 그대로 유지하는데,
  2단계(deepseek) 응답의 providerMetadata는 "openai" 네임스페이스로 태깅됨(같은
  `@ai-sdk/openai` 패키지를 baseURL만 바꿔 재사용하기 때문) — 그래서 1단계의 진짜
  OpenAI Responses API 호출이 이걸 "이전에 OpenAI 자신이 발급한 항목 ID"로 오인해
  그대로 전달했고, 형식이 안 맞아 거부당함. 최종 수정: `convertToModelMessages`를 아예
  안 쓰고, 1단계 메시지를 `{role, content}` 순수 문자열로 직접 구성해서 provider
  메타데이터가 애초에 안 실리게 함. `npm run build`/`npm run lint` 통과 확인, NAS
  재배포 완료(연속 질문 실동작 검증은 사용자 확인 필요).
- `chat/Dockerfile` — `/chat/logs` 페이지에 에러가 하나도 안 쌓이던 문제 발견: 컨테이너가
  비root 사용자(`nextjs`, uid 1001)로 도는데 `chat_logs` 볼륨 마운트 지점(`/data/logs`)을
  이미지에 미리 안 만들어놔서, Docker가 볼륨을 처음 생성할 때 root 소유로 만들어버려
  `EACCES: permission denied`로 로그 파일 기록이 계속 실패하고 있었음(콘솔 로그에는
  에러가 찍히니 위 버그는 그걸로 발견함). `USER nextjs` 전에 `mkdir -p /data/logs &&
  chown -R nextjs:nodejs /data/logs`로 미리 소유권을 잡아둠(새 볼륨은 이제부터 정상).
  NAS의 기존 `dho_dbsql_chat_logs` 볼륨은 이미 root 소유로 생성돼 있어 이미지 수정만으론
  안 고쳐져서 `docker exec -u root dho-chat chown -R nextjs:nodejs /data/logs`로 직접
  수정. 재배포 후 컨테이너 안에서 실제 쓰기 테스트(`touch`)로 EACCES 해소 확인.
- `chat/lib/dho-db.ts`/`chat/app/api/chat/route.ts` — `semantic_search_wiki` 도구 추가,
  결과에 `grounded_item`(items_core 조인)을 포함해 DB 원본을 사실 근거로 우선하도록 함.
- `chat/app/api/chat/route.ts` — 같은 키워드로 `get_item_detail`을 부른 뒤
  `search_items`/`semantic_search_items`를 또 부르는 중복 호출 때문에 도구 호출 한도에
  걸려 답을 못 끝내는 문제 발견. 시스템 프롬프트에 중복 호출 금지 규칙 추가 +
  `stepCountIs`를 16 → 24로 상향(재료 여러 개의 구매처를 한 번에 조사하는 질문에 여유
  확보). 재현 시나리오("플레이트 아머 재료+구매처")로 도구 호출 10회 초과 → 실패에서
  4회 → 정상 완료로 검증.

## 2026-08-16 | 47b2403

- `dho_webapp.py`/`.env.example`/`templates/link_result.html` — Wiki.js 문서 안에서
  `[텍스트](/link/이름)`으로 쓰면 정확한 `dho/<category>/<item_id>` 경로 없이 항목 이름만
  으로 링크를 걸 수 있는 리졸버 `/link/<name>` 추가. `items_core`에서 이름이 정확히
  일치하는 항목을 찾아 1건이면 해당 Wiki.js 문서로 302 리다이렉트, 여러 건이면(카테고리
  간 이름 중복) 목록을 보여주고 고르게 함, 0건이면 안내 메시지. 브라우저가 직접 접속할
  Wiki.js 주소가 필요해 기존 내부용 `WIKIJS_URL`과 분리한 `WIKIJS_PUBLIC_URL` env var
  신규 추가(NAS 배포 시 실제 접속 주소로 채워야 함). 로컬 컨테이너에서 유일/복수/무매칭
  3가지 케이스 실측 검증 완료.

- Wiki.js 홈페이지를 `/dho` 리다이렉트 대신 정적 2-링크 페이지(DHO 아카이브/가이드)로
  전환 — 사용자가 리다이렉트 방식을 원치 않아 방향 전환. `scriptJs`(리다이렉트) 제거,
  좌측 Navigation 사이드바는 홈 전용 `scriptCss`(`.v-navigation-drawer{display:none}` +
  `.v-main` padding 보정)로 홈에서만 숨김(위키 전체 아님 — `navigation.updateConfig`는
  사이트 전체 설정이라 페이지별 옵션 없음을 Wiki.js 프론트엔드 소스 확인으로 결론).
  로컬+NAS 둘 다 적용, DB 반영 확인 — 실제 브라우저 렌더링(여백 등)은 사용자 확인 필요.

- `build_wikijs_pages.py` — 위키 홈/사이드바가 비어 보이던 문제 해결. 대분류별 카테고리
  목록을 담은 루트 인덱스(`dho`)와 카테고리별 항목 목록 인덱스(`dho/<category>`) 생성
  로직 추가, 자유 형식 가이드/팁 문서용 `guides` stub 페이지 추가, Wiki.js GraphQL
  `navigation.updateTree`로 사이드바에 "DHO 아카이브"/"가이드 / 팁" 링크 자동 등록(기존
  항목 보존하는 멱등 로직). 자유 위키 문서가 chat 검색에 반영되는지도 확인 —
  `build_wiki_chunks.py`가 이미 경로 제한 없이 전체 페이지를 청킹해서 별도 구현 불필요함을
  확인. 로컬 검증: 홈 → DHO 아카이브 → 카테고리 → 항목 클릭 탐색 전부 200 확인. 전체 70개
  카테고리 인덱스 백필 완료(실패 0건).
- `build_wikijs_pages.py` — em dash(—)가 Windows 콘솔 기본 코드페이지(cp949)에서 인코딩
  안 돼 마지막 요약 출력 시 `UnicodeEncodeError`로 죽던 기존 버그 수정. import 직후
  `sys.stdout`/`sys.stderr`를 UTF-8로 reconfigure.
- Wiki.js 첫 화면("Welcome to your wiki")을 없애고 "/"를 `/dho`로 이동시킴. Wiki.js GraphQL
  스키마 전체를 뒤져봤지만 "홈페이지 경로" 같은 사이트 설정은 없어서, `path="home"` 페이지에
  공식 지원 필드 `scriptJs`(페이지별 커스텀 JS)로 `window.location.replace('/dho')` 실행.
  처음엔 `path=""`에 만들었다가 계속 welcome 화면이 떠서, Wiki.js 소스(`server/helpers/
  page.js`)를 직접 읽어 "/"는 내부적으로 `path=""`가 아니라 `path="home"`으로 변환돼 조회됨을
  확인 → `move` mutation으로 `home`으로 재배치해서 해결(JS 비활성 대비 본문에 `/dho` 링크도
  같이 넣음). 로컬+NAS 둘 다 적용, `<page path="home">` 렌더링 확인.
- `build_wikijs_pages.py` — NAS에서 `/dho` 등 접근 시 404가 나던 진짜 원인은 namespacing이
  아니라 "사이트 기본 locale(ko)"과 "페이지 locale(en, 하드코딩)" 불일치였음을 확인. 페이지
  locale을 `ko`로 마이그레이션하는 쪽으로 결정 — 코드의 locale 하드코딩 3곳(`en`→`ko`) 수정,
  로컬/NAS wikidb의 `pages`/`pageTree`/`pageHistory`/`pageLinks`.`localeCode`와
  `navigation` 설정 JSON을 `en`→`ko` 일괄 UPDATE, 로컬 사이트 기본 locale도 `ko`로 변경
  (NAS는 이미 `ko`였음). 양쪽 모두 `/dho`, `/dho/tarotCard/8611`, `/guides` 접두어 없이
  200 확인.

- `templates/base.html`/`static/style.css` — webapp 사이드바(카테고리 accordion)를 펼쳤을 때
  목록이 길어지면 스크롤 없이 화면 밖으로 잘리던 버그 수정. 실제 원인은 Bootstrap이 lg
  이상(992px+)에서 `.offcanvas-lg .offcanvas-body`에 `overflow-y: visible`을 강제하고
  높이도 안 채워주는 것 — `#sidebar.offcanvas-lg`/`.offcanvas-body`에 `height: 100%` +
  `overflow-y: auto !important` 오버라이드, 바깥 flex 컨테이너(`.shell-row`)에는
  `min-height: 0`을 추가해 vh-100 밖으로 안 늘어나게 함. 로컬에서 NAS Postgres에 직접
  붙여 Flask 개발서버로 재현·검증(Playwright로 스크롤 동작 및 모바일/홈 화면 회귀 없음 확인).

- `dho_webapp.py`/`templates/settings.html` — 설정 페이지에서 대분류 하위 소분류
  (카테고리) 순서도 지정 가능하도록 확장. 새 테이블 `search_category_order`(대분류와
  동일한 오버레이 패턴). 대분류 하나라도 소분류 순서를 커스터마이징하면 그 대분류
  안에서는 저장된 순서를 전적으로 따르고, 손 안 댄 대분류는 기존처럼 매칭 건수
  내림차순 유지(부분 커스텀 없음, 대분류 단위 on/off). 설정 페이지는 대분류를
  아코디언으로 펼치면 소분류 목록 + ▲▼ 버튼이 나오는 구조로 변경, 커스터마이징된
  대분류엔 뱃지 표시.
- `dho_webapp.py`/`templates/settings.html`/`templates/base.html` — webapp에 설정
  페이지(`/settings`) 신규. 검색 결과에서 카테고리를 묶는 대분류(모험/아이템/선박/
  인물·스킬/NPC/세계) 표시 순서를 ▲▼ 버튼으로 직접 정할 수 있음. 새 테이블
  `search_group_order`(사용자 설정값만 저장, 값 없으면 기존 category_localization
  기본 순서로 폴백)를 원본 데이터 테이블과 분리해서 크롤링 파이프라인 재생성에
  영향받지 않게 함. `get_search_results()`는 그룹 순서(설정값) → 그룹 내 매칭
  건수 내림차순으로 정렬하도록 변경.
- `templates/*.html`/`static/style.css` — webapp을 커스텀 CSS에서 Bootstrap 5.3(CDN)
  기반으로 전면 재작성. 사이드바는 offcanvas-lg(데스크톱은 고정, 모바일은 드로어)로
  교체, 카테고리 그룹은 accordion, 카드/뱃지/표/폼은 Bootstrap 컴포넌트로 교체.
  다크모드는 기존과 동일하게 OS 설정(prefers-color-scheme) 자동 감지 유지 —
  `data-bs-theme` 속성을 인라인 스크립트로 설정. 기본 Bootstrap 색상 그대로 사용,
  수동 다크모드 토글 버튼은 추가 안 함(사용자 확인). `style.css`는 486줄에서 15줄로
  축소(Bootstrap이 못 담당하는 hover-bg/value-text/chat-frame만 남김). 항목 추가·수정
  폼의 속성/표 동적 행 추가·삭제 JS는 그대로 유지.
- `dho_webapp.py`/`templates/search.html`/`templates/base.html`/`static/style.css` —
  webapp에 검색 기능 추가. `/search?q=` 라우트가 챗봇용으로 이미 구축된 `items_search`
  (pg_trgm 인덱스) 테이블을 `ILIKE`로 조회, 결과를 카테고리별로 그룹핑(`get_backlinks()`와
  동일한 카테고리당 상위 N건 + "외 N건 더" 패턴). 상단바에 검색창 추가.
- `docker-compose.yml`/`postgres/init.sql`/`.env.example` — `wikijs` 서비스 추가
  (`ghcr.io/requarks/wiki:2`), Postgres 안에 별도 DB(`wikidb`) 생성.
- `build_wikijs_pages.py` 신규 — DHO 구조화 데이터를 Markdown으로 변환해 Wiki.js GraphQL
  API로 페이지 생성/갱신(`dho/<category>/<item_id>` 경로), 콘텐츠 해시로 변경분만 갱신.
- `build_wiki_chunks.py` 신규 — Wiki.js 페이지를 헤더 단위로 청킹해서 pgvector에 임베딩
  (`wiki_chunks` 테이블), 웹훅 미지원이라 `wikidb.pages.hash` 비교 기반 폴링으로 변경 감지.
- Wiki.js 파일럿(tarotCard/dungeon)·chat 통합 종단간 검증 완료, 전체 70개 카테고리 확대
  백그라운드 실행 착수(Phase 3 진행 중, NAS 배포는 미착수).
- `build_wikijs_pages.py` — 동시 페이지 생성 시 Wiki.js 2.5.314 내부 "rebuild-tree" 작업이
  깨지는(pageTree 제약조건 위반) 버그를 발견해 실제 쓰기(create/update)만 전역 락으로
  직렬화하도록 수정. 마크다운 생성(DB 조회)은 계속 병렬 처리.
- **Phase 3 완료(2026-08-14~15)**: 70개 카테고리 전체(33,496건) Wiki.js 페이지 백필 +
  125,328개 청크 임베딩 전부 완료. `WIKIJS_REQUEST_TIMEOUT` 환경변수 추가(기본 30초) —
  페이지가 누적될수록 Wiki.js 저장이 느려지며 생긴 타임아웃 413건을 90초로 올려 재시도해
  전부 해소. 로컬 Docker Desktop이 백필 도중 다운되는 사고가 있었으나 볼륨 덕분에 데이터
  손실 없이 복구, idempotent 설계 덕분에 재실행만으로 이어감. NAS엔 재백필 대신 로컬에서
  검증된 `wikidb`/`wiki_chunks`/`wiki_page_state`/`wiki_chunk_sync_state`를
  `pg_dump`/`pg_restore`로 그대로 이관(NAS `scp`가 신형 SFTP 프로토콜에서 실패해 `-O`
  구버전 프로토콜로 우회 필요). NAS `semantic_search_wiki` 실제 질문으로 재검증 완료.
- `build_wikijs_pages.py` — `dho/<category>/<item_id>` 페이지에 사람이 직접 추가한 내용이
  DB 갱신 시 통째로 덮어써지던 문제 수정. `<!-- dho:user-content -->` 마커 이후 내용은
  갱신할 때 보존하고 마커 이전(자동 생성 영역)만 DB 기준으로 교체하도록 변경(`SINGLE_
  BY_PATH`에 `content` 필드 추가 + `extract_user_content()`). tarotCard/8611로 실제
  검증 완료 — 자동 생성 부분은 최신화되고 마커 뒤 사용자 텍스트는 그대로 보존됨.
  NAS엔 아직 미배포(다음 배포 시 반영).

## 2026-08-10 | 5953f6b

- Dockerfile — `build_search_index.py`가 `COPY` 목록에서 빠져 있던 문제 수정. NAS의
  `DERIVED_PIPELINE_SCRIPTS`(항목 저장 시마다 재실행)가 이 스크립트 없이 매번 실패하며
  `items_fts`가 갱신 안 되고 있었을 가능성 — `DERIVED_PIPELINE_SCRIPTS` 8개 스크립트
  전부와 `COPY` 목록을 대조해 누락 없음 확인.
- 노션 동기화 기능(`sync_notion.py`, `sync_notion_loop.sh`, `Dockerfile.notion-sync`,
  `chat`의 `searchNotion`/`search_notion` 도구) 전체 제거 — Postgres 통합 이후 어차피
  SQLite 파일을 안 봐서 유지 불가능해지는데다, Wiki.js가 생기면 개인 문서를 거기 직접
  쓰면 되어 불필요해짐(사용자 확인).
- **SQLite → PostgreSQL 서빙 DB 전환 + NAS 배포 (Phase 1 완료)**: `dho_structured.sqlite3`를
  읽던 webapp/chat이 이제 PostgreSQL(`DATABASE_URL`) 하나만 본다. `build_structured_db.py`/
  `build_category_localization.py`(재크롤링 시에만 도는 드문 작업)만 SQLite에 남고, 나머지는
  전부 Postgres 대상으로 전환.
  - docker-compose.yml — `postgres`(`pgvector/pgvector:pg16`) 서비스 신규 추가(볼륨
    `postgres_data`, `postgres/init.sql`로 vector/pg_trgm 확장 자동 생성, 호스트 포트
    5434 — NAS(UGREEN OS)가 5432/5433에 이미 네이티브 PostgreSQL을 쓰고 있어서 충돌 회피),
    `notion-sync` 서비스 제거, webapp/chat이 SQLite 파일 마운트 대신 `postgres` 서비스에
    `depends_on: condition: service_healthy`로 접속.
  - migrate_to_postgres.py — 신규: `items_core`/`raw_attrs`/`raw_tables`/
    `category_localization` 4개 "원본성" 테이블을 SQLite→Postgres로 COPY 프로토콜 이관.
  - pg_conn.py — 신규: 파생 테이블 스크립트 공용 Postgres 접속 헬퍼.
  - build_backlinks.py/build_acquisition.py/materialize_*.py(5개)/build_search_index.py —
    psycopg 기반으로 재작성(`DATABASE_URL` 접속, `?`→`%s`). `build_search_index.py`는
    SQLite FTS5(trigram) 대신 `pg_trgm` GIN 인덱스 기반 `items_search` 테이블로 교체.
    `build_acquisition.py`/`materialize_generic.py`는 개별 INSERT가 수만 건이라 psycopg
    pipeline 모드 적용(120초 타임아웃 → 각각 19.8초/43초). 마이그레이션 중 Postgres의
    엄격한 타입 검사로 드러난 버그 2건 수정(INTEGER 컬럼에 빈 문자열 삽입 시도, SQLite가
    관대하게 봐주던 큰따옴표 문자열 리터럴).
  - dho_webapp.py — sqlite3 → psycopg(`dict_row`)로 재작성. `rebuild_derived_tables()`가
    자식 프로세스에 넘기는 env를 `DHO_DB_PATH`→`DATABASE_URL`로 전환. `get_nav_groups()`의
    GROUP BY에 non-aggregate 컬럼 추가(Postgres 요구사항).
  - chat/lib/dho-db.ts — `node:sqlite` → `pg`(node-postgres, Pool)로 재작성.
    `sqlite_master`/`PRAGMA table_info` → `information_schema`, FTS5 bm25 →
    `pg_trgm word_similarity()`, `runSql`의 서브쿼리에 별칭 추가(Postgres 필수), bigint
    컬럼이 문자열로 오는 pg 기본 동작을 전역 타입 파서로 숫자 변환.
  - .env, .env.example — `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB` 추가,
    `NOTION_API_KEY`/`NOTION_ROOT_PAGE` 제거.
  - deploy.sh, README.md — notion-sync 관련 안내 전부 제거, Postgres 기준으로 갱신.
  - 로컬 Docker로 전체 파이프라인 실행(items_core 33,496/raw_attrs 149,381/
    item_backlinks 440,926건 등 원본과 일치 확인) + webapp/chat 스모크 테스트 + 실제
    챗봇 질문("가나돌 사령부가 뭐야?") end-to-end 검증 완료.
  - **NAS 실배포 완료**: `./deploy.sh`로 postgres+webapp+chat 기동, 기존
    `dho-notion-sync` 컨테이너 제거, `migrate_to_postgres.py` + 파생 테이블 8개 스크립트
    NAS Postgres 대상 실행, 최종 행 수 로컬과 일치 확인, webapp/chat/nginx-proxy 경유
    HTTPS까지 정상 동작 확인.
- **pgvector 아이템 시맨틱 검색 (Phase 2 완료)**: chat이 이제 정확한 이름 없이 개념/느낌으로도
  아이템을 찾을 수 있음.
  - build_embeddings.py — 신규: `items_search.search_text`를 OpenAI 임베딩 API
    (`text-embedding-3-small`, 1536차원)로 100건씩 배치 임베딩해서 `item_embeddings`
    테이블(HNSW 코사인 인덱스)에 저장. `requests` 직접 호출(sync_notion.py와 동일 컨벤션,
    `openai` 패키지 의존성 추가 안 함). `DERIVED_PIPELINE_SCRIPTS`(저장마다 자동 재실행)엔
    포함 안 함 — API 비용/시간 때문에 수동 실행 대상.
  - chat/lib/dho-db.ts — `semanticSearchItems()` 추가(ai-sdk `embed()` +
    `openai.textEmbeddingModel()`), pgvector 코사인 거리(`<=>`)로 검색.
  - chat/app/api/chat/route.ts — `semantic_search_items` 도구 등록 + SYSTEM_PROMPT에
    사용 시점(정확한 이름을 모르거나 개념으로 찾을 때) 안내.
  - requirements.txt/Dockerfile — `requests` 추가, `build_embeddings.py` 이미지에 포함.
  - .env/.env.example — `OPENAI_EMBEDDING_MODEL` 추가.
  - 로컬 33,496건 + NAS 33,496건 전체 임베딩 생성 완료(각 약 20~40분, API 비용 미미).
    품질 검증: 정답을 아는 항목을 다른 표현으로 질의했을 때 정답이 유사도 1위로 정확히
    나옴을 확인.
- NEXT_STEPS.md — Phase 1/2 완료 반영, Phase 3(Wiki.js)를 다음 세션에서 이어갈 항목으로 추가.

## 2026-08-05 | f0a1f8c

- build_search_index.py — 신규: `items_core`(name/title/description) +
  `raw_attrs`(속성 라벨/값)를 대상으로 한 FTS5 전문검색 인덱스(`items_fts`,
  trigram 토크나이저) 빌드 스크립트. 기존 `search_items`/`get_item_detail`/
  `get_backlinks`가 `name LIKE '%keyword%'`만 써서 인덱스를 못 타고(풀스캔),
  description·raw_attrs는 검색 대상에서 빠져있던 문제 해결.
- dho_webapp.py — `DERIVED_PIPELINE_SCRIPTS`에 `build_search_index.py` 추가해서
  원본 데이터 파이프라인 재실행 시 검색 인덱스도 항상 같이 갱신되게 함.
- chat/lib/dho-db.ts — `searchItems`/`getItemDetail`/`getBacklinks`의 키워드
  매칭 로직을 `findMatchingItems()` 헬퍼로 통합하고 FTS5 MATCH + `bm25()` 정렬로
  교체(3글자 미만 키워드는 trigram 인덱싱 한계로 기존 LIKE 폴백). MATCH 쿼리는
  큰따옴표로 감싸 구문(phrase) 검색을 강제해 공백 분리/FTS5 예약어 오인식을 방지.
- dho_structured.sqlite3 — `items_fts` 가상 테이블 신규 생성(33,496건 적재).

## 2026-08-05 | 0aa3c3b

- materialize_generic.py — `build_category_table`/`build_relation_tables`가 "1,500"처럼
  천단위 콤마 포함 숫자를 콤마 제거 없이 정수 판별해서, 콤마 있는 숫자 컬럼이 전부 TEXT로
  새고 원문 그대로(콤마 포함) 저장되던 문제 수정. `build_relation_tables`는 헤더별 값을
  먼저 모아 숫자 여부를 판별하는 2-pass 구조로 재구성, 전부 숫자면 `{header}_num INTEGER`
  컬럼 생성(콤마 제거 후 저장), 아니면 기존처럼 `{header}_text TEXT` 유지.
- materialize_cannon.py — INT_COLUMNS 파싱 정규식이 콤마에서 멈추는 첫 숫자 런만 잡아서
  "1,032" 같은 값이 관통력(penetration)에 **1**로 잘못 저장되던 별도 버그(콤마-TEXT
  문제보다 심각한 조용한 데이터 손상) 수정.
- dho_structured.sqlite3 — 위 수정 반영해 파생 테이블 7개 재생성(build_backlinks ->
  build_acquisition -> materialize_generic -> materialize_cannon -> materialize_recipe ->
  materialize_consumable -> materialize_tarotcard). 214개 테이블 전부 재생성 전/후 행 수
  일치 확인, 백업은 `dho_structured.sqlite3.bak-before-comma-fix`로 보존(커밋 대상 아님).
- openwebui_tool_dho_sql.py — `format_number()` 추가, `run_sql` 반환 결과의 숫자 값에
  세자리마다 콤마를 붙여 반환하도록 변경(`item_id`/`row_index`/`position`/`*_id` 같은
  식별자 컬럼은 수량이 아니므로 제외).
- chat/lib/dho-db.ts — `formatNumber()`를 위 Python 로직 그대로 포팅, `runSql` 결과에
  동일하게 적용.

## 2026-08-05 | 1a5e423

- build_acquisition.py — `item_detail_list`(필요/보상/연결된 장소 등 "종류/내용" 표 공유
  테이블)에 `content_qty` 컬럼 추가해서 근본 원인 수정. 지금까지 `split_multi_links()`가
  링크 있는 셀은 링크 텍스트만 취하고 뒤에 붙은 수량/랭크("탐색 1, 고고학 2, 이탈리아어 1"
  의 1/2/1, "구입 발주서(카테고리 1) 5"의 5)를 통째로 버려서, 이 데이터를 쓰는 모든
  경로(chat의 `run_sql`/`get_item_detail`, 지난 세션에 chat 쪽에서만 임시로 raw_tables를
  재파싱해 복구했던 `get_backlinks`의 qty)가 전부 수량 정보 없이 동작하고 있었음.
  `split_multi_links_with_qty()` 신규 — 셀을 콤마로 나눈 세그먼트 수와 링크 수가 같고 각
  세그먼트가 해당 링크 텍스트로 시작할 때만(전체 셀의 약 88%) 신뢰하고 뒤에 남는 숫자를
  수량으로 추출, 조건이 안 맞는 예외 케이스(약 12% — 던전/퀘스트 "필요"에 연결된 퀘스트
  설명처럼 자유 텍스트에 링크가 여러 개 섞인 셀)는 안전하게 수량 없이 이름만 반환해서
  회귀 없음(기존 `split_multi_links()`는 다른 3곳에서 그대로 씀 — 안 건드림). 실제 DB
  전수 스캔(22,717개 링크 셀)으로 세그먼트/링크 수 불일치(1,895건)·접두어 불일치(747건)
  비율 확인 후 구현, 재실행 후 quest 16029 보상(발주서 qty=5)/quest 15390 필요(탐색=1,
  고고학=2, 이탈리아어=1)/quest 15399 예외 케이스(안전하게 qty=NULL로 폴백, 크래시나
  오탐 없음) 직접 검증. `item_detail_list` 총 행 수(99,800) 불변 확인(컬럼만 추가, 행
  손실 없음), qty 채워진 행 31,640건. chat의 `SELECT *` 기반 `acquisitionInfo()`가 코드
  변경 없이 `content_qty`를 자동으로 반환하는 것도 확인 — 지난 세션에 chat에서 임시로
  만든 `get_backlinks`의 raw_tables 재파싱 로직과 동일한 결과(발주서 top10:
  59/56/56/55/55/55/54/54/52/52)를 이제 `item_detail_list` 직접 조회만으로 재현됨.
  `rebuild_derived_tables()`(웹앱 저장 트리거) 전체 파이프라인 재실행으로 기존 테이블들
  회귀 없음 확인, `/`, `/quest`, `/quest/15390`, `/cannon`, `/cannon/new`, `/assistant`
  웹앱 라우트 재확인
- dho_webapp.py, build_backlinks.py, build_acquisition.py, materialize_generic.py,
  materialize_cannon.py, materialize_recipe.py, materialize_consumable.py,
  materialize_tarotcard.py, Dockerfile — webapp과 chat이 서로 다른 데이터를 볼 수 있다는
  사용자 지적으로 발견: `item_backlinks`/`item_acquisition_*`/`item_detail_list`/카테고리
  전용 테이블(211개) 전부 `raw_attrs`/`raw_tables`에서 파생되는데, webapp의 항목 생성/수정
  라우트는 이 두 테이블에만 쓰고 파생 테이블은 전혀 안 건드려서 — 지금 이 순간도 webapp으로
  추가/수정한 항목은 chat의 `get_item_detail`/`get_backlinks`에 안 잡히는 상태였음(가정이
  아니라 코드로 확인). 사용자가 "동기 재생성"을 선택 — `_save_item()` 저장 직후
  `rebuild_derived_tables()`가 파생 스크립트 7개(build_backlinks -> build_acquisition ->
  materialize_generic/cannon/recipe/consumable/tarotcard)를 서브프로세스로 순서대로
  재실행해서 chat이 곧바로 같은 데이터를 보게 함. 스크립트들의 DB 경로를 하드코딩된
  `Path(__file__).parent / "dho_structured.sqlite3"`에서 `DHO_DB_PATH` 환경변수로
  오버라이드 가능하게 변경(webapp/chat과 동일한 관례 — 서브프로세스에 webapp 자신의 DB_PATH를
  그대로 넘겨줌). Dockerfile에 이 7개 스크립트를 추가로 COPY(기존엔 dho_webapp.py만 담겨서
  스크립트 자체가 컨테이너에 없었음 — 로컬에서만 동작하고 NAS 배포본에선 무동작이었을 버그).
  로컬에서 실제 7개 스크립트를 실행해 전체 재생성 시간 측정(약 12초, item_backlinks
  440,926건/item_detail_list 99,800건 등 기존 CHANGELOG 기록과 정확히 일치하는 것으로
  안전성 확인 후 진행). subprocess 인코딩 이슈 발견 및 수정 — 자식 스크립트의 한글 출력이
  플랫폼 로케일에 따라 깨져서 부모가 UTF-8로 디코드할 때 UnicodeDecodeError가 나던 문제,
  `PYTHONUTF8=1` 환경변수 + `encoding="utf-8"` 명시로 고정. Flask test_client로 실제
  `/privateFarm/new` POST → 파생 테이블(`privateFarm`) 행 수 즉시 반영(5→6) → 정리 후
  재생성으로 원복(6→5) 전체 흐름 검증 완료. 기존 라우트(`/`, `/cannon`, `/cannon/new`,
  `/assistant`) 회귀 없음 확인
- chat/lib/dho-db.ts, chat/app/api/chat/route.ts — `get_backlinks`가 "몇 건 참조하는지"만
  알려주고 "몇 개 주는지"(수량)는 안 보여준다는 피드백으로 발견: item_detail_list의
  content_name은 링크 텍스트만 담고(예: "구입 발주서(카테고리 1)"), 정작 수량은 원본
  raw_tables 셀 텍스트에만 남아있음(예: "구입 발주서(카테고리 1) 5" — build_acquisition.py의
  `split_multi_links()`가 링크가 있는 셀은 링크 텍스트만 취하고 뒤에 붙은 숫자를 버리기
  때문. `item_detail_list` 테이블 자체의 데이터 손실이라 Text-to-SQL로 직접 조회해도
  똑같이 못 봄 — 이번엔 파이프라인/DB 재빌드 대신 chat 쪽에서만 복구).
  `attachQuantities()` 신규: backlink 항목과 같은 (category,item_id,label) 키로
  raw_tables를 찾아 대상 아이템 링크가 있는 셀 텍스트에서 수량을 직접 추출해 `entries`에
  `qty` 필드로 붙임(수량 개념이 없는 링크는 null). entries는 이제 qty 내림차순으로
  정렬되고, 이를 위해 SQL 단계의 `LIMIT 50`을 `RAW_ENTRY_FETCH_CAP=500`으로 넉넉히 올린
  뒤 qty 계산 후 `ENTRY_OUTPUT_CAP=50`으로 재정렬-컷 — 기존엔 source_item_id 순으로 앞
  50건만 봐서 실제 최댓값(발주서 최대 59개 주는 퀘스트)을 완전히 놓치고 있었음(정렬 없는
  50건 안에서 최대 22로 보였음). `node --experimental-sqlite`로 실제 DB에 대고 "발주서"
  키워드 전체 변형을 합산 재현 — 상위 10개가 실제 최댓값(59/56/56/55...)으로 정확히
  나오는 것 확인. 도구 설명에도 "entries는 이미 qty 내림차순 정렬이니 재정렬할 필요
  없음" 명시. `npm run build`/`npm run lint` 통과
- chat/lib/dho-db.ts, chat/app/api/chat/route.ts — 신규 도구 `get_backlinks` 추가. 사용자가
  "퀘스트의 보상 아이템중에 발주서를 가장 많이 주는 퀘스트 10개만 정리해줘" 같은 역방향
  질문("어떤 항목이 이걸 참조/포함하는가")을 물었을 때 도구 호출이 15개 넘게 쌓이고도
  답을 못 내는 걸 확인 — 기존 `get_item_detail`의 "획득_방법"은 정방향(이 항목 자신을
  어디서 얻는지)만 다뤄서 이런 질문엔 애초에 못 쓰고, 모델이 item_acquisition_*/
  item_detail_list를 find_tables·get_table_schema로 맨땅에서 탐색하다 스텝을 다 썼음.
  웹앱 상세 페이지 "이 항목을 참조하는 곳" 섹션이 이미 같은 문제(역방향 조회)를
  `item_backlinks` 테이블로 풀어놨던 것을 그대로 재사용 — 키워드로 아이템을 찾은 뒤
  source_category별 개수 + 목록(최대 50건)을 반환. 시스템 프롬프트에도 "역방향 질문엔
  get_backlinks를 바로 쓰고 맨땅 탐색하지 말라" 명시. `node --experimental-sqlite`로
  실제 DB에 대고 "발주서" 키워드 테스트 — quest 138건/104건 등 정확한 backlink 카운트
  확인. `npm run build`/`npm run lint` 통과
- chat/lib/error-log.ts(신규), chat/app/logs/page.tsx(신규), chat/app/api/chat/route.ts,
  chat/app/page.tsx, docker-compose.yml, chat/.gitignore — 신규: 챗봇 서버 에러 로그 조회
  페이지(`/chat/logs`). 지금까지 서버 에러가 나면 `docker compose logs`로 SSH 접속해서
  확인해야 했는데, 사용자가 페이지로 바로 볼 수 있게 해달라고 요청. `route.ts`의 POST
  핸들러를 try/catch로 감싸고(요청 파싱 등 스트리밍 시작 전 에러) `streamText`에
  `onError` 콜백을 추가(스트리밍 중 에러, 예: OpenAI API 키/네트워크 오류)해서 두 경로
  모두 `error-log.ts`의 `logError()`로 JSONL 파일에 기록. `/logs` 페이지는 이 파일을
  읽어 기존 `JsonValue` 컴포넌트로 표 형태로 보여줌(최신순, 최대 200건). 로그 파일 경로는
  `DHO_CHAT_LOG_PATH` 환경변수(기본값 로컬 `.data/errors.jsonl`) — 배포 환경은
  docker-compose.yml에 named volume(`chat_logs`)을 추가해 컨테이너 재시작/재배포에도
  로그가 유지되도록 함(dbsql 프로젝트 폴더는 read-only 마운트라 로그를 못 씀 → 별도
  volume 필요). 로컬에서 OPENAI_API_KEY 없이 실제로 스트리밍 에러(AI_LoadAPIKeyError)와
  잘못된 요청 바디(JSON 파싱 에러) 둘 다 유발시켜 파일에 기록되고 `/logs` 페이지에
  표로 렌더링되는 것까지 확인. `npm run build`/`npm run lint` 통과(Turbopack이
  `error-log.ts`의 동적 파일 경로 때문에 NFT 관련 경고 1건을 내지만 빌드 실패는 아님 —
  표준 출력 번들에 불필요한 파일이 약간 더 포함될 수 있다는 경고, 기능과는 무관)
- chat/app/page.tsx — 도구 호출(get_item_detail 등) 결과 `<details>`를 완료 시 자동으로
  펼쳐서 보여주던 것 제거. 사용자 피드백: 검색할 때마다 원본 쿼리 결과 표가 통째로 펼쳐져
  화면을 다 차지하는데 필요한 건 최종 답변뿐 — 이제 기본 접힘 상태로 두고, 궁금하면
  `<summary>`를 클릭해서 직접 펼쳐볼 수 있게만 유지. 최종 답변 텍스트는 기존
  `MarkdownText`(표/목록 렌더링)가 그대로 처리
- templates/base.html — `<meta name="viewport">` 태그 추가(근본 원인 수정: 이게 없어서
  기존 `@media (max-width: 768px)` 규칙이 모바일에서 전혀 발동하지 않고 있었음). 토글 버튼
  (`#nav-toggle`)과 백드롭(`#sidebar-backdrop`)을 추가해 좁은 화면에서 사이드바를 슬라이드인
  드로어로 열고 닫는 순정 JS 삽입
- static/style.css — 모바일(≤768px) 사이드바를 `display:none` 대신 `position:fixed` 드로어
  (`.shell.sidebar-open`로 토글)로 전환, 햄버거 버튼/백드롭 스타일 추가. 추가로 ≤640px에서
  `.row`(속성/표 라벨-값)를 세로 스택으로, `.form-row`/`.form-table-block`(항목 생성/수정 폼)을
  단일 컬럼으로, `.category-grid`/`.backlink-list`의 grid `minmax`를 좁은 화면에 맞게 축소.
  `.shell`의 `height: 100vh`가 모바일 주소창 유무에 따라 실제 화면보다 커지면서
  `overflow:hidden`과 겹쳐 콘텐츠가 잘리던 문제도 `height: 100dvh` 폴백으로 수정
- chat/app/page.tsx — `min-h-screen`(100vh) → `min-h-dvh`로 교체(모바일 주소창/키보드에 따라
  하단 입력창이 화면 밖으로 밀리는 문제 방지). 도구 호출 `<summary>`의 공백 없는 JSON 텍스트와
  메시지 버블 전체에 `break-all`/`break-words`를 추가해 좁은 화면에서 가로 스크롤이 생기던
  문제 수정. Next.js(v16.2.12) App Router는 viewport meta를 기본 자동 삽입하는 것을
  `node_modules/next/dist/docs`에서 확인(별도 대응 불필요)
- Flask test_client로 `/`, `/cannon`, `/cannon/<id>`, `/cannon/new`, `/cannon/<id>/edit`,
  `/assistant` 200 확인 + 렌더링 결과에 viewport meta/nav-toggle 마크업 포함 확인,
  `npm run build`/`npm run lint` 통과 확인. 실제 브라우저 모바일 에뮬레이션 육안 확인은
  이번 세션에서 미완(다음 확인 필요)

## 2026-08-04 | 77f86c6

- deploy.bat — 신규: `& "C:\Program Files\Git\bin\bash.exe" ./deploy.sh` 타이핑이 번거롭다는
  피드백으로 더블클릭 실행용 런처 추가(인자 그대로 전달, Git Bash 미설치 시 안내 후 종료,
  종료 후 pause로 결과 확인 가능). 한글 주석/echo 문구를 넣었더니 cmd.exe가 UTF-8 멀티바이트
  줄을 파싱하다 다음 줄 앞부분까지 깨뜨리는 문제 발견(BOM 추가, `chcp 65001` 둘 다 시도했지만
  재현됨) — batch 파일 자체는 ASCII만 쓰도록 전부 영어로 작성해 해결. `deploy.bat webapp`
  실제 실행으로 전송→빌드→기동까지 정상 동작 확인(컨테이너 `Running`)
- deploy.sh — `dho_structured.sqlite3`를 전송 제외 목록에 추가. webapp의 항목 추가/수정
  기능으로 서버 쪽 DB가 로컬보다 최신일 수 있어서, 배포할 때마다 로컬(구버전)로 덮어써버리는
  사고를 막음. rsync는 --exclude된 파일을 비교 대상에서 빼서 --delete로도 안 건드리고, tar는
  아카이브에 없는 파일이라 추출 시 서버 파일이 그대로 유지됨(두 전송 모드 모두 안전).
  관련 안내 메시지/주석도 함께 정리
- deploy.sh, deploy.config.example — 비밀번호 인증(sshpass)/원격 `sudo docker compose`를
  SSH 키 인증(`DEPLOY_KEY`) + 원격 사용자를 docker 그룹에 넣는 방식으로 교체. 사용자가 겪던
  "docker build가 deploy에서 처리 안 돼서 매번 직접 SSH로 들어가서 처리" 문제의 원인은 두
  가지였음 — (1) sshpass 미설치라 ssh가 물어볼 때마다 수동 입력 필요, (2) 최근 추가된
  `sudo docker compose`가 pty 없는 원격 세션에서 실행돼 sudo 비밀번호를 못 받고 조용히
  실패. NAS(`deitrihi@192.168.0.200`)에 전용 키(`~/.ssh/id_ed25519_nas`) 등록 +
  `usermod -aG docker deitrihi`로 sudo 없이 docker 접근 가능하게 만든 뒤 `./deploy.sh`
  실행으로 비밀번호 프롬프트 0회, 전송→빌드→기동까지 한 번에 끝나는 것 실제 확인
  (webapp/chat 컨테이너 정상 기동). `deploy.config`의 평문 `DEPLOY_PASSWORD`도 제거
  (rsync 데몬 인증용 `DEPLOY_RSYNC_PASSWORD`만 별도 유지, SSH 인증과는 무관)
- deploy.sh — 사용자가 `wsl ./deploy.sh`로 실행하다 `DEPLOY_KEY=~/.ssh/...`를 못 찾는 오류 발견
  (WSL 홈 디렉터리가 Git Bash와 별개 파일시스템). WSL의 rsync로 DB(245MB) 증분 전송하려던
  용도였는데, 같은 LAN이라 Git Bash의 tar 전체 전송도 충분히 빨라 WSL 없이 Git Bash로만
  실행하기로 결정 — 스크립트 상단에 안내 주석 추가
- chat/app/components/rich-content.tsx(신규), chat/app/page.tsx, chat/package.json — 챗봇
  응답이 항상 raw 텍스트(`<span>`)로만 나오던 문제 수정. 시스템 프롬프트는 "표/목록을
  활용해서" 답하라고 지시하는데 프론트는 마크다운을 파싱 안 해서 `| 이름 | 값 |` 같은
  원문이 그대로 보였음. `react-markdown`+`remark-gfm`(표/취소선 등 GFM)+`remark-breaks`
  (마크다운 미사용 응답도 기존처럼 단일 줄바꿈 유지)로 텍스트 파트를 렌더링하도록 교체.
  tool 호출 파트도 `JSON.stringify` 한 줄 표시 대신 `<details>`로 접어두고(스트리밍 중엔
  접힘, 완료 시 자동 펼침), 결과가 배열-of-객체면 표로, 객체면 key-value 목록으로 재귀
  렌더링하는 `JsonValue` 컴포넌트로 교체(list_categories/get_item_detail/run_sql 등 6개
  도구 결과 전부 공통 처리). `npm run build`/`npm run lint` 통과, dev 서버로 페이지 200
  렌더링 확인(실제 LLM 응답 스트리밍은 API 키 미설정 환경이라 미검증)
- chat/app/api/chat/route.ts, chat/app/page.tsx — 실사용 중 발견: 도구 호출이 많이 필요한
  질문("포술을 얻을 수 있는 NPC 위치/이름")에서 `stopWhen: stepCountIs(8)`에 정확히
  걸려(스크린샷에 도구 호출 8개) 최종 답변 텍스트를 생성할 스텝 없이 스트림이 그냥
  끝나버리는 버그 수정 — 사용자에게는 아무 응답 없이 "멈춘" 것처럼 보였음. 스텝 한도를
  16으로 상향. 앞으로도 한도에 걸릴 가능성은 남아있어, 마지막 assistant 메시지가 텍스트
  파트 없이 끝나면(스트리밍 종료 후) "도구 호출 한도 도달" 경고 문구를 표시하도록
  `page.tsx`에 fallback 추가
- deploy.sh — 1/4 로컬 빌드 검증 단계를 docker가 실제로 동작할 때만 실행하도록 수정.
  WSL로 실행할 때(rsync 때문에 필요) Docker Desktop WSL 통합이 안 붙어 있으면 `/mnt/c`를
  통해 보이는 Windows docker.exe가 "WSL Integration을 켜라"는 안내문을 콘솔에 직접 찍고
  종료 코드 0으로 끝나버려서(stdout/stderr 캡처로 안 잡힘) `command -v`/exit code로는 구분이
  안 됐음 — `docker info` 출력에 "Server Version" 문자열이 실제로 캡처되는지로 판별하도록
  변경, Git Bash(정상)/WSL(통합 안 됨) 양쪽에서 직접 확인. 이 단계는 필수가 아니라 사전
  검증용이라 안 되면 그냥 건너뛰고 4/4(NAS에서 빌드)로 진행됨
- deploy.sh, deploy.config.example — rsync 데몬(NAS의 "Rsync 백업 서비스") 전송 모드 추가.
  SSH 위에서 rsync를 돌리는 기존 방식은 UGREEN OS에서 admin 그룹 계정의 euid 상승 실패로
  "invalid path" 오류가 나는 걸 확인했는데(DEPLOY_TRANSFER=tar로 우회 가능하게 해뒀던 문제),
  NAS의 Rsync 백업 서비스(데몬, 포트 873)를 켜고 `DEPLOY_RSYNC_TARGET`(모듈/하위경로,
  예: `docker/dho_dbsql`)을 설정하면 이 경로를 아예 안 타서 문제없이 동작하는 것을 실제
  NAS에 대고 읽기/쓰기/삭제까지 직접 확인함. 전송 방식 우선순위를 rsync 데몬 → SSH 위
  rsync → tar 순으로 정리(`DEPLOY_RSYNC_TARGET` > `DEPLOY_TRANSFER` > 자동판별).
  `DEPLOY_RSYNC_PASSWORD`(데몬 비밀번호가 DEPLOY_PASSWORD와 다를 때만)도 추가
- dho_webapp.py, templates/base.html, templates/chat.html(신규), static/style.css — 왼쪽 사이드바
  하단에 "chat.ai" 메뉴 추가. `/assistant` 라우트가 base.html 레이아웃(사이드바 유지) 안에
  `<iframe src="{{ chat_url }}">`로 챗봇을 임베드. wrapper 라우트 경로를 `/chat`으로
  시작하지 않게 잡은 이유: 운영 환경에서는 nginx가 외부 도메인 443 하나로 들어온 요청을
  `/`→webapp:5050, `/chat`→chat:3000로 나눠 프록시해주는데, `location /chat`은 접두어
  매칭이라 `/chat-ai`처럼 "chat"으로 시작하는 경로는 전부 그 규칙에 걸려서 chat
  컨테이너(3000)로 잘못 넘어가 버림(webapp까지 요청이 오지도 못하고 chat 쪽에 없는
  라우트라 404). 게다가 nginx 없이 webapp에 직접 붙었을 땐 `/<category>` 캐치올 라우트가
  먼저 "chat"을 존재하지 않는 카테고리로 처리해 또 다른 404를 냄(사용자가 애초에 겪은
  버그 원인). 두 문제를 한 번에 피하려고 wrapper 경로를 아예 `/assistant`로 정함
  (처음엔 `/chat-ai`로 했다가 nginx 접두어 충돌로 404 재발 확인 후 변경).
  iframe 대상 주소는 `DHO_CHAT_URL` 환경변수로 지정(기본값 `/chat` — nginx가 같은
  origin에서 알아서 chat 컨테이너로 넘겨주므로 브라우저가 포트를 몰라도 됨. nginx 없이
  webapp을 직접 접속해서 테스트할 때만 `DHO_CHAT_URL=http://<host>:3000/chat`처럼
  절대경로로 오버라이드)
- deploy.sh — 소스 전송 전에 로컬에서 `docker compose build`로 먼저 빌드해보는 단계(1/4) 추가.
  실제 이미지 빌드는 그대로 NAS에서 `docker compose up --build`로 하지만(사용자가 그 방식을
  선택), 256MB 넘는 DB까지 전송한 뒤 NAS에서 빌드가 깨진 걸 알게 되는 상황을 막으려고 로컬
  사전 검증만 추가. bash -n 문법 확인 + 가짜 호스트로 전체 흐름(빌드 성공 → 전송 단계에서
  의도적으로 실패)까지 실행해서 빌드 실패 시 이후 단계로 안 넘어가는 것 확인
- deploy.config.example — `DEPLOY_PATH` 기본값을 실제 NAS 경로(`/volume1/docker/dho_dbsql`)로
  갱신, ControlMaster 제거 반영 안 됐던 비밀번호 관련 주석도 같이 수정
- chat/next.config.ts, chat/app/page.tsx, chat/Dockerfile, docker-compose.yml — nginx가 chat을
  `/chat` 서브패스로 프록시할 때 404 나던 문제 수정. 원인은 Next.js `basePath` 미설정 —
  nginx는 `/chat` 접두어를 안 벗기고 그대로 전달하는데(`proxy_pass http://host:3000;`, URI
  없음), 앱은 자기가 루트(`/`)에 떠 있다고 생각해서 `/chat/*` 경로에 매칭되는 라우트가 없어
  전부 404였음. `next.config.ts`에 빌드타임 `NEXT_BASE_PATH` 환경변수로 `basePath` 설정
  (안 주면 빈 값 — 로컬 `npm run dev`는 그대로 루트에서 동작), `NEXT_PUBLIC_BASE_PATH`로
  클라이언트에도 노출. `app/page.tsx`의 `useChat` API 경로(`/api/chat`)도 이 값으로 접두어를
  붙이도록 수정 — basePath는 next/link 등 Next.js 자체 기능에만 자동 적용되고 수동 fetch
  경로는 직접 붙여줘야 함. `Dockerfile`은 `ARG NEXT_BASE_PATH`를 받아 빌드 시 주입,
  `docker-compose.yml`의 chat 서비스에 `build.args: NEXT_BASE_PATH=/chat` 추가. 로컬에서
  이미지 재빌드 후 컨테이너로 `/`(404, 의도됨) `/chat`(200) `/chat/api/chat`(200) `/chat/_next/
  static/...` 에셋 경로까지 전부 컨테이너 레벨에서 직접 확인 완료
- deploy.sh — ControlMaster/ControlPersist(ssh 연결 재사용) 제거. 실사용 중 Windows의 ssh
  포트에서 `mux_client_request_session: read from master failed: Connection reset by peer`로
  깨지는 것 확인 — 비밀번호를 한 번만 물어보게 하려던 최적화였는데 안정성이 더 중요해서
  제거. 이제 비밀번호 인증 + sshpass 미설치 시 단계별로 여러 번 물어볼 수 있음
- deploy.sh, deploy.config.example — 신규: 원격 서버(NAS)로 프로젝트를 전송하고
  `docker compose up -d --build`까지 자동으로 실행하는 배포 스크립트. SSH 접속 정보(주소/
  계정/비밀번호/원격 경로)는 git에 안 올라가는 `deploy.config`(예시는 `deploy.config.example`)
  에서 읽음. 비밀번호 인증 시 `sshpass`가 있으면 자동 입력, 없으면 ssh가 직접 물어보되
  ControlMaster로 연결을 재사용해서 배포 1회당 한 번만 묻게 함. 전송은 `rsync`가 있으면
  우선 사용(증분 전송), 없으면 `tar | ssh` 파이프로 대체. `dho_cache.sqlite3`(1.5GB, 배포에
  안 씀)/`chat/node_modules`/`__pycache__` 등은 전송 제외 목록에 포함. `deploy.config` 없이
  실행 시 안내 메시지 + 종료, 필수 값 누락 시 어떤 값이 비었는지 알려주도록 검증 로직 확인함
  (실제 서버 접속까지는 미검증 — 로컬에서 문법 검사와 exclude 패턴 동작만 확인)
- .gitignore — `deploy.config` 추가 (SSH 자격증명이라 커밋되면 안 됨)
- Dockerfile, requirements.txt, .dockerignore — 신규: dho_webapp.py 배포용. python:3.13-slim +
  gunicorn(2 workers)으로 구동, DB(dho_structured.sqlite3)는 이미지에 안 담고 볼륨 마운트
  (이미지 크기/재빌드 부담 줄이려고 chat/Dockerfile과 같은 방침). 로컬에서 `docker build` +
  `docker run`으로 실제 컨테이너 기동, 페이지 렌더링, 항목 생성(쓰기) 전부 확인 완료
  (테스트 데이터는 정리함)
- dho_webapp.py — `DB_PATH`를 `DHO_DB_PATH` 환경변수로 오버라이드 가능하게 변경(기존 기본값은
  그대로 유지). chat/ 컨테이너와 동일한 관례
- docker-compose.yml — `webapp` 서비스 추가: `dho_structured.sqlite3`를 컨테이너에 읽기-쓰기로
  단일 파일 마운트(항목 추가/수정 기능이 DB에 직접 쓰므로 chat 서비스와 달리 read-only 아님),
  5050 포트로 노출. 상단 설명 주석을 webapp+chat 두 서비스를 함께 설명하도록 갱신
- dho_webapp.py — 항목 추가/수정 기능 신규: `/<category>/new`(생성), `/<category>/<item_id>/edit`
  (수정) GET/POST 라우트 추가. 조회용 `get_db()`(읽기 전용)와 별개로 `get_write_db()`를 추가해서
  쓰기 요청에서만 씀. 사용자가 추가한 항목은 `item_id`를 900000000부터 순번 할당(원본 재크롤링과
  안 겹치게). 속성은 라벨/값 반복 입력, 표는 탭으로 구분된 텍스트(엑셀 복붙 가능)를 첫 줄=헤더로
  파싱해서 저장 — 링크/이미지 편집은 범위 밖(v1)
- templates/item_form.html — 신규: 항목 생성/수정 폼. 속성/표 행을 JS(`<template>` + clone)로
  동적 추가/삭제
- templates/category.html, templates/item.html — "새 항목 추가"/"수정" 버튼 추가
- static/style.css — 폼 스타일(`.item-form`, `.form-row`, `.form-table-block`,
  `.btn-add-row`/`.btn-remove-row`/`.btn-primary` 등) 추가
- static/style.css — 표 색상 대비 개선: `--table-border`/`--table-head-bg`를 표 전용 변수로
  분리(기존 `--border`는 사이드바/카드 등에 계속 쓰이므로 유지). 다크모드에서 테두리/헤더 배경이
  카드 배경과 거의 구분 안 되던 문제 수정, `th` 글자색도 `--muted` → `--fg`로 변경
- static/style.css — `.table-scroll`에 `white-space: normal` 추가. 부모 `.row-value`의
  `white-space: pre-wrap`이 상속되면서 `<table>` 앞뒤의 템플릿 들여쓰기 공백이 빈 줄로
  렌더링되던 버그 수정 (표 있는 행 위아래로 2줄씩 여백이 생기던 문제)
- templates/item.html — `.row-value` 안 `{% if %}`/`{% else %}`/`{% endif %}` 경계에 Jinja
  공백 제거 문법(`{%-`, `{{-`, `-%}`) 추가. `trim_blocks`/`lstrip_blocks`는 `{% %}` 블록에만
  적용되고 `{{ }}` 출력 태그는 안 건드려서, 속성 값 앞에 줄바꿈+들여쓰기가 그대로 남아
  라벨과 값이 위아래로 떨어져 보이던 버그 수정
- static/style.css — `.row` 패딩 `9px 0` → `7px 0`, 표 `line-height`/셀 패딩 축소로 목록
  줄 간격을 전반적으로 조밀하게 조정
- dho_webapp.py, templates/item.html — `with_links` Jinja 필터 신규: 셀 텍스트 안에서 링크에
  해당하는 부분을 실제 `<a>`로 치환해서 렌더링. 기존엔 텍스트 전체(get_text() 결과, 링크 텍스트
  포함)와 링크 목록을 따로 렌더링해서 같은 내용이 줄만 바뀌어 중복 표시되던 버그 수정
- static/style.css — `.main-col`에 `min-height: 0` 추가. grid item의 기본 `min-height: auto`
  때문에 `main`의 `overflow-y: auto`가 실제로는 동작 안 하고 `.shell`의 `overflow: hidden`이
  넘치는 내용을 그냥 잘라버리던 버그 수정 (본문 스크롤이 전혀 안 되던 문제)

- chat/ — 신규 서브프로젝트: OpenWebUI를 대체하는 Vercel AI SDK 기반 Text-to-SQL 챗봇
  프론트엔드 (Next.js App Router). `openwebui_tool_dho_sql.py`의 6개 Tool 함수를
  `chat/lib/dho-db.ts`로 포팅(Node.js 내장 `node:sqlite`로 `dho_structured.sqlite3`
  읽기 전용 접근). `chat/app/api/chat/route.ts`(streamText + stepCountIs(8) 멀티스텝
  도구 호출), `chat/app/page.tsx`(다크 테마 채팅 UI). `chat/.env.local.example`,
  `chat/README.md` 추가. 기존 openwebui_tool_dho_sql.py는 삭제 안 하고 그대로 둠
- chat/Dockerfile, chat/.dockerignore, chat/next.config.ts — 신규/수정: Next.js
  `output: "standalone"` + node:24-alpine 멀티스테이지 빌드로 원격(NAS) 배포용 이미지
  구성. 로컬에서 `docker compose build chat` 빌드 성공 + 컨테이너 기동 + 실제 OpenAI API
  엔드포인트까지 요청 도달(플레이스홀더 키라 401 응답으로 배선 확인, 실응답은 미검증)
  까지 확인
- docker-compose.yml — openwebui 서비스를 chat 서비스(`build: ./chat`)로 교체.
  `dbsql/` 폴더 전체를 컨테이너에 읽기 전용 마운트(`DHO_DB_PATH`로 경로 지정),
  `OPENAI_API_BASE_URL`/`OPENAI_API_KEY`/`OPENAI_MODEL` 환경변수 사용
- .env.example — `OPENWEBUI_*` 변수명을 `OPENAI_*`로 변경(더 이상 openwebui 전용이
  아니므로)
- chat/README.md — NAS 등 원격 서버로의 Docker 배포 절차(rsync로 프로젝트 전송 →
  .env 준비 → `docker compose up -d --build chat`) 추가
- chat/app/api/chat/route.ts — `createOpenAI()` 호출을 모듈 최상단에서 POST 핸들러
  내부로 이동. Next.js 빌드가 모듈 최상단의 `process.env.OPENAI_API_BASE_URL`을
  빌드 타임(값 없음)에 인라인해버려서, 컨테이너 실행 시 docker-compose가 넣어주는
  런타임 환경변수를 계속 무시하고 `AI_InvalidArgumentError: baseURL must be a
  non-empty string`가 나던 버그 수정. NAS 실배포 중 발견(모든 질문이 스트리밍 없이
  바로 500)
- Synology NAS(`/volume1/docker/dho_chat`) 실배포 완료. 배포 과정에서 발견된 이슈:
  robocopy `/XD`가 `chat\node_modules`처럼 백슬래시 포함 경로를 못 매칭해서
  node_modules/.next/.git이 잘못 복사됨(NAS에서 삭제로 해결), NAS에 이미 있던
  구버전 `.env`(`OPENWEBUI_*` 변수명, 실제 키 포함)를 `OPENAI_*`로 현지에서 변수명만
  치환, Windows SMB로 복사된 `dho_structured.sqlite3`를 컨테이너 비루트 사용자가
  못 읽던 권한 문제(`chmod -R a+rX`로 해결— 향후 재동기화 시 재발 가능, 매번 재실행
  필요)
- build_backlinks.py — 신규: raw_attrs.links_json/raw_tables 셀 링크를 전부 스캔해서
  정방향 링크(이 항목 -> 다른 항목)를 뒤집은 `item_backlinks` 인덱스 테이블 생성
  (440,926건, 중복 제거 후). "이 항목을 참조하는 곳" 백링크 섹션의 데이터 소스
- dho_webapp.py — `get_backlinks()` 추가: 소스 카테고리별로 묶어 뱃지(개수)+목록 형태로
  반환, 카테고리당 최대 30건만 노출하고 나머지는 "OO 외 N건 더"로 표시(흔한 항목은
  backlink가 최대 6,468건까지 있음). `item_detail()`에 연결
- templates/item.html, static/style.css — 백링크 섹션(뱃지 + 2단 그리드 목록) 추가.
  Jinja 템플릿에서 dict 키를 "items"로 쓰면 `dict.items()` 내장 메서드와 충돌해 렌더링이
  깨지는 걸 발견 → "entries"로 변경
- dho_webapp.py — `get_list_columns()` 추가: raw_attrs에서 카테고리별 속성 라벨의 평균
  글자 수를 계산해 짧고(≤20자) 분류값스러운 속성만 최대 7개까지 카테고리 목록 표의
  컬럼으로 자동 선정(장문 속성은 자연히 제외). `category_list()`를 이름 목록에서
  라벨-값 피벗 데이터 표로 재작성, 컬럼 값이 전부 숫자면 정렬 시 `CAST(...AS INTEGER)`로
  진짜 숫자 정렬. `sort`/`dir` 쿼리 파라미터로 컬럼 클릭 정렬 지원(파라미터는 실제 컬럼
  라벨 화이트리스트와 대조 후에만 SQL에 사용 — 인젝션 방지). 속성 컬럼이 없는 카테고리는
  기존 단순 이름 목록으로 자동 폴백
- templates/category.html, static/style.css — 통계 컬럼 표 + 정렬 가능한 헤더(▲▼ 표시)
  렌더링 추가
- build_structured_db.py — `parse_cell()`의 `get_text("\n", strip=True)`가 인라인 링크/툴팁
  경계마다 텍스트 조각을 strip 후 "\n"으로 이어붙이면서 원본 공백을 잃고 표 셀이 줄바꿈
  투성이로 깨지던 버그 수정. 구분자 없는 `get_text().strip()`으로 교체 (원본 텍스트 노드가
  이미 필요한 공백을 포함하고 있어 그대로 이어붙이면 원본과 동일하게 읽힘)
- dho_structured.sqlite3 — 위 수정 반영해 전체 재스테이징(`build_structured_db.py stage`) +
  `build_acquisition.py` + `materialize_*.py` 전체 재실행
- dho_webapp.py — `get_nav_groups()`/`get_group_title()` 추가, `context_processor`로
  전체 페이지에 사이드바 내비게이션 데이터 주입, `item_detail()`에 `category` 변수 누락
  수정(사이드바 활성 카테고리 표시가 상세 페이지에서 동작 안 하던 버그)
- templates/base.html — 원본 사이트 레이아웃(좌측 대분류 사이드바 + 상단 헤더바 +
  브레드크럼 바)에 대응하는 셸 구조로 재작성, 색상은 기존 다크/라이트 팔레트 그대로 유지
- templates/item.html — 카드 섹션 + 2단 속성 그리드 + 라운드보더 표로 재작성
- templates/item.html, static/style.css — 사용자 요청으로 속성 영역을 2단 그리드에서
  단일 컬럼 리스트(라벨-값 한 줄씩)로 재변경. 속성/표를 `.row-list` 하나로 통합해서
  같은 라벨 폭(120px)으로 정렬되도록 함 (`.attr-grid`/`.attr-row`/`.table-block` 계열
  클래스 제거, `.row-list`/`.row`/`.row-label`/`.row-value`로 교체)
- templates/category.html — 카드 스타일 컨테이너로 재구성 (정렬/필터 없는 단순 목록 유지,
  원본처럼 카테고리별 통계 컬럼 표는 범위 밖으로 보류)
- templates/index.html — 대분류 그룹을 카드 스타일로 재구성
- build_structured_db.py — SCHEMA_VERSION 3. `raw_attrs`에 `images_json`/`position`,
  `raw_tables`에 `position` 컬럼 추가.
  1) `parse_cell()`이 `<figure><img>+<figcaption>`(퀘스트 "이미지" 행 등)을 텍스트로
     흡수해서 "이미지" 속성값에 캡션 글자("공략" 등)가 잘못 들어가던 버그 수정 — figure를
     먼저 뽑아서 `images` 리스트에 담고 트리에서 제거한 뒤 나머지 텍스트를 추출하도록 변경
  2) `extract_detail()`이 attrs/tables를 별도 리스트로 나누면서 원본 문서상의 상대 순서를
     잃던 문제 수정 — 순회 중 순번(`position`)을 매겨서 저장, 나중에 다시 합칠 때 원본과
     같은 순서로 복원 가능하게 함
- dho_webapp.py — `item_detail()`을 `attrs`/`tables` 두 리스트 대신 `position` 기준으로
  병합한 단일 `rows` 리스트를 넘기도록 재작성 (표가 항상 속성 뒤로 밀려나던 문제 해결)
- templates/item.html — `rows`를 순서대로 순회하며 attr/table 타입별로 분기 렌더링,
  attr에 이미지가 있으면 `<figure><img></figure>`로 표시하도록 추가
- static/style.css — `.row-images`/`.row-images img` 등 이미지 표시 스타일 추가
- dho_structured.sqlite3 — 위 스키마 변경 반영해 전체 재스테이징 +
  `build_acquisition.py` + `materialize_*.py` 전체 재실행
- 전체 33,496건 상세 페이지를 Flask test_client로 스모크 테스트(500 에러 0건 확인) +
  라벨 길이/표 헤더 개수/이미지 개수 등 극단값 데이터로 시각 검증하면서 아래 3개
  이슈 추가 발견 및 수정.
  1) `static/style.css` — `body`에 `word-break: keep-all` 추가. 좁은 라벨 컬럼(속성
     라벨 120px 등)에서 긴 한글 라벨이 "오른쪽" → "오"+"른쪽"처럼 음절 중간에서
     줄바꿈되던 문제 수정. `overflow-wrap: break-word`는 표 셀의 auto layout이 짧은
     내용("소비품" 등)까지 과도하게 좁혀서 줄바꿈시키는 부작용이 있어 같이 넣지 않음
  2) `build_structured_db.py` — 표 셀 안에 중첩 `<table>`이 들어있는 경우(discovery
     "논전 콤보"/"장식품"의 발견물 카드 목록, quest "필요"의 선행 스킬 목록 등, 총
     1,345건 영향) `table.find_all("tr")`/`tr.find_all("td")`가 재귀 탐색이라 중첩 표의
     행/셀까지 같이 주워서 헤더-셀 개수가 안 맞거나 중첩 표의 행이 바깥 표의 행인 것처럼
     잘못 섞여 들어가던 버그 수정. `tbody`의 직계 `tr`, `tr`의 직계 `td`만 골라서 중첩
     표는 건드리지 않도록 스코프 제한. `parse_cell()`에는 중첩 표를 ", "로 이어붙인
     인라인 텍스트로 펼치는 로직 추가(원본 소스가 셀 사이 공백 없이 붙어있어서 그냥
     get_text()하면 "카르타고 유적한니발대리석상..."처럼 이어져버림). 링크는 유지되어
     그대로 클릭 가능. 수정 후 헤더-셀 개수 불일치 2,721건 → 0건 확인
  3) `static/style.css`의 `.row-value`에 `white-space: pre-wrap` 추가 — 속성 값에
     원본이 의도한 개행이 있는 경우(예: "연결 지도/퀘스트"에 여러 퀘스트 후보가 나열될
     때) 지금까진 개행이 공백으로 뭉개져서 여러 항목이 구분 없이 붙어 보였음. 이 CSS를
     추가하니 예전에 `.links`에서 겪었던 것과 같은 계열의 문제가 재발 — Jinja 템플릿의
     `{% if %}`/`{% for %}` 블록 사이 들여쓰기 공백이 pre-wrap 때문에 그대로 렌더링되어
     속성값마다 빈 줄이 잔뜩 생김. 이번엔 CSS로 땜빵하는 대신 근본 원인을 고침 —
     `dho_webapp.py`에 `app.jinja_env.trim_blocks = True` / `lstrip_blocks = True` 설정
     추가해서 템플릿 블록 태그 주변 공백이 애초에 렌더링 결과에 안 남게 함
- 위 3개 수정 반영해 전체 재스테이징 + `build_acquisition.py` + `materialize_*.py`
  재실행, 전체 33,496건 재스모크테스트로 최종 확인(500 에러 0건)
- static/style.css — 사이드바/헤더바/브레드크럼/카드/속성그리드/표 스타일 전면 추가.
  `.links`가 `<td>`의 `white-space: pre-wrap`을 상속해 링크마다 줄바꿈되던 버그 발견해
  `white-space: normal` 추가로 수정
- docker-compose.yml — NAS 이전 대비: GPU 필요한 ollama 서비스 제거, openwebui가 외부
  AI API(OpenAI 호환 엔드포인트)를 쓰도록 OPENAI_API_BASE_URL/OPENAI_API_KEY 환경변수 추가
  (.env에서 로드), ollama named volume 제거
- docker-compose.yml — DEFAULT_MODELS 환경변수 추가, 기본 모델 gpt-5-mini로 지정
- .env.example — 신규: API 엔드포인트/키/기본 모델(gpt-5-mini) 값 채워 넣는 템플릿
- .gitignore — 신규: .env(API 키) 커밋 방지
- scraper.py — `get_max_page()`, `crawl_category_list()`에서 `category` 값을 정규식에 삽입할 때 `re.escape()` 적용 (regex injection 방지)
- NEXT_STEPS.md — 참고 ERD 없음을 반영, 원본 사이트 구조 기반 스키마 설계로 문구 수정
- NEXT_STEPS.md — 전체 크롤링 완료 상태 반영
- scraper.py — `fetch()`에서 응답 인코딩을 `utf-8`로 명시 (서버가 charset 미명시 → requests가
  ISO-8859-1로 오판하던 문제 수정)
- dho_cache.sqlite3 — `pages.html` 전체(34,198건) latin1→utf8 라운드트립으로 복구,
  `categories`/`items`를 복구된 캐시로부터 재파싱하여 갱신 (백업: dho_cache.sqlite3.bak_before_encoding_fix)
- plan.md, checklist.md, context-notes.md — 2단계(구조화 DB) 계획 문서 신규 작성
- build_structured_db.py — 신규: 원본 HTML → 범용 {title,description,attrs,tables} 추출 후
  dho_structured.sqlite3에 스테이징(items_core/raw_attrs/raw_tables) 적재, 전체 33,496건 처리
- build_acquisition.py — 신규: 카테고리 공유 "획득 방법/변성연금/종류-내용" 관계 테이블
  (item_detail_list, item_transmutation_*, item_acquisition_*) 생성 및 적재
- materialize_cannon.py — 신규: cannon 카테고리 전용 테이블 파일럿 구현 및 검증 (566건)
- build_acquisition.py — item_acquisition_directsale(판매기간/수량/가격) 매핑 추가
- materialize_recipe.py — 신규: recipe 전용 테이블 (recipe_product) 구현 및 검증 (3,045건)
- materialize_consumable.py — 신규: consumable 전용 테이블 구현 및 검증 (2,510건)
- materialize_tarotcard.py — 신규: tarotCard 전용 테이블 구현 및 검증 (22건)
- build_acquisition.py — COVERED_HEADER_SHAPES 상수 export (범용 스크립트가 재사용)
- materialize_generic.py — 신규: 나머지 66개 카테고리를 자동으로 전용 테이블화
  (한글 라벨을 컬럼명으로 사용, 숫자/링크 자동판별). 전체 70/70 카테고리 완료,
  ship/equipment/city 샘플 대조 검증 통과. dho_structured.sqlite3 총 211개 테이블
- docker-compose.yml — 신규: ollama+openwebui를 docker run 개별 관리에서 compose로 전환,
  dbsql 프로젝트 폴더를 openwebui 컨테이너에 읽기 전용(`/data/dbsql`)으로 마운트
  (2단계 Text-to-SQL Tool에서 dho_structured.sqlite3 접근용). 기존 named volume은
  external로 재사용해 모델/채팅 기록 유지
- openwebui_tool_dho_sql.py — 신규: OpenWebUI Tool. list_categories/find_tables/
  get_table_schema/run_sql 4개 함수로 211개 테이블을 단계적으로 탐색해 Text-to-SQL 수행.
  read-only 커넥션(mode=ro) + SELECT 전용 + 세미콜론 인젝션 차단으로 안전장치.
  실제 DB 대상 스모크 테스트 통과 (list_categories/find_tables/get_table_schema/run_sql
  정상 동작, DROP TABLE 및 `SELECT 1; DROP TABLE` 둘 다 차단 확인)
- ollama qwen2.5:7b 모델 신규 pull — 기존 exaone3.5:7.8b는 tools capability 없어서
  Tool 호출 불가 확인, qwen2.5:7b는 tools capability 확인됨 (12GB VRAM 여유롭게 수용)
- openwebui_tool_dho_sql.py — `search_items(keyword)` 함수 추가. 실사용 테스트("준사관으로
  전직하면 우대 스킬") 중 발견: "준사관" 같은 고유명사는 테이블 이름이 아니라 items_core의
  데이터 값(category=job)이라 find_tables로는 못 찾는 문제 확인, search_items로 items_core.
  name/title을 직접 검색하도록 보완. job 테이블 "우대 스킬" 컬럼까지 조회되는 것 검증 완료
- openwebui_tool_dho_sql.py — `get_item_detail(keyword)` 함수 추가. 실사용 테스트 중 발견:
  qwen2.5:7b가 search_items로 category=job/item_id=2492를 정확히 찾고도 다음 단계
  (get_table_schema→run_sql)로 못 이어가고 컬럼명("우대 스킬")을 또 다른 아이템 이름처럼
  재검색하다 실패 → 로컬 소형 모델은 여러 단계 도구 체이닝이 약함을 확인. 이름 검색+상세
  조회를 한 번에 처리하는 get_item_detail을 1순위 함수로 추가해 체이닝 의존성 제거,
  준사관/job 케이스로 단일 호출 검증 완료
- scrape_hidden_tabs.py — 신규: 실사용 질문("해양조합 등록증 해상 NPC 획득") 중 발견한
  스크래핑 누락 버그 수정. 사이트의 "획득 방법" 섹션이 탭 UI(퀘스트/아이템 사용/해상 NPC 등)로
  되어 있는데, 기존 scraper.py(순수 HTTP)는 클라이언트 사이드 탭 전환으로만 렌더링되는 표를
  캡처 못함 — 원본 HTML엔 탭 버튼 라벨만 있고 비활성 탭의 표 데이터는 아예 없음(라이브 사이트
  직접 재확인으로 캐시 문제 아님을 확인). 전수 스캔 결과 33,496건 중 3,365건(약 10%,
  consumable/equipment/tradeGoods/field/city/sea/cannon 등에 집중) 영향 확인.
  Playwright로 해당 항목만 탭을 실제로 클릭해서 새 표/속성을 raw_tables/raw_attrs에 추가
  삽입(기존 행 유지, hidden_tabs_progress 테이블로 재실행 시 이어서 진행 가능). 10건 테스트로
  해상 NPC 표(`해상 NPC/함대 수/해역` — build_acquisition.py에 이미 매핑 코드 있었음) 및
  cannon의 숨겨진 레시피 책 획득 경로까지 정상 추가되는 것 검증. 첫 실행이 특정 항목에서
  hang(CPU 사용량 0인 채 수 시간 정체)되어 프로세스 강제 종료 후 재시작 — 개별 항목 45초
  하드 데드라인, Playwright 기본 타임아웃 10초, 200건마다 page 재생성으로 보강. 전체
  3,365건 완주(오류 0건, 1,210건에서 신규 데이터 발견)
- build_acquisition.py, materialize_generic.py, materialize_consumable.py,
  materialize_cannon.py — scrape_hidden_tabs.py로 추가된 raw_tables 반영 위해 재실행.
  item_acquisition_marine_npc 4,352행, item_acquisition_marine_npc_sea 5,980행으로 갱신.
  해양조합 등록증(item_id=1898) 해상 NPC 78건 정상 반영 확인 — 최초 버그 리포트 케이스 해결
- openwebui_tool_dho_sql.py — `get_item_detail`에 `_acquisition_info()` 헬퍼 추가. gpt-5-mini로
  재테스트 중 발견: DB 수정은 끝났는데도 모델이 certificate 전용 테이블만 뒤지고
  item_acquisition_marine_npc_sea 같은 공유 관계 테이블은 못 찾아서 여전히 "없다"고 오답 —
  카테고리 전용 테이블과 공유 획득처 테이블(item_acquisition_*/item_transmutation_*)이
  분리돼 있어서 모델이 멀티테이블 조인을 스스로 알아내야 하는 구조적 문제였음. get_item_detail
  결과에 "획득_방법" 필드로 관련 공유 테이블을 category+item_id 기준 자동 조인해서 통째로
  반환하도록 변경, 모델이 추가 쿼리 없이 한 번에 볼 수 있게 함. 해양조합 등록증 케이스로
  검증(marine_npc 77건 NPC명/함대수 포함, marine_npc_sea 78건, from_item 7건까지 한 번에 반환)
- dho_webapp.py, templates/, static/style.css — 신규: 원본 사이트와 동일한 정보 구조(카테고리
  목록 → 항목 목록 → 상세: 속성+표)를 보여주는 Flask 조회 전용 웹앱. items_core/raw_attrs/
  raw_tables가 원본 페이지를 1:1로 옮겨온 스테이징 데이터라(scrape_hidden_tabs.py 보강분
  포함) 이 세 테이블만으로 렌더링 — 디자인은 원본 CSS를 따라하지 않고 간결하게 새로 작성.
  같은 label의 표가 여러 개면("획득 방법" 등) 첫 헤더로 구분되는 이름을 자동으로 붙임(예:
  "획득 방법 — 해상 NPC"). 로컬 실행(:5050)으로 certificate/1898 상세 페이지 렌더링,
  marineNpc/sea 카테고리로의 상호 링크 이동, 존재하지 않는 카테고리 404 처리까지 검증 완료
- build_category_localization.py — 신규: 웹앱에서 카테고리가 영문 slug("cannon")로만 보이고
  원본 사이트의 6개 대분류(모험/아이템/선박/인물 · 스킬/NPC/세계) 그룹핑도 없다는 피드백으로
  발견. DB 자체엔 대분류 정보가 없어서, 원본 사이트가 배포하는 정적 JS 번들
  (`/assets/categories-*.js`)에 카테고리 한글명(`bt`)과 대분류 매핑(`xt`)이 그대로 하드코딩돼
  있는 것을 확인하고 그 값을 그대로 옮겨옴. 원본 데이터를 건드리지 않는 별도 로컬라이제이션
  테이블 `category_localization`(slug, label_ko, group_title_ko, group_flag, group_order,
  order_in_group)으로 신규 생성 — dho_structured.sqlite3의 실제 category 70개와 전수 대조해서
  누락/불일치 0건 확인. dho_webapp.py가 이 테이블을 조인해서 홈 화면 대분류 그룹핑 + 카테고리/
  브레드크럼 한글 표시에 반영하도록 수정, cannon(대포)/certificate(추천장) 페이지로 검증 완료
