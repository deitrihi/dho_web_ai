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

## 2026-11-11 | Spacelab 느낌 살리기 (버튼·네비바)

### 요청
- 테마가 데모와 다르게 보임 → 전체 버튼까지 데모처럼 변경

### 원인
- 테마는 적용돼 있었음. 앱이 흰 네비바(`bg-body`) + outline 버튼 위주라 Spacelab 특징(그라데이션 네비바·꽉 찬 버튼)이 안 드러났음

### 행동
- 네비바 `bg-primary` + `data-bs-theme="dark"`, 네비바 안 버튼은 `btn-secondary`
- 템플릿/JS의 `btn-outline-{primary,secondary,danger,success}` → `btn-*` 일괄 변경
- 비교·생산 담기 토글은 안 담김=회색 / 담김=파랑으로 상태 구분 유지
- 검색 결과 필터(`btn-check`) 라벨은 켜짐/꺼짐 구분 위해 outline 유지

### 미해결
- 로컬 DB가 없어 실화면 확인 못함, 배포 후 확인 필요

## 2026-11-11 | 버튼·네비바 변경 배포

### 행동
- `./deploy.sh webapp` → dho-webapp 재기동, 컨테이너 내 base.html·compare.js 반영 확인

### 미해결
- 브라우저 실화면 확인은 사용자 몫

## 2026-11-11 | Noto Sans KR 폰트 적용

### 요청
- 한글 폰트를 Noto Sans KR로 통일

### 행동
- `templates/base.html` 에 Google Fonts Noto Sans KR(400·500·700) 링크 추가
- `static/style.css` 에서 `:root`의 `--bs-font-sans-serif`/`--bs-body-font-family` 를 Noto Sans KR 우선으로 덮어씀

### 결정
- Noto Sans KR을 맨 앞에 둬서 영문·숫자도 같은 폰트로 (Open Sans와 섞이지 않게)
- 500 굵기 포함: Bootstrap 제목(h1~h6) 기본 굵기가 500

### 미해결
- 배포 전

## 2026-11-11 | Noto Sans KR 배포

### 행동
- `./deploy.sh webapp` → dho-webapp 재기동, /public/ HTML과 /static/style.css 에 Noto Sans KR 반영 확인

### 미해결
- 브라우저 실화면 확인은 사용자 몫
