# 플랜 — 외부 개발자용 JSON API

## 목표
- 웹앱의 항목 정보와 계산 결과(비교·생산·퀘스트 동선)를 JSON API로 제공한다(사용자 요청 2026-11-18).
- 외부 개발자에게 API 키를 발급·폐기할 수 있게 한다.
- 엔드포인트·파라미터·예시를 정리한 문서 페이지(`/api/docs`)를 둔다.

## 결정 (사용자 답변)
- 인증: 사용자별 API 키 발급(`Authorization: Bearer <키>`). ADMIN_TOKEN 공유가 아니라 키 테이블로 발급·폐기.
- 데이터: 정제 데이터 우선, 없으면 원본(웹앱 화면과 같은 기준).
- 범위: 조회(카테고리·목록·상세·검색) + 계산(비교·생산·퀘스트 동선) + 문서 페이지. 저장 목록(/saved)은 제외.

## 방법
- `dho_webapp.py`에 Blueprint `api`(`/api/v1`)를 추가한다. 같은 파일의 계산 함수를 그대로 써야 해서 별도 모듈로 빼지 않는다(순환 import 방지).
- 비교·생산·퀘스트 라우트의 계산 부분을 `*_data()` 함수로 분리해서 HTML 라우트와 API 라우트가 같이 쓴다. 입력은 웹앱과 같은 쿼리 파라미터.
- 응답은 템플릿 전용 값(색상·그룹 제목 등)을 빼고 필요한 키만 골라 JSON으로 직렬화한다(set → 정렬 목록, Markup → 문자열, datetime → ISO).
- API 키: `api_keys` 테이블(이름, sha256 해시, 앞 글자, 발급자, 발급·마지막 사용·폐기 시각). 원문 키는 발급 직후 한 번만 보여준다.
- 키 관리 화면: 설정 > 사이트 관리 > API 키(허용 계정 전용, 기존 게이트 그대로).
- API 라우트는 사이트 게이트(gate_full_site)에서 빼고 Blueprint 안에서 키를 확인한다. 실패 시 리다이렉트 대신 401 JSON.
- 생산 API는 출발/도착 도시를 쿼리로만 받고 사용자 설정·쿠키에 저장하지 않는다.

## 엔드포인트
- `GET /api/v1/categories`
- `GET /api/v1/categories/<category>/items?q=&page=&per_page=`
- `GET /api/v1/items/<category>/<id>`
- `GET /api/v1/search?q=`
- `GET /api/v1/compare?items=ship:1,ship:2&materials=`
- `GET /api/v1/recipes/<id>/produce?count=&start=&end=&...`
- `GET /api/v1/produce?items=1,2&count_1=&...`
- `GET /api/v1/quests/<id>/route`
- `GET /api/v1/quests/route?items=&return=&report=`
- `GET /api/docs` (인증 없음)

## 범위 밖 (후속 후보)
- 요청 횟수 제한(rate limit), 브라우저 직접 호출용 CORS, 저장 목록 API, 쓰기 API.
