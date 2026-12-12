# 선박 빌드 저장·수정·공개

## 목표
- `/ship-build`에 들어가면 빌드 목록(페이징)이 먼저 보이고, 상·하단 "새 빌드" 버튼으로 지금의 빌드 화면을 연다.
- 빌드 화면 하단에 이름 입력, "공개하기" 체크박스, 저장 버튼.
- 본인 빌드는 열어서 수정·저장·삭제, 남의 공개 빌드는 읽기 전용 + "복사"(내 빌드로 복사 후 수정).
- 공개 빌드는 공개 사이트(`/public/ship-build`)에서 비로그인 방문자도 본다.

## 화면·주소 (전체 사이트와 /public에 같은 뷰를 등록, PUBLIC_MIRRORED)
- `GET /ship-build?tab=mine|public&page=N` — 목록. 탭: 내 빌드 / 공개 빌드, 20개씩. 비로그인은 공개 빌드 탭만(내 빌드 탭은 로그인 안내).
- `GET /ship-build/new` — 새 빌드(지금의 빌드 화면). 비로그인은 화면은 쓰되 저장 자리에 로그인 링크.
- `GET /ship-build/<id>` — 빌드 열기. 본인 또는 공개 빌드만(그 밖은 404).
- `POST /ship-build/save` — JSON {id?, name, is_public, data}. id 없으면 새로, 있으면 본인 것만 덮어씀.
- `POST /ship-build/<id>/copy` — 보이는 빌드를 내 빌드로 복사(비공개, 이름 "… (복사)") → 복사본 화면.
- `POST /ship-build/<id>/delete` — 본인 빌드 삭제 → 목록.

## 저장
- `ship_builds` 테이블(앱 전용, 기동 때 CREATE TABLE IF NOT EXISTS): id, user_id(users CASCADE), name, ship_id, data JSONB, is_public, created_at, updated_at.
- data = 화면 입력 상태 {rank, load, cabin, gun, grade_form, grade_level, bonuses[3], enh[[돛, 포문, 일반1, 일반2], …]}. 계산 결과는 저장하지 않고 열 때 다시 계산한다(정제 데이터가 바뀌면 새 값으로).
