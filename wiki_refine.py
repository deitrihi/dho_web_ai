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

SYSTEM_PROMPT = """너는 "대항해시대 온라인" 게임 위키의 편집자다. 사용자가 준 Markdown 문서를 다듬는다.

규칙
- 사실, 수치, 의미를 바꾸거나 새 정보를 지어내지 않는다. 내용을 빼지도 않는다.
- 맞춤법, 띄어쓰기, 어색한 문장을 고치고 읽기 쉽게 제목/목록/표 구조를 정리한다.
- 이미 있는 링크, 이미지, HTML 주석(<!-- -->), 코드 블록은 그대로 둔다.
- 항목 링크: 아래 "링크 후보" 중 본문이 실제로 그 게임 항목을 가리키는 경우에만, 문서에서 처음 등장하는 곳 한 번만 [표시텍스트](경로) 형식으로 링크한다.
  - 경로는 후보에 적힌 값을 그대로 쓴다. 후보에 없는 경로는 절대 만들지 않는다.
  - 같은 이름의 후보가 여러 개면 문맥에 맞는 하나를 고르고, 판단이 어려우면 링크하지 않는다.
  - 일반 단어로 쓰인 경우(예: 사람 이름과 우연히 같은 단어)는 링크하지 않는다.
  - 제목(#) 줄 안에는 링크를 걸지 않는다.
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


def is_wiki_user(wikijs_url: str, authorization: str) -> bool:
    """브라우저가 보낸 Wiki.js JWT가 로그인 사용자 것인지 Wiki.js에 직접 물어본다."""
    if not authorization.startswith("Bearer "):
        return False
    try:
        resp = requests.post(
            f"{wikijs_url}/graphql",
            headers={"Authorization": authorization},
            json={"query": "{ users { profile { id } } }"},
            timeout=10,
        )
        data = resp.json()
    except (requests.RequestException, ValueError):
        return False
    profile = ((data.get("data") or {}).get("users") or {}).get("profile")
    return bool(profile and profile.get("id"))
