# 결정 기록 — 댓글 클립보드 이미지 붙여넣기

## 2026-11-08
- webapp은 다른 서브도메인이라 사용자의 위키 `jwt` 쿠키를 못 읽는다 → webapp 쪽은 서버가 댓글봇으로 업로드한다. 위키 쪽은 기존 편집기 기능처럼 사용자 본인 JWT로 올린다.
- Wiki.js 업로드(`/u`)는 `write:assets`, `assets.folders`는 `read:assets`, `assets.createFolder`는 `write:assets` 필요. 업로드 상한 `uploads.maxFileSize` 5,242,880(기본값).
- 위키 보기 페이지 댓글 입력칸: `textarea#discussion-new`(Vuetify v-textarea, `.comments-main` 안) — Playwright로 로컬 확인.
- 보기 페이지엔 injectBody가 출력되고(`wiki_refine.js`가 이미 이 경로), 편집기(`/e/`)엔 nginx `sub_filter`로 `wiki_paste_image.js`가 들어간다. 같은 파일을 보기 페이지 injectBody에도 넣으면 각 페이지에 한 번씩만 로드된다.
- 봇에 `write:assets`를 주면 webapp 로그인 사용자 누구나 위키 저장소에 이미지를 올릴 수 있게 된다 — 형식(png/jpeg/gif/webp)과 크기(5MB)로 제한. SVG는 스크립트를 담을 수 있어 제외.
- 사이드 이슈: `deploy.sh`가 로컬 `.env`를 NAS로 덮어쓴다는 기존 기록을 놓쳐서, 직전 작업에서 NAS `.env`에만 넣은 봇 비밀번호가 로컬 값으로 바뀜(봇 생성은 배포 후라 동작에 문제 없음). NAS에 만든 `.env.bak_before_comment_bot` 삭제.
- 로컬 검증(Playwright, 실제 로컬 Wiki.js): webapp 입력칸 붙여넣기 → 업로드 → 댓글 작성 → webapp에 이미지 로드(naturalWidth 40). 위키 `#discussion-new` 붙여넣기 → Vue 모델(`lazyValue`, 부모 `newcomment`) 반영 → 위키 "댓글 달기"로 게시 성공 → 위키·webapp 양쪽 이미지 로드. 테스트 댓글 2·이미지 4개 삭제(빈 폴더 `dho/ship/14167`은 남김).
- 로컬 5050 포트는 사용자가 띄운 webapp(PID 27232, 세션 전부터 실행)이 쓰고 있어서 검증 서버는 5051로 띄움. 위키 injectBody의 로컬 주소는 5050 그대로(같은 저장소 static을 디스크에서 서빙하므로 수정본이 나감).
