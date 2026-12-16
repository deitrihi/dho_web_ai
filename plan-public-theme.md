# 공개 페이지 밤바다 테마 계획

## 목표
외부 공개 페이지(/public)가 딱딱해 보인다. 게임 사이트답게 가벼운 느낌으로 바꾼다.
시안 A·B·C 중 사용자가 C(밤바다)를 골랐다.

## 방법
- `static/public_theme.css` 새 파일. 모든 규칙을 `body.public-theme` 아래에 둬서 전체 기능 사이트는 그대로 둔다.
- `templates/base.html`: 공개 화면일 때만 `html data-bs-theme="dark"`, `body.public-theme`, Black Han Sans 글꼴과 테마 CSS를 붙인다. 공개 상단 로고 앞에 작은 배 아이콘.
- `templates/public_index.html`: 바다 그림 배너(직접 그린 SVG)와 기능 카드 7개(아이콘·색 구분). 링크와 문구는 그대로.
- Bootstrap 다크 모드 변수 위에 남색 바탕·하늘색 강조·산호색 주 버튼. Spacelab 버튼·상단 막대 그라데이션은 공개 화면에서 끈다.
- 실제 공개 화면(비교·생산·퀘스트·목표 공략·한눈에 보기·레시피·생산·해역조사·선박 빌드)을 그려 보고 어긋나는 색을 고친다.
