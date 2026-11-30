# 플랜 — 선박 스킬 표 머리글 밀림 바로잡기

## 왜
선박 상세(예: /ship/4086537)의 "선박 스킬" 표 머리글이 한 칸씩 밀려 있다(사용자 제보, 2026-11-10). 원본 사이트(dho-archive) HTML 자체가 밀린 머리글을 내보내고, 파서가 그대로 저장했다. 선박 732척 전부 해당.

| 원본 머리글 | 실제 |
|---|---|
| 돛 | 스킬 |
| 포문 | 돛 |
| 선박 재료 1 | 포문 |
| 선박 재료 2 | 선박 재료 1 |
| c5 | 선박 재료 2 |

## 무엇을
- `build_structured_db.fix_shifted_headers` — 밀린 형태(돛으로 시작, c5로 끝남)일 때만 바로잡는다. `extract_detail`에서 적용해 앞으로 동기화(`/import`)되는 선박도 올바르게 저장된다.
- `fix_ship_skill_headers.py` — 이미 저장된 raw_tables 행을 고치는 일회성 스크립트(기본은 건수만 보고, `--apply`로 실행, 여러 번 돌려도 안전).
- 고친 뒤 파생 데이터 재생성: `materialize_generic.py`(챗봇이 쓰는 `ship__선박 스킬` 열 이름), `build_wikijs_pages.py --categories ship`, `build_wiki_chunks.py`, `build_embeddings.py`.
- 화면 쪽 코드 변경은 없다(머리글을 그대로 그림).

## 운영 적용 순서
1. webapp 배포(새 파서·스크립트 포함)
2. NAS `docker compose exec webapp python fix_ship_skill_headers.py` → 건수 확인 → `--apply`
3. 같은 컨테이너에서 파생 데이터 재생성 4단계

## 성공 기준
- 선박 상세의 선박 스킬 표가 스킬·돛·포문·선박 재료 1·2로 보인다.
- `ship__선박 스킬` 열이 `스킬_text`, `돛_text`…로 바뀐다. 선박 위키 문서도 같은 머리글.
