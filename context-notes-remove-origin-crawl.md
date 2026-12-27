# 결정 기록 — 원본 사이트 크롤링 기능 제거

- `build_structured_db.py`는 남긴다. 접속 없이 받아 둔 HTML만 읽고, `fix_ship_skill_headers.py`와 테스트가 쓴다. 원본을 다시 받을 수 없어 캐시를 해석하는 코드의 가치가 더 커졌다.
- `/admin/known-items`, `/admin/run-full-pipeline`은 동기화만 불렀으므로 지운다.
- compose에서 sync를 빼도 이미 떠 있는 `dho-sync` 컨테이너는 멈추지 않는다. Actions 배포는 고른 서비스만 올리므로 NAS에서 `docker rm -f dho-sync`를 한 번 실행해야 한다. 상태 파일 볼륨(`sync_data`)도 남지만 해는 없다.
- `--remove-orphans`를 배포에 넣지 않았다. compose에 없는 다른 컨테이너까지 지울 수 있다.
- NAS의 `.env`에 남은 `SYNC_*` 값은 아무도 읽지 않으므로 그대로 둬도 된다.
