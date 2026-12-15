# 캐릭터별 완료 체크

## 목표
로그인 사용자가 항목 상세 화면에서 "어느 캐릭터가 이걸 완료했는지"를 체크하고 본다.

## 대상
퀘스트, 침몰선, 보물지도, 레거시, 레거시 테마, 메모리얼 앨범, 발견물 — 상세 화면 타이틀 옆 버튼 줄에 "완료" 버튼.

## 화면
- "완료" 버튼(완료한 캐릭터 수 / 전체 캐릭터 수) → 레이어 팝업(Bootstrap 모달)
- 팝업: 로그인 사용자의 캐릭터 목록(설정 > 계정 관리의 game_characters), 캐릭터마다 체크박스
- 체크하면 바로 저장. 연결로 완료된 캐릭터는 그 출처를 적어 보여준다("퀘스트 'X' 완료로").
- 캐릭터가 없으면 계정 관리로 가는 링크.
- 공개 화면(/public)과 비로그인에는 버튼이 없다.

## 연결 규칙(사용자 확인)
- 퀘스트·보물지도·침몰선·레거시 완료 → 그 '발견물' 완료
- 레거시 테마 완료 → 그 테마의 레거시 전부(와 그 발견물) 완료
- 레거시를 전부 완료하면 테마도 완료로 표시
- 메모리얼 앨범 완료 → '항목'에 든 보물지도(와 그 발견물) 완료
- 발견물만 체크해도 출처(퀘스트 등)는 완료로 보지 않는다(출처가 여럿일 수 있음)
- 해제하면 연결 완료도 같이 풀린다(직접 체크한 것만 저장하고, 연결 완료는 볼 때 계산)

## 데이터
- `character_completions(character_id → game_characters ON DELETE CASCADE, category, item_id, created_at, PK(character_id, category, item_id))`
- 연결 계산은 정제 데이터(refined.quest/treasureMap/shipwreck/legacy "발견물", legacy "테마", memorialAlbum "항목")
- 규칙(거슬러 찾기·상태 계산)은 `completion.py`(DB 없이 테스트)

## 라우트
- POST `/completions` JSON `{character_id, category, item_id, done}` — 본인 캐릭터만(아니면 404), 비로그인 401

## 범위 밖
- 목록 화면 필터(완료/미완료), 목표 공략(dho-goal-done)과의 연동
