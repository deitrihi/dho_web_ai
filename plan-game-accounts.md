# 게임 계정 관리 (설정 > 계정 관리)

## 목표
로그인 사용자가 자기 대항해시대 온라인 게임 계정과 캐릭터를 `/settings/account`에서 관리한다.

## 구조
- 계정 → 서버 → 캐릭터
- **계정**: 계정명, 이메일 주소 (로그인 사용자 1명이 여러 개를 가짐)
- **캐릭터**: 서버(헬레네 / 폴라리스 / 에이레네), 캐릭터명, 국가
- 국가는 DB 국가 카테고리(`items_core` category='nation', 11개)에서 고름

## 기능
- 계정 추가 / 수정 / 삭제 (계정을 삭제하면 그 계정의 캐릭터도 같이 지움)
- 계정 안에서 캐릭터 추가 / 수정 / 삭제 (수정할 때 서버도 바꿀 수 있음)
- 조회: 한 페이지에서 탭으로 전환
  - **계정별**: 계정 → 서버 → 캐릭터
  - **서버별**: 서버 → 캐릭터 (소속 계정 표시)

## 데이터
- `game_accounts(id, user_id → users, name, email, created_at)`
- `game_characters(id, account_id → game_accounts ON DELETE CASCADE, server, name, nation, created_at)`
- webapp 기동 시 `CREATE TABLE IF NOT EXISTS`로 만든다 (기존 앱 전용 테이블과 같은 방식)

## 라우트
- GET `/settings/account?view=account|server`
- POST `/settings/account/accounts` (추가), `/settings/account/accounts/<id>/edit`, `/settings/account/accounts/<id>/delete`
- POST `/settings/account/characters` (추가), `/settings/account/characters/<id>/edit`, `/settings/account/characters/<id>/delete`
- 모든 POST는 로그인 필수, 본인 소유가 아니면 404

## 범위 밖
- 캐릭터명 중복 검사, 게임 서버와의 연동
