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
