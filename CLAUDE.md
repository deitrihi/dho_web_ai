# CLAUDE.md

대항해시대 온라인 DB 아카이브 — 웹사이트(Flask), AI 챗봇(Next.js, `chat/`), 위키(Wiki.js).
구성과 데이터 파이프라인은 `README.md`, 남은 일은 `NEXT_STEPS.md`를 먼저 본다.

**이 저장소는 public이다.** 비밀값, 서버 주소, 계정, 이메일을 코드, 문서, 로그, 커밋 메시지에 적지 않는다.

## 작업 방식

- 사용자와는 한국어로 대화한다. 한국어 문장은 콜론이 아니라 마침표로 끝낸다.
- 해석이 여럿이거나 불분명하면 추측하지 말고 먼저 묻는다. 더 단순한 방법이 있으면 말한다.
- 요청을 해결하는 최소한의 코드만 쓴다. 요청하지 않은 기능, 추상화, 설정을 넣지 않는다.
- 요청과 관련된 줄만 고친다. 주변 코드를 다듬지 않고 기존 스타일을 따른다. 관련 없는 문제는 고치지 말고 알린다.
- 오류는 메시지와 로그를 끝까지 읽고 원인을 확인한 뒤 고친다.
- 새 소스 파일 첫 줄에는 역할을 설명하는 한 줄 한국어 주석을 단다(설정 파일 제외).

## 기록

- 간단하지 않은 작업은 시작 전에 루트에 `plan-<주제>.md`, `checklist-<주제>.md`, `context-notes-<주제>.md`를 만든다. 같은 주제의 파일이 있으면 이어서 쓴다.
- 파일을 바꾸면 `CHANGELOG.md` 맨 위 `## [미커밋]`에 `- <대상> — <한 줄 요약>`을 적는다. 커밋한 뒤 헤더를 `## YYYY-MM-DD | <해시 7자>`로 바꿔 따로 커밋한다.
- 작업 단위가 끝날 때마다 `claude_logs/<주제>.md`에 요청, 행동, 결정과 이유, 미해결을 덧붙인다.

## Git

- main에서 직접 작업하지 않는다. main이면 `YYYY-MM-DD` 브랜치를 만들고, 이미 다른 브랜치면 그대로 쓴다.
- 한 문장으로 설명되는 변경 하나가 끝날 때마다 커밋한다.
- main 병합은 사용자가 요청할 때만 한다. 기록은 병합 전에 커밋해서, 병합 뒤 작업 브랜치에 남는 커밋이 없게 한다.

## 테스트

코드를 고쳤으면 완료라고 말하기 전에 실행하고 결과를 알린다.

DB 없이 되는 테스트(claude.ai 등):

```bash
pip install -r requirements.txt
python -m unittest test_battle_reports test_compare test_completion test_exp_calc test_exp_table test_field_map test_goal_guide test_linked_amounts test_produce_cargo test_quest_chain \
  test_list_filter test_plan_done test_refined_edit test_ship_enh_cost test_ship_enh_recommend test_ship_exclusive_cost test_ship_exclusive_skill test_ship_list_filter test_ship_material_order test_ship_sail test_ssjoy_html test_structured_parse test_wiki_comments test_wiki_refine
```

- `test_exp_calc`, `test_plan_done`, `test_ship_enh_cost`, `test_ship_enh_recommend`, `test_ship_exclusive_skill`, `test_ship_sail`은 node로 `static/`의 JS를 부른다. node가 없으면 건너뛴다.

- 나머지 `test_*.py`는 `dho_webapp`을 import하므로 PostgreSQL과 데이터가 필요하다. DB가 없으면 실패하지 않고 **멈춘 채 기다리므로** 실행하지 않는다.
- DB가 있으면 `DATABASE_URL`만 넣고 `python -m unittest`로 전체를 돌린다. `.env`를 통째로 넣으면 테스트용 값이 덮여 실패한다.
- 클라우드(claude.ai)에서는 `bash dev/setup_cloud.sh`로 가상 데이터 DB, 웹앱, 챗봇 환경을 한 번에 갖춘다. 끝나면 실행 명령을 알려 준다. 가상 데이터는 선박 위주라 도시, 퀘스트 등이 필요한 테스트는 실패한다(`context-notes-cloud-dev.md`). 필요한 항목은 `dev/fake_data.py`에 더한다.
- 챗봇은 `chat/`에서 `npm ci` 후 `npm run lint`, `npm run build`.
- DB가 없어 확인하지 못한 테스트나 화면은 무엇을 못 했는지 분명히 알린다.

## 데이터 원칙

- 크롤링 원본(`items_core`, `raw_*`)과 정제 데이터(`refined` 스키마)를 나눈다. 정제 작업에서 원본은 고치지 않는다.
- 웹사이트에 보이는 데이터의 기준은 정제 데이터다. 새 기능도 `raw_attrs`가 아니라 정제 데이터로 만든다.
- 웹에서 고친 값은 `refined.overrides`에 있고 다시 적재해도 우선한다.
- 상세 화면은 원본 사이트의 배치와 표 모양을 유지하고 값만 정제 데이터로 바꾼다.
- 정제 규칙을 바꾸면 그 값을 쓰는 정렬, 계산, 역방향 목록을 모두 찾아 단위 테스트를 둔다. 운영 DB에는 다른 환경에 없는 항목이 있다.

## 배포

- main 병합 후 GitHub Actions의 **NAS 배포**를 수동 실행한다(`webapp`, `chat` 중 선택). 사용자가 요청할 때만 실행한다.
- Actions 배포는 `.env`를 보내지 않는다. 환경변수가 추가되거나 바뀌면 `.env.example`을 고치고, 집 PC에서 `./deploy.sh`로 배포해야 한다고 사용자에게 알린다.
- `Dockerfile`은 파이썬 파일을 하나씩 COPY한다. 웹사이트가 쓰는 새 모듈을 만들면 `Dockerfile`에도 추가한다.
- 정제 규칙 변경은 배포만으로 반영되지 않는다. 배포 후 운영 컨테이너에서 `build_refined_all.py`를 실행해야 한다고 알린다.
- 운영 컨테이너에서 `dho_webapp`을 import하지 않는다. import 때 도는 ALTER가 잠금을 기다리며 사이트를 멈출 수 있다.
