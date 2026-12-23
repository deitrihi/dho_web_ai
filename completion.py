# 캐릭터 완료 체크의 연결 규칙 — 항목을 함께 완료로 만드는 항목(퀘스트→발견물, 테마→레거시, 앨범→보물지도)을 거슬러 찾고 캐릭터별 상태를 낸다
"""
DB 접근 없이 parents(category, item_id) → [(category, item_id)]만 받는다(goal_guide.py와 같은 이유).
parents는 "그 항목을 완료하면 이 항목도 완료되는" 항목들이다(plan-character-completion.md).
- 발견물 ← 그 발견물을 가리키는 퀘스트·보물지도·침몰선·레거시('발견물' 칸)
- 레거시 ← 그 레거시의 테마
- 보물지도 ← '항목'에 그 보물지도가 든 메모리얼 앨범
레거시 테마는 그 테마의 레거시(parts)를 모두 완료해도 완료다.
저장하는 건 직접 체크한 것뿐이라, 출처를 해제하면 연결 완료도 같이 풀린다.
"""
from typing import Callable

CATEGORIES = ("quest", "shipwreck", "treasureMap", "legacy", "legacyTheme", "memorialAlbum", "discovery", "aide", "job")
# 버튼·팝업에 쓰는 이름(plan-rescue-jobchange.md). 부관은 구조 대상('구조' 칸 예)만, 직업은 전직 이력. 없으면 '완료'.
LABELS = {"aide": "구조", "job": "전직"}


def label(category: str) -> str:
    return LABELS.get(category, "완료")

Key = tuple[str, int]
Parents = Callable[[str, int], list[Key]]


def sources(parents: Parents, key: Key) -> list[Key]:
    """key를 완료로 만드는 항목 전부(여러 단계, 가까운 것부터). 순환이 있어도 끝난다."""
    seen, out, queue = {key}, [], [key]
    while queue:
        for p in parents(*queue.pop(0)):
            if p not in seen:
                seen.add(p)
                out.append(p)
                queue.append(p)
    return out


def with_deps(done, deps: dict[str, list[str]]) -> set[str]:
    """완료한 할 일 계획 단계와 그 선행 전부 — static/plan_done.js와 같은 규칙(완료한 단계의 선행은 완료로 본다)."""
    seen, stack = set(), list(done)
    while stack:
        k = stack.pop()
        if k not in seen:
            seen.add(k)
            stack.extend(deps.get(k, []))
    return seen


def status(key: Key, done: set[Key], srcs: list[Key], parts: list[Key]) -> dict:
    """캐릭터 하나의 상태. done = 그 캐릭터가 직접 체크한 항목들."""
    explicit = key in done
    via = [s for s in srcs if s in done]
    parts_done = bool(parts) and all(p in done for p in parts)
    return {"explicit": explicit, "via": via, "parts_done": parts_done,
            "done": explicit or bool(via) or parts_done}
