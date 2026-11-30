# 플랜 — 외부 공개 페이지(/public) 새로 만들기

## 왜
첫 시도(plan-public-gate.md, 같은 화면을 게이트로 막기)는 되돌렸다. 외부 사용자에게는 따로 정리된 공개 페이지를 주고, 기존 webapp 전체는 허용 계정 전용으로 바꾼다.

## 결정 (사용자 확인, 2026-11-10)
1. webapp 안 `/public` 경로에 만든다. 계산 코드는 기존 뷰를 그대로 쓴다.
2. `/public` 밖의 기존 webapp은 허용 계정(`ALLOWED_EMAILS`, deitrihi@gmail.com 포함) 전용이다.
3. 공개 페이지 안 다른 항목(선박·재료·도시 등) 이름은 링크 없는 글자로 보인다. 레시피만 공개 레시피 상세로 연결한다.
4. 공개 페이지에서도 Google 로그인과 저장 목록을 쓴다.
5. 레시피는 목록·상세·생산 계획까지 공개한다.

## 무엇을
- Blueprint `public`(`/public`)에 기존 뷰 함수를 다시 등록한다.
  - `/public/` 공개 홈(비교·생산·레시피 안내), `/public/compare`, `/public/compare/search`, `/public/produce`,
    `/public/recipe`, `/public/recipe/<id>`, `/public/recipe/<id>/produce`, `/public/saved…`, `/public/me/state/<key>`.
- 공개 화면에서는 `url_for`가 같은 기능의 `/public` 주소를 만든다(`DhoFlask.url_for`). 템플릿·뷰의 링크를 하나하나 바꾸지 않아도 공개 화면 안에서 이동이 유지된다.
- 항목 링크는 `item_link()` 한 곳에서 만든다. 공개 화면에서 레시피가 아닌 항목은 글자만 보인다.
- `base.html`은 공개 화면이면 공개용 상단 메뉴(비교·생산·레시피·저장 목록·로그인)를 쓰고 사이드바를 뺀다. 허용 계정에게는 "전체 기능" 링크를 보인다.
- 공개 레시피 상세에서는 편집·댓글을 숨긴다.
- 저장 목록 종류(kind)는 `public.` 접두어를 떼고 같은 종류로 다룬다.
- 게이트(`before_request`): `/public`, 정적 파일, 로그인·로그아웃, `/auth/check`(chat), `/wiki/refine`(자체 인증), `/link/<이름>`(위키 링크) 외에는 허용 계정이나 ADMIN_TOKEN만. 막히면 GET은 `/public`으로 보내고, 그 외는 403.

## 범위 밖
- 공개 전용 디자인 개편, 계정 관리 화면

## 성공 기준
1. 비로그인·비허용 계정은 `/public` 화면을 모두 쓰고, 그 밖의 경로는 `/public`으로 가거나 403을 받는다.
2. 공개 화면 안 링크는 `/public` 안에 머문다(레시피 외 항목은 링크 없음).
3. 허용 계정은 기존 webapp을 전과 똑같이 쓴다. sync의 ADMIN_TOKEN 호출은 통과한다.
4. 기존 테스트와 새 테스트가 통과한다.
