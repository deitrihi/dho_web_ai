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
- [x] 전체 백필 재개 (백그라운드, 주기적 모니터링 중)
- [ ] 백필 완료 확인 (성공/오류 최종 집계)
- [ ] NAS에서 `build_embeddings.py`/`build_wikijs_pages.py --all`/`build_wiki_chunks.py`
      한 번씩 수동 실행 (light_pipeline로 건너뛴 단계 전체 반영)
- [ ] CHANGELOG.md `[미커밋]`에 변경 항목 추가
- [ ] 세션 로그 (`claude_logs/`, Obsidian) 최종 기록
