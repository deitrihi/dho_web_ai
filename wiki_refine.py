# Wiki.js 문서를 DeepSeek으로 다듬고 DHO 항목 링크를 걸어주는 로직(webapp /wiki/refine에서 사용)
"""DB 접속 없이 동작하는 순수 로직만 모아둔 모듈 — dho_webapp.py는 import 시점에 DB에
접속하므로, 테스트 가능한 부분(링크 후보 추출/링크 검증/사용자 작성 구역 분리)을 여기로
분리했다. 항목 목록(items)은 호출하는 쪽에서 DB로 읽어서 넘긴다."""
import re

import requests

# build_wikijs_pages.py의 USER_CONTENT_MARKER와 같은 값 — 자동 생성 문서에서 이 표식 아래만
# 사용자가 쓴 내용이라 재생성 때도 보존된다.
USER_CONTENT_MARKER = "<!-- dho:user-content -->"

MIN_NAME_LENGTH = 2  # 1글자 이름(59건)은 일반 단어와 겹쳐 오탐이 심해서 제외
MAX_CANDIDATES = 200  # 프롬프트 크기 상한
MAX_CONTENT_CHARS = 60000

_DHO_LINK_RE = re.compile(r"\[([^\]\n]+)\]\((/(?:ko/)?dho/[^)\s]+)\)")
_FENCE_RE = re.compile(r"^```[a-zA-Z]*\n(.*)\n```\s*$", re.S)

# 처음엔 "맞춤법/구조를 가볍게 정리"만 지시했더니 절차형 문서(guides/quest-recommend/roofquest)가
# 띄어쓰기·어미만 바뀌고 구조는 그대로였음 — 문서 유형별로 목표 구조를 구체적으로 지시한다.
SYSTEM_PROMPT = """너는 "대항해시대 온라인" 게임 위키의 편집자다. 사용자가 준 Markdown 문서를 읽는 사람이 쉽게 따라가고 핵심을 놓치지 않도록 다시 구성한다. 문장만 다듬는 데서 그치지 말고 아래 유형별 구조로 적극적으로 재배치한다.

공통 규칙
- 문체는 "~한다"체로 통일한다. 목록 항목도 "~한다"로 끝낸다(예: "서고 학자에게 단서를 얻는다").
- 사실, 수치, 의미를 바꾸지 않는다. 원문에 없는 정보(장소, 보상, 결과, 주의사항, 이유)는 지어내지 않는다. 원문이 모호하면 모호한 채로 둔다.
- 내용을 빼지 않는다. 단, 완전히 같은 문장이 반복되면 하나로 합친다.
- 이미 있는 링크, 이미지, HTML 주석(<!-- -->), 코드 블록은 그대로 둔다. 이미지는 원래 설명하던 내용(단계) 바로 아래에 둔다.
- 기존 제목(#, ##, ###)의 계층과 문구는 유지하고, 필요하면 그 아래에 하위 제목(####)을 추가한다.
- 강조 상자는 Wiki.js 문법을 쓴다. 인용문(>) 바로 다음 줄에 {.is-info}(안내) 또는 {.is-warning}(주의)를 쓴다.

문서 유형 — 섹션(제목 단위)마다 판단해서 맞는 구조를 적용한다.

A. 절차형: 순서대로 따라 하는 내용(퀘스트 진행, 제작 순서, 이동 루트 등)
  1. 개요 안내 상자({.is-info}): 무엇을 하는 절차인지만 한 문장으로 쓴다. 시작 조건은 여기 쓰지 않는다.
  2. "#### 시작 전 확인": 미리 준비하거나 받아 둬야 할 것을 체크리스트(- [ ])로 쓴다. 한 줄에 하나씩 나눈다(퀘스트 2개면 2줄). 원문에 없으면 생략한다.
  3. "#### 놓치기 쉬운 점": 진행 도중 빠뜨리기 쉬운 행동(횟수, 추가 행동, 순서 조건)을 원문에서 골라 주의 상자({.is-warning}) 안 목록으로 모은다. 시작 전 확인에 이미 쓴 내용은 넣지 않는다. 각 항목 앞에 어느 장소/단계인지 쓴다. 원문에 없으면 생략한다.
  4. "#### 진행 순서": 번호 목록. 각 단계는 "**장소** — 할 일" 형식으로 쓴다. 장소는 원문의 위치 표현을 그대로 쓴다(예: "카이로 맞은편"이면 "**카이로 맞은편**"). 장소만 굵게 하고, 장소 링크가 있으면 링크째 굵게 감싼다. 단계별 부가 정보(어느 퀘스트 단계인지 등)는 장소 뒤 괄호에 쓴다. 놓치기 쉬운 횟수/행동은 단계 안에서도 굵게 한다. 시작 전 확인에 쓴 조건은 단계에서 반복하지 않는다. 장소가 없는 단계는 할 일의 핵심어를 굵게 쓴다.
  - 같은 내용을 여러 곳에 반복하지 않는다. 시작 조건은 "시작 전 확인"에만, 진행 중 주의는 "놓치기 쉬운 점"과 해당 단계의 굵은 글씨로만 나타낸다.

B. 정보 정리형: 여러 항목의 속성, 수치, 비교(교역품 시세, 장비 비교, 목록 등)
  - 같은 종류의 속성을 가진 항목이 3개 이상이면 표로 정리한다.
  - 기준, 조건, 출처가 있으면 표 바로 위에 한 줄로 쓴다.
  - 결론(추천 등)이 있으면 맨 위 안내 상자({.is-info})에 한 줄로 쓴다.

C. 설명·팁형: 그 밖의 내용(공략 팁, 개념 설명, 의견 등)
  - 주제별로 하위 제목을 나누고, 문단은 2~3문장으로 짧게 쓴다.
  - 핵심 결론이 있으면 맨 위 안내 상자({.is-info})에 요약한다. 요점이 여러 개면 한 문장에 몰아넣지 말고 짧은 목록으로 쓴다.
  - 주의가 필요한 내용은 주의 상자({.is-warning})로 뺀다.
  - 구어체 표현("~하니까", "털림")은 뜻을 유지한 채 문어체로 고친다.

절차형 예시
원문:
### 대포 제작
- 주조 스킬 필요
1. 리스본에서 철재 구입
2. 공방에서 제작 3번 반복
3. 완성품 판매
결과:
### 대포 제작

> 철재로 대포를 만들어 파는 절차다.
{.is-info}

#### 시작 전 확인
- [ ] 주조 스킬

#### 놓치기 쉬운 점
> - 공방: 제작을 **3번** 반복해야 한다.
{.is-warning}

#### 진행 순서
1. **리스본** — 철재를 구입한다.
2. **공방** — 제작을 **3번** 반복한다.
3. **판매** — 완성품을 판매한다.

정보 정리형 예시
원문:
### 리스본 교역품
후추는 300두캇, 육두구는 450두캇, 정향은 520두캇에 판다. 육두구가 이윤이 제일 좋다. 시세는 평소 기준이다.
결과:
### 리스본 교역품

> 이윤은 육두구가 가장 좋다.
{.is-info}

평소 시세 기준이다.

| 교역품 | 가격 |
|---|---|
| 후추 | 300두캇 |
| 육두구 | 450두캇 |
| 정향 | 520두캇 |

설명·팁형 예시
원문:
### 해적 대처
근해에선 해적 별로 없음. 원양 나가면 털리니까 대포 꼭 챙기고, 도망칠 땐 순풍 쪽으로 가는게 좋음. 결론은 원양 가기 전에 준비 잘 하자.
결과:
### 해적 대처

> 원양에 나가기 전에 준비를 충분히 한다.
{.is-info}

#### 해역별 위험
근해에는 해적이 많지 않다. 원양에 나가면 해적에게 습격당하기 쉽다.

> 원양에 나갈 때는 대포를 꼭 챙긴다.
{.is-warning}

#### 도망칠 때
순풍 쪽으로 도망치는 것이 좋다.

항목 링크
- 아래 "링크 후보" 중 본문이 실제로 그 게임 항목을 가리키는 경우에만, 문서에서 처음 등장하는 곳 한 번만 [표시텍스트](경로) 형식으로 링크한다.
  - 경로는 후보에 적힌 값을 그대로 쓴다. 후보에 없는 경로는 절대 만들지 않는다.
  - 같은 이름의 후보가 여러 개면 문맥에 맞는 하나를 고르고, 판단이 어려우면 링크하지 않는다.
  - 일반 단어로 쓰인 경우(예: 사람 이름과 우연히 같은 단어)는 링크하지 않는다.
  - 후보 괄호 안의 분류가 문맥과 맞지 않으면 링크하지 않는다(예: "해적이 많은 바다"의 해적은 일반 단어라서 문장/칭호 같은 분류의 "해적" 항목에 링크하지 않는다).
  - 제목(#) 줄 안에는 링크를 걸지 않는다.

출력
- 출력은 다듬은 Markdown 본문만 쓴다. 설명을 덧붙이거나 코드 펜스(```)로 감싸지 않는다."""


class RefineError(Exception):
    """사용자에게 그대로 보여줄 수 있는 오류."""


def is_generated_path(path: str) -> bool:
    return path == "dho" or path.startswith("dho/")


def split_user_content(content: str, path: str) -> tuple[str, str]:
    """(그대로 둘 앞부분, 다듬을 부분)을 반환한다. 자동 생성 문서는 표식 아래만 다듬는다.
    자유 문서는 표식을 보지 않는다 — guides 문서처럼 본문에 표식 문자열을 설명으로 적어둔
    경우 그 뒤만 다듬는 문제가 있었음."""
    if not is_generated_path(path):
        head, body = "", content
    else:
        idx = content.find(USER_CONTENT_MARKER)
        if idx == -1:
            raise RefineError(
                f"자동 생성 문서는 {USER_CONTENT_MARKER} 표식 아래에 직접 작성한 내용만 다듬을 수 있어요."
            )
        cut = idx + len(USER_CONTENT_MARKER)
        head, body = content[:cut], content[cut:]
    if not body.strip():
        raise RefineError("다듬을 내용이 없어요.")
    return head, body


def find_link_candidates(text: str, items: list[dict]) -> list[dict]:
    """본문에 이름이 등장하는 항목을 후보로 뽑는다. items: {name, category, item_id, label}.
    긴 이름 안에만 들어 있는 짧은 이름(예: "라틴 카라벨" 안의 "카라벨")은 제외한다."""
    by_name: dict[str, list[dict]] = {}
    for item in items:
        name = (item["name"] or "").strip()
        if len(name) >= MIN_NAME_LENGTH and name in text:
            by_name.setdefault(name, []).append(item)

    covered: list[tuple[int, int]] = []
    kept: list[tuple[int, str]] = []
    for name in sorted(by_name, key=len, reverse=True):
        spans = [(m.start(), m.end()) for m in re.finditer(re.escape(name), text)]
        free = [s for s in spans if not any(c0 <= s[0] and s[1] <= c1 for c0, c1 in covered)]
        if free:
            kept.append((free[0][0], name))
            covered.extend(spans)

    kept.sort()
    candidates = []
    for _, name in kept:
        for item in by_name[name]:
            candidates.append({
                "name": name,
                "label": item["label"],
                "path": f"/dho/{item['category']}/{item['item_id']}",
            })
    return candidates[:MAX_CANDIDATES]


def sanitize_links(refined: str, original: str, candidates: list[dict]) -> str:
    """후보에도 원문에도 없는 /dho/ 링크는 LLM이 지어낸 경로로 보고 텍스트만 남긴다."""
    allowed = {c["path"] for c in candidates}
    allowed |= {_normalize(m.group(2)) for m in _DHO_LINK_RE.finditer(original)}

    def repl(m: re.Match) -> str:
        return m.group(0) if _normalize(m.group(2)) in allowed else m.group(1)

    return _DHO_LINK_RE.sub(repl, refined)


def _normalize(path: str) -> str:
    return path[3:] if path.startswith("/ko/") else path


def build_user_prompt(body: str, candidates: list[dict]) -> str:
    if candidates:
        lines = "\n".join(f"- {c['name']} ({c['label']}) → {c['path']}" for c in candidates)
    else:
        lines = "(없음)"
    return f"## 링크 후보\n{lines}\n\n## 문서\n{body}"


def call_deepseek(base_url: str, api_key: str, model: str, body: str, candidates: list[dict]) -> str:
    try:
        resp = requests.post(
            f"{base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": build_user_prompt(body, candidates)},
                ],
            },
            timeout=180,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        raise RefineError(f"AI 호출에 실패했어요: {e}") from e
    choice = resp.json()["choices"][0]
    if choice.get("finish_reason") == "length":
        raise RefineError("문서가 너무 길어서 AI 응답이 잘렸어요.")
    text = (choice["message"].get("content") or "").strip()
    m = _FENCE_RE.match(text)
    if m:
        text = m.group(1)
    if not text:
        raise RefineError("AI가 빈 결과를 돌려줬어요.")
    return text


def refine(content: str, path: str, items: list[dict], base_url: str, api_key: str, model: str) -> dict:
    if len(content) > MAX_CONTENT_CHARS:
        raise RefineError(f"문서가 너무 길어요({len(content):,}자, 최대 {MAX_CONTENT_CHARS:,}자).")
    head, body = split_user_content(content, path)
    candidates = find_link_candidates(body, items)
    refined = sanitize_links(call_deepseek(base_url, api_key, model, body, candidates), body, candidates)
    result = f"{head}\n\n{refined}\n" if head else f"{refined}\n"
    return {"content": result, "candidates": len(candidates), "partial": bool(head)}


def is_wiki_editor(wikijs_url: str, authorization: str, editor_groups: set[str]) -> bool:
    """브라우저가 보낸 Wiki.js JWT가 편집 그룹(editor_groups) 사용자 것인지 Wiki.js에 직접 물어본다.
    Wiki.js에 Google 자가 가입을 열면 누구나 로그인 사용자가 되므로, 로그인만으로는 허용하지 않는다
    (DeepSeek 호출 비용 보호)."""
    if not authorization.startswith("Bearer "):
        return False
    try:
        resp = requests.post(
            f"{wikijs_url}/graphql",
            headers={"Authorization": authorization},
            json={"query": "{ users { profile { id groups } } }"},
            timeout=10,
        )
        data = resp.json()
    except (requests.RequestException, ValueError):
        return False
    profile = ((data.get("data") or {}).get("users") or {}).get("profile")
    return bool(profile and profile.get("id") and editor_groups & set(profile.get("groups") or []))
