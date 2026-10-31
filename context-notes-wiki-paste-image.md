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
