# Context Notes — Wiki.js 문서 AI 다듬기

## 2026-10-31 | 방식 결정

사용자 확정: 보기 페이지 버튼 / 문서 전체 다듬기 + 위키 항목 링크 / DeepSeek.

- Wiki.js 2.5.314 소스(`gh api repos/requarks/wiki/contents/...?ref=v2.5.314`, 태그는
  `v` 접두어 필요)를 읽어서 확인한 것.
  - `server/views/page.pug`: `injectCode.body`가 `#root` 뒤에 그대로 출력됨 → 사이트 전체
    스크립트 주입 가능(`theming.setConfig(injectBody)`, `manage:theme` 권한).
  - `client/client-app.js`: `window.WIKI = new Vue(...)`, JWT는 `js-cookie`의 `jwt`
    쿠키(HttpOnly 아님) → 주입 스크립트가 사용자 권한으로 GraphQL 호출 가능.
  - `page.vue`: 수정 버튼은 `editShortcuts` 설정(상단 바/FAB)에 따라 위치가 달라짐 →
    DOM에 끼워 넣지 않고 독립된 고정 버튼으로 띄움. 권한은
    `page/effectivePermissions@pages.write` 스토어 값으로 판단.
  - `pages.update`는 `id` 외 인자가 전부 선택 → `content`만 보내면 됨.
- 저장을 webapp(관리자 계정)이 아니라 **브라우저에서 사용자 JWT로** 하는 이유: 권한
  검사를 Wiki.js에 맡기고, 페이지 이력에도 실제 사용자 이름이 남음.
- webapp 엔드포인트는 Wiki.js와 origin이 달라(3001 vs 5050, NAS에서도 `WIKIJS_PUBLIC_URL`이
  별도) CORS가 필요. flask-cors 의존성 없이 직접 헤더 처리.
- 링크 후보는 LLM에게 경로를 추측시키지 않고 서버가 DB 이름 매칭으로 뽑아서 준다.
  `items_core` 33,496건 중 1글자 이름 59건은 오탐이 심해서 제외, 2글자(977건, 인명 다수)는
  포함하되 실제로 그 항목을 가리키는지는 LLM이 문맥으로 판단. 같은 이름이 여러
  카테고리에 있으면 후보를 모두 주고 LLM이 고름.
- 자동 생성 페이지(`dho/...`)는 `<!-- dho:user-content -->` 아래만 다듬음 — 위쪽은
  `build_wikijs_pages.py`가 다시 생성하는 영역이라 다듬어도 의미가 없고 데이터와 어긋남.

## 2026-10-31 | 구현 중 발견

- **`pages.update`는 안 보낸 값을 초기화한다** (`server/models/pages.js` updatePage 확인):
  `isPublished: opts.isPublished === true` → 안 보내면 비공개로 바뀜, `publish*Date`는 빈 값,
  `write:styles/scripts` 권한이 있으면(관리자) `scriptCss/scriptJs`도 빈 값, `tags`가 없으면
  `associateTags`에서 오류. 그래서 브라우저가 저장할 때 `pages.single`로 읽은 기존 값을 전부
  그대로 다시 보낸다. 로컬에서 저장 후 제목/설명/공개/CSS/태그 유지 확인.
  (참고: `build_wikijs_pages.py`의 UPDATE_PAGE도 publishDate/scriptCss/Js를 안 보내고 있음 —
  자동 생성 페이지엔 해당 값이 없어서 지금까진 문제없었음. 이번 범위 밖이라 그대로 둠.)
- gunicorn 기본 `--timeout 30`이면 DeepSeek 응답(로컬 짧은 문서도 수십 초) 중 워커가 죽을 수
  있어 200초로 늘림. NAS nginx의 `proxy_read_timeout`(기본 60초)도 긴 문서에선 걸릴 수 있음 —
  배포 시 확인 필요.
- `.env`는 BOM이 있어서 bash `source`가 안 됨 — 로컬 실행은 파이썬 래퍼로 env를 읽어서 돌림.
- 로컬 검증용 페이지 `test/ai-refine`은 확인 후 삭제. 로컬 Wiki.js의 injectBody에는 설치된
  상태(`http://localhost:5050/static/wiki_refine.js`)로 둠.

## 2026-10-31 | NAS 배포와 실사이트에서 발견한 것

- `deploy.sh`는 rsync 제외 목록에 `.env`가 없어서 로컬 `.env`가 그대로 NAS로 복사된다(양쪽 크기·mtime 동일
  확인). 그래서 `.env`는 로컬에서 고치고 배포한다. 기존 `.env`엔 `WIKIJS_PUBLIC_URL`이 없어서 `/link/`
  리다이렉트가 기본값 localhost로 가고 있었음 — 이번에 추가하면서 같이 해결(`/link/후추` → 실위키 302 확인).
- `install_wiki_refine.py`는 NAS에 들어가지 않고 로컬 PC에서 `WIKIJS_URL=https://wiki.deitrihi.dev`로
  실행(관리자 계정이 같은 `.env`라 동일).
- 실사이트 `guides` 문서에서 버그 발견: 본문 설명에 표식 문자열이 들어 있어서 자유 문서인데 표식 뒤만
  다듬었음 → 자유 문서는 표식을 무시하도록 수정·재배포.
- **기존 버그(미수정)**: `build_wikijs_pages.py`의 `GUIDES_STUB_CONTENT` 자체에 표식 문자열이 들어 있어서,
  `upsert_page`가 실행될 때마다 그 뒤 문장을 "사용자 작성 내용"으로 보존하며 하나씩 더 붙임 → 실사이트
  `guides` 문서에 같은 문장이 수십 번 반복됨. 이번 범위 밖이라 사용자에게 보고만 함.

## 2026-10-31 | 다듬기 품질 개선 + 타임아웃 대응

- 사용자 피드백: `guides/quest-recommend/roofquest`(절차형)를 다듬어도 띄어쓰기·어미만 바뀌어 차이를 못 느낌.
  "절차를 잘 따라가고 유의점을 놓치지 않는 구조"를 원함. 모든 문서가 절차형은 아니므로 절차형만 그 틀,
  나머지는 다른 가이드. 문체는 "~한다"체.
- 지시문을 섹션별 유형 판단(A 절차형 / B 정보 정리형 / C 설명·팁형) + 유형별 구조로 재작성, 절차형 예시 1개 포함.
  1차 결과에서 "퀘스트 2개 받기"가 4번 반복됨 — 예시 자체가 개요와 체크리스트에 조건을 겹쳐 써서 따라 한 것 →
  예시 수정 + "같은 내용 반복 금지/시작 조건은 시작 전 확인에만" 규칙 추가. "카이로 맞은편"이 장소와 할 일로
  쪼개지던 것도 "원문 위치 표현 그대로" 규칙으로 해결. 일반 단어 "해적"이 문장(crest) 항목에 링크되던 것은
  "분류가 문맥과 안 맞으면 링크 금지" 규칙으로 해결. 체크리스트를 한 줄에 하나씩 나누는 건 실행마다 들쭉날쭉함(모델 편차).
- 지시문이 길어지며 DeepSeek 응답이 최대 69초(로컬 측정)까지 늘어남. 실서비스는 Cloudflare(응답 시작 100초 제한,
  무료 플랜 변경 불가) → NAS nginx-proxy(`nas.conf`에 `proxy_read_timeout` 없음 = 60초) 경유라 끊길 수 있음.
  nginx만 늘려도 Cloudflare 100초는 못 넘기므로, `/wiki/refine`을 스트리밍으로 바꿔 즉시 첫 바이트를 보내고
  10초마다 공백을 보냄(`X-Accel-Buffering: no`). 실사이트에서 헤더 1.4초, 공백 10초 간격 도착, 57초 완료 확인.
  작업 큐+폴링 방식은 gunicorn 워커 2개라 메모리 공유가 안 돼서 DB 테이블이 필요해 더 복잡함 — 스트리밍이 더 단순.

## 2026-11-08 | 지시문 다듬기 (중복 문장, B·C 예시)

- 링크 규칙 첫 문장이 한 줄에 두 번 붙어 있었음 → 하나 제거.
- 예시가 절차형(A)에만 있었음 → 정보 정리형(표)·설명·팁형 예시를 하나씩 추가. A 때 예시를 고치자 효과가
  컸던 경험 때문. 실제 호출 1회로 B(표 위 기준 한 줄, 결론 안내 상자)·C(요점 목록 상자, 주의 상자, 하위 제목) 확인.
- temperature를 낮추는 것도 검토했지만 적용 안 함: `deepseek-v4-flash` 호출이 기본으로 thinking 모드
  (응답에 `reasoning_content`, `reasoning_tokens` 확인)이고, DeepSeek 문서상 thinking 모드에서는 temperature가
  무시됨. thinking을 끄고 temperature를 쓰는 건 품질 저하 우려가 있어 평가 기준(회귀 측정) 마련 후 비교할 일.
