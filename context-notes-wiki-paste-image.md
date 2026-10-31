# Context Notes — Wiki.js 편집기 클립보드 이미지 붙여넣기

## 2026-10-31 | 방식 결정

- Wiki.js 2.5.314 `editor-markdown.vue`의 `onCmPaste`가 주석 처리 → 기본 미지원.
- 관리자 코드 주입은 편집기 페이지에 안 나옴(로컬 HTML 비교로 확인) → 선택지는 NAS nginx 주입(A) /
  브라우저 확장(B). 사용자가 A(모든 편집자 적용) + 문서별 폴더 저장 선택.
- NAS nginx는 `nginx-proxy`(nginx:alpine) 컨테이너, 설정은 호스트 `/volume1/docker/nginx/conf.d/nas.conf`
  마운트. `sub_filter` 모듈 포함 확인. wiki 서버 블록은 `/e/` 등을 정규식 location 하나로 프록시 중이라
  `/e/`만 따로 떼서 `sub_filter`를 건다. 업스트림이 gzip이면 `sub_filter`가 안 먹으므로
  `Accept-Encoding ""`로 비압축 응답을 받는다.
- 실사이트 이미지 `/img1.png`는 nginx가 `/ko/img1.png`로 301 → Wiki.js가 에셋으로 200 응답 —
  문서별 폴더 이미지(`/guides/.../x.png`)도 같은 경로로 서빙될 것(검증 필요).
- 업로드는 FilePond가 보내는 형식 그대로 `POST /u` multipart(`mediaUpload` 필드에 메타 JSON + 파일),
  인증은 `Authorization: Bearer <jwt 쿠키>`(편집기 미디어 창과 동일).

## 2026-10-31 | NAS 적용

- webapp 배포 후 NAS `/volume1/docker/nginx/conf.d/nas.conf`의 wiki 서버 블록 `location = /` 아래에
  `location ~ ^/e/ { ... sub_filter ... }` 13줄 추가. 백업 `nas.conf.bak-20261031`(conf.d는 `*.conf`만
  읽으므로 백업 파일은 무시됨). `nginx -t` 통과 후 `nginx -s reload`(무중단).
- NAS의 `nas.conf`는 **CRLF** 줄 끝이라, 내려받아 텍스트로 고치면 LF로 바뀌어 버림(2266 → 2206바이트로
  발견) — 바이트 단위로 앵커를 찾아 CRLF 블록을 끼워 넣어 원래 형식을 유지.
- location 안에 `proxy_set_header`를 쓰면 서버 레벨 `proxy_set_header`가 상속되지 않으므로 Host 등 4줄을
  다시 적음. `Accept-Encoding ""`로 Wiki.js 응답을 비압축으로 받아야 `sub_filter`가 동작.
- 실사이트 확인: `/e/ko/guides/quest-recommend/roofquest` HTML에 스크립트 있음, 보기 페이지엔 없음,
  `/img1.png`·`/` 리다이렉트·GraphQL·dho 사이트 정상. 실위키에서 실제 붙여넣기 시험(테스트 문서 생성)은
  권한 확인에서 거부 → 사용자 확인 필요.
- 되돌리기: `cp nas.conf.bak-20261031 nas.conf && docker exec nginx-proxy nginx -s reload`.
