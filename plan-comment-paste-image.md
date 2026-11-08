# 계획 — 댓글 입력칸 클립보드 이미지 붙여넣기 (webapp + 위키)

## 목표
Ctrl+V로 클립보드 이미지를 붙여넣으면 위키 에셋에 업로드하고 댓글 본문에 이미지 Markdown을 넣는다.
1. webapp 항목 페이지 댓글 입력칸
2. Wiki.js 문서 보기 페이지의 댓글 입력칸(`textarea#discussion-new`, 수정 입력칸 포함 `.comments-main` 안 textarea)

## 결정 (사용자 확인, 2026-11-08)
- 범위: webapp 댓글 + 위키 댓글 둘 다.

## 공통 규칙
- 저장 폴더: 기존 편집기 붙여넣기(`plan-wiki-paste-image.md`)와 같은 문서별 폴더(`dho/ship/14167/`), 같은 폴더 이름 규칙.
- 파일명: `paste-YYYYMMDD-HHMMSS-mmm.<ext>`
- 이미지 주소는 **절대 주소**(`<위키 공개 주소>/dho/ship/14167/paste-….png`) — 위키 댓글이 webapp에도 표시되므로 상대 주소면 webapp에서 깨진다.

## 구조
- webapp: 브라우저 → `POST /<category>/<id>/comments/image`(로그인 사용자) → 서버가 댓글봇 계정으로 폴더 생성·`/u` 업로드 → `{markdown}` 반환. png/jpeg/gif/webp만, 5MB 이하(Wiki.js 기본 상한). SVG 제외(스크립트 위험).
  - `wiki_comments.py`: 폴더 이름 변환, 폴더 보장, 업로드
  - `static/comment_paste_image.js`(신규): textarea paste 처리
  - `setup_wiki_comment_bot.py`: 봇 권한에 `read:assets`, `write:assets` 추가 → 로컬·NAS 재실행
- 위키: `static/wiki_paste_image.js`를 보기 페이지 댓글 입력칸에도 동작하게 확장(사용자 본인 JWT 사용, 기존과 같음). 보기 페이지엔 nginx 주입이 없으므로 `install_wiki_refine.py`의 injectBody 블록에 스크립트 태그를 추가 → 로컬·NAS 재실행.
  - Vue `v-model` 텍스트영역이라 값 변경 후 `input` 이벤트를 보내야 반영된다.
  - 에셋 쓰기 권한(`write:assets`)이 없는 위키 사용자는 업로드 실패 안내.
- webapp 댓글 카드 CSS: 이미지 `max-width: 100%`.

## 범위 밖
- 드래그 앤 드롭, 이미지 압축, 쓰지 않은 이미지 정리
