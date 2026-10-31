# Plan — Wiki.js 문서 AI 다듬기

## 배경

Wiki.js에 Markdown으로 글을 쓰고 나면 문장/구성을 AI가 다듬어 주고, 글 안에서 언급한
DHO 항목(위키에 문서가 있는 항목)에 링크를 걸어 주는 기능이 필요하다. Wiki.js 2.x에는
플러그인/웹훅이 없으므로 Wiki.js 바깥(webapp + 사이트 전체 코드 주입)에서 붙인다.

## 요구사항 (사용자 확정)

1. 문서 **보기 페이지**에 "수정"처럼 별도 버튼("AI 다듬기")을 둔다.
2. 문서 **전체**를 다듬고, 위키에 있는 항목은 링크를 건다.
3. LLM은 **DeepSeek**(`DEEPSEEK_*` env, 챗봇과 같은 값)를 쓴다.

## 흐름

1. Wiki.js 관리자 설정의 Body HTML 주입(`theming.setConfig(injectBody)`)에
   `<script src="<webapp>/static/wiki_refine.js">` 한 줄을 넣는다(설치 스크립트가 표식
   블록만 교체해서 기존 주입 코드는 보존).
2. 보기 페이지에서 `wiki_refine.js`가 Vue 마운트를 기다린 뒤, 쓰기 권한
   (`page/effectivePermissions@pages.write`)이 있을 때만 화면 우하단 수정 FAB 위에
   "AI 다듬기" 버튼을 띄운다.
3. 버튼 클릭 → 사용자 JWT(쿠키 `jwt`)로 같은 origin의 Wiki.js GraphQL에서 현재 문서
   원문(`pages.single`)을 읽는다.
4. 원문을 webapp `POST /wiki/refine`으로 보낸다(Authorization: Bearer <JWT>).
   - webapp은 그 JWT로 Wiki.js에 `users.profile`을 조회해서 로그인 사용자인지 확인
     (익명 호출로 API 비용이 나가는 것 방지).
   - 본문에서 `items_core` 이름(2글자 이상)이 등장하는 항목을 후보로 뽑아
     `[이름](/dho/<category>/<item_id>)` 경로와 함께 프롬프트에 넣는다.
   - DeepSeek이 다듬은 Markdown을 반환. 후보 목록에 없는 `/dho/...` 링크는 링크를 벗겨
     텍스트만 남긴다(잘못된 경로 방지).
5. 브라우저가 원문/결과를 나란히 보여 주는 모달을 띄우고, 사용자가 결과를 고칠 수 있다.
   "적용"을 누르면 사용자 JWT로 `pages.update(id, content)` → 새로고침.
   (권한은 Wiki.js가 직접 검사, 페이지 이력에 사용자 이름으로 남음)

## 자동 생성 페이지(`dho/...`) 처리

`build_wikijs_pages.py`가 만드는 페이지는 `<!-- dho:user-content -->` 아래만 보존되고 위쪽은
데이터 변경 시 다시 생성된다. 그래서 표식이 있는 문서는 **표식 아래 사용자 작성 부분만**
다듬고 위쪽은 그대로 둔다. 표식 아래가 비어 있으면 "다듬을 사용자 작성 내용이 없음" 안내.

## 범위 밖

- 저장 시 자동 다듬기(웹훅 없음 — 폴링이 필요하고 작성자 몰래 덮어쓰게 됨)
- 편집기 화면 안의 버튼, 선택 영역만 다듬기
- diff 하이라이트(원문/결과 나란히 보기로 충분)

## 변경 파일

- `dho_webapp.py` — `/wiki/refine` 엔드포인트(+CORS), 링크 후보 추출, DeepSeek 호출
- `static/wiki_refine.js` — 보기 페이지 버튼/모달/저장
- `install_wiki_refine.py` — Wiki.js `injectBody`에 스크립트 태그 설치(멱등)
- `docker-compose.yml` — webapp에 `DEEPSEEK_*` 전달
- `.env.example` — `WEBAPP_PUBLIC_URL` 추가
- `test_wiki_refine.py` — 링크 후보/링크 검증 순수 함수 테스트
