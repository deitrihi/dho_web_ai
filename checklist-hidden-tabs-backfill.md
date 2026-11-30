# Checklist — 숨은 탭 데이터 백필

- [x] `/import`에 `overwrite` 옵션 추가 (기본 off, 기존 항목 재등록 허용)
- [x] `backfill_hidden_tabs.py` 작성 (scan/run, 진행 상황 sqlite 기록, 재실행 이어가기)
- [x] 로컬에서 5건 테스트 → NAS 배포 → 소규모(5건) 실전 테스트 성공
- [x] 전체 실행 시작 (배경 프로세스)
- [x] **사고 대응**: 커넥션 고갈로 사이트 500 에러 확인 → 프로세스 중단 → NAS 재시작으로
      정상화
- [x] `run_pipeline_async()` 큐 기반으로 재작성 (커넥션 산발적으로 안 열림)
- [x] `/import`에 `light_pipeline` 옵션 추가 (배치 중 느린 단계 스킵)
- [x] `backfill_hidden_tabs.py`가 `light_pipeline=1`로 POST하도록 수정
- [x] Windows 콘솔 인코딩 문제 수정 (`sys.stdout.reconfigure`)
- [x] 로컬 20건 동시 요청 부하 테스트로 수정 검증 (커넥션 안정)
- [x] NAS 재배포 + 소규모(10건, 이전 오류 재시도 포함) 재검증
- [x] 전체 백필 완료 — 3,235건 전부 성공, 오류 0건 (누적 3,365건 = 전체 대상 100%)
- [x] NAS에서 `build_embeddings.py` 실행 — 증분 21건만 재임베딩(정상: search_text가
      raw_tables를 안 포함해서 표만 추가된 항목은 대부분 대상 아님)
- [x] NAS에서 `build_wikijs_pages.py --all` 실행 — 갱신 3,280건, 변경없음 30,227건,
      실패 0건
- [x] **추가 발견**: `build_wiki_chunks.py`가 `wikidb.pages.hash`로 변경 감지하는데,
      API(GraphQL)로 갱신된 페이지는 이 hash가 안 바뀌는 것으로 확인됨(2026-08-14 이후
      편집된 모든 위키 문서가 챗봇 시맨틱 검색에서 옛날 내용으로 잡히고 있었을 가능성) —
      오늘 새로 생긴 버그 아님, 기존 파이프라인 문제. 사용자 확인 후 `wiki_chunk_sync_state`
      비우고 전체(33,586건) 강제 재동기화 진행 중
- [x] `build_wiki_chunks.py` Windows 콘솔 인코딩 크래시 수정(`sys.stdout.reconfigure`)
- [x] `build_wiki_chunks.py` 전체 재동기화 완료 확인 — 33,586 페이지 전부 처리,
      청크 133,605건 생성, 실패 없음(약 3시간 소요). `cannon/8781`로 재검증 — 새 탭
      섹션("획득 방법 (생산)", "획득 방법 (해상 NPC)")이 청크에 정상 반영됨 확인
- [x] CHANGELOG.md `[미커밋]`에 변경 항목 추가
- [x] 세션 로그 (`claude_logs/`, Obsidian) 최종 기록
