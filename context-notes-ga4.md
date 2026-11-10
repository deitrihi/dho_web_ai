# 컨텍스트 노트 — GA4

## 2026-11-10
- webapp 컨테이너는 `env_file: .env`로 `.env`를 통째로 읽고, deploy.sh가 로컬 `.env`를 NAS로 동기화한다. 그래서 `GA_MEASUREMENT_ID`는 로컬 `.env`에만 넣으면 된다(NAS `.env` 직접 수정 금지).
- 측정 ID는 페이지 소스에 노출되는 공개 값이라 비밀이 아니다.
- 저장·공유 스냅샷은 `{% block content %}`만 떠서 저장하므로 `<head>`의 gtag 코드는 스냅샷에 들어가지 않는다. 공유 페이지(`/public/s/...`)는 공개 화면이라 자체 `<head>`에 gtag가 붙는다.
- 앱에 CSP 헤더가 없어 googletagmanager 스크립트가 막히지 않는다. nginx·Cloudflare 쪽에 CSP를 넣게 되면 `www.googletagmanager.com`, `*.google-analytics.com`을 허용해야 한다.
- 허용 계정이 공개 페이지를 보는 기록도 수집된다. 걸러야 하면 GA4 내부 트래픽 필터를 쓰거나 허용 계정일 때 코드를 빼면 된다.
