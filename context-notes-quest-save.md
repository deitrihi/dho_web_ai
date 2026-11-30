# 컨텍스트 노트 — 퀘스트 통합 공략 저장·공유

## 2026-11-18 시작
- 저장·공유는 base.html의 snapshot 표시와 `inject_save_bar`(SAVE_KINDS)로 화면마다 붙는 구조라 종류 등록만으로 대부분 된다.
- share_view.js가 입력을 끈 뒤 quest_report.js(defer)가 sync()로 보고 도시 버튼을 다시 켜는 문제 → 공유 스냅샷 안이면 quest_report.js가 아무것도 안 한다.
- 저장 화면 스냅샷에서 quest_cart.js가 items를 담기 목록에 저장해 버리는 문제 → compare.js·produce_cart.js와 같은 closest 검사.

## 2026-11-18 구현
- 공유는 기존처럼 공개 경로로 바꿔 다시 그린다 — `/quest/route?…&return=1` 공유 → `/public/quest/route`, 보고 옵션 유지.
- 저장 화면 스냅샷의 보고 옵션 폼은 saved_view.js가 원래 페이지(+saved=<id>)로 보내서, 옵션을 바꾸면 그 항목에 새 버전으로 저장할 수 있다.
- test_public을 따로 돌리면 test_gate_exemptions가 실패하는데, 실제 `.env`의 ADMIN_TOKEN을 넣고 돌려서다(변경 전에도 같음). 전체 discover는 196개 통과.
- 브라우저 화면 확인은 못 함.
