# 퀘스트 공략 동선 — 장소를 정제 데이터로 판별

## 무엇을
퀘스트 공략 동선(`refined.quest_route`)의 장소를 크롤링 원본 링크(`raw_attrs.links_json`)가 아닌 정제 장소 테이블
(`refined.city / field / sea / dungeon / privateFarm`)의 이름으로 정한다. 이름 비교는 공백을 무시한다.

## 왜
- 정제 데이터를 계속 고칠 예정이라 공략 동선도 정제 데이터만 기준으로 만들어져야 한다.
- 원본 공략에 링크가 없는 장소(예: 퀘스트 17497의 '마르세이유')는 글을 고쳐도 장소 미상이 된다.
- 공략 표기와 정제 이름의 공백 차이('마르세이유 교회(서쪽)' ↔ '마르세이유 교회 (서쪽)')로 놓치지 않게 한다.

## 어떻게
- `quest_route.py`: `parse_route(text, places, request)` — `places`는 공백 뺀 이름 → 장소 참조. 두 곳 이상 같은 이름은 판별하지 않는다.
  `place_index(db)`로 정제 장소 테이블에서 만든다.
- 쉼표 앞 글자 → 이름 사전에서 찾기. 쉼표가 없거나 못 찾으면 본문 앞부분에 가장 길게 맞는 장소 이름.
- 의뢰 장소도 정제 `refined.quest."의뢰 장소"`(도시)를 쓴다.
- 호출처: 정제 적재 `build_refined_adventure.write_quest_routes`, 웹앱 `refresh_quest_route`.
- 전체 퀘스트 동선을 바꾸기 전/후로 비교해 판별이 나빠진 곳이 없는지 확인한다.
