# bootswatch-spacelab-테마-적용

## 2026-11-11 | Bootswatch Spacelab 테마 적용

### 요청
- webapp 프론트 스택 확인 후 Bootstrap 테마(Spacelab) 적용

### 행동
- `templates/base.html` CSS 링크를 `bootswatch@5.3.3/dist/spacelab/bootstrap.min.css`로 교체 (JS 번들은 기본 bootstrap 유지)

### 결정
- 빌드 단계가 없는 구조라 Sass 빌드 대신 Bootswatch CDN 교체 방식 선택
- 기존 OS 연동 라이트/다크 자동 전환(data-bs-theme)은 유지

### 미해결
- 다크 모드에서 Spacelab 색감 확인 필요 (Spacelab은 라이트 테마)

## 2026-11-11 | 라이트 테마 고정

### 요청
- Spacelab이 다크 모드에서 색감이 사라지므로 라이트로 고정

### 행동
- `templates/base.html` 의 prefers-color-scheme 감지 스크립트 제거, `<html data-bs-theme="light">` 고정

### 결정
- 다른 JS/템플릿에 테마 의존 코드가 없어 스크립트를 통째로 제거

### 미해결
- 없음

## 2026-11-11 | webapp 배포

### 요청
- Spacelab 테마 + 라이트 고정 배포

### 행동
- `./deploy.sh webapp` 실행 → NAS에서 이미지 빌드, dho-webapp 컨테이너 재생성·기동
- 컨테이너 내부 base.html에 spacelab/light 반영 확인, gunicorn 정상 기동 확인

### 미해결
- 브라우저 실화면 확인은 사용자 몫
