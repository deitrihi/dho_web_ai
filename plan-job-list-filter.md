# 직업 목록 필터

## 목표
직업 목록(`/job`)을 선박 목록(`/ship`)처럼 바꾼다.

1. 맨 위 필터 표: 계열 체크박스, 필요 레벨 모험·교역·전투·합계 n ~ N, 우대 스킬 체크박스, 직업 이름.
2. 목록 열: 계열, 모험·교역·전투·합계 Lv(나눠서 정렬), 우대 스킬. 전직 비용·추천장은 뺀다.
3. 목록 표에 선박 목록처럼 열 구분선과 고정 헤더.

## 방법
- 새 모듈 `job_list_filter.py`: 요청 인자 → 필터 값, 필터 값 → SQL 조건·주소 인자. DB 없이 단위 테스트(`test_job_list_filter.py`).
- `refined_category_list`가 job일 때 조건을 붙이고 건수를 다시 센다. 열 조정은 REFINED_LIST_HIDE/SHOW/SPLIT.
- `templates/category.html`: 선박 필터와 같은 표 모양의 직업 필터, 목록 표는 `ship-list-table` + `table-bordered`.
- `Dockerfile` COPY에 새 모듈 추가.
