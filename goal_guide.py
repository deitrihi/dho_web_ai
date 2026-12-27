# 목표 공략(plan-goal-guide.md) — 목표 항목(애완동물·아이템·퀘스트·발견물)까지 해야 할 퀘스트·발견물을 정제 데이터로 거슬러 올라가 순서대로 늘어놓는다
"""
DB 접근 없이 fetch(category, item_id) → 정제 레코드 dict(없으면 None)만 받는다(compare.py와 같은 이유로 dho_webapp.py에서 분리).

따라가는 연결
- 애완동물: 권리서(색상별, 하나만 있으면 됨) → 권리서 아이템
- 직업: 추천장(면허장) → 추천장 아이템, 필요 레벨·전직 비용은 기타 조건
- 아이템(정제 '획득처' 칸이 있는 카테고리): 퀘스트·보물지도·아이템 사용 획득처는 그 출처를, 나머지(판매NPC·레시피 생산 …)는 끝 단계로.
  획득 방법 표에 없어도 퀘스트 '보상 아이템'에 있으면 그 퀘스트도 출처로(rewarders, 권리서처럼 퀘스트 보상으로만 적힌 아이템)
- 퀘스트·보물지도: 필요 조건 '선행 발견/퀘스트'·'선행 퀘스트'의 발견물·퀘스트, 퀘스트 '준비 아이템'(수량은 amounts에)
- 발견물: 발견 방법 출처(퀘스트·보물지도, 하나만 하면 됨)
- 아이템 획득처 '레시피 생산' → 레시피 → 레시피 책(아이템이라 다시 획득처를 따라감). 재료는 단계로 펼치지 않는다(생산 계획 페이지 몫)

여러 방법 중 하나만 하면 되는 곳(권리서 색상·획득처·발견 방법)은 picks(사용자 선택) > 선행 조건 원문의 힌트 > 단계가 가장 적은 방법 순으로 고른다.
선행 조건 한 줄 '[발견물] < 모험 | 퀘스트 …'의 퀘스트는 그 발견물을 찾는 퀘스트라 퀘스트의 직접 선행이 아니라 발견물의 발견 방법 힌트로 쓴다.

결과 단계 순서는 선행이 먼저 오는 순서(깊이 우선 후위)라 위에서부터 하면 된다.
"""
from typing import Callable

PREREQ_KINDS = ("선행 발견/퀘스트", "선행 퀘스트")  # 선행 퀘스트 = 연속 퀘스트 바로 앞 단계(draft_adventure_schema)
# 출처를 더 따라가는 획득처 종류 → 출처로 인정할 카테고리
FOLLOW_ACQ = {"퀘스트": {"quest"}, "보물지도": {"treasureMap"}, "아이템 사용": None, "레시피 생산": {"recipe"}}
MAX_NODES = 400  # 데이터가 꼬여 끝없이 커지는 경우 대비

Fetch = Callable[[str, int], dict | None]
Rewarders = Callable[[str, int], list[dict]]  # (category, item_id) → 그 아이템을 보상으로 주는 퀘스트 참조 목록


def key_of(category: str, item_id: int) -> str:
    return f"{category}:{item_id}"


def parse_key(key: str) -> tuple[str, int] | None:
    cat, _, num = key.partition(":")
    return (cat, int(num)) if cat and num.isdigit() else None


def _refs(v) -> list[dict]:
    """정제 참조 칸(참조 하나·참조 목록) → 참조 목록."""
    if isinstance(v, dict) and "item_id" in v:
        return [v]
    if isinstance(v, list):
        return [x for x in v if isinstance(x, dict) and "item_id" in x and x.get("category")]
    return []


def _skills(rec: dict) -> list[dict]:
    out = []
    for s in rec.get("필요 스킬") or []:
        sk = s.get("스킬") if isinstance(s, dict) else None
        if isinstance(sk, dict) and sk.get("item_id") is not None:
            out.append({"skill": key_of("skill", sk["item_id"]), "item_id": sk["item_id"],
                        "name": sk.get("name") or str(sk["item_id"]), "level": s.get("레벨")})
    return out


def _acq_label(row: dict) -> str:
    """획득처 행 하나 → '판매NPC · 리스본 · 판매 NPC 도구점 주인'."""
    parts = [row.get("종류") or "획득"]
    names = [s.get("name") for s in row.get("출처") or [] if s.get("name")]
    if names:
        parts.append(" / ".join(names))
    parts += [f"{k} {v}" for k, v in (row.get("상세") or {}).items() if v]
    return " · ".join(parts)


class Planner:
    def __init__(self, fetch: Fetch, picks: dict[str, str] | None = None, rewarders: Rewarders | None = None):
        self._fetch = fetch
        self._rewarders = rewarders
        self._recs: dict[tuple[str, int], dict | None] = {}
        self.picks = picks or {}
        self.hints: dict[str, str] = {}  # 발견물 키 → 선행 조건 원문에 같이 적힌 발견 퀘스트 키
        self.amounts: dict[str, int] = {}  # 아이템 키 → 퀘스트 준비 아이템으로 필요한 수량(여러 퀘스트면 가장 큰 값)
        self.prep: dict[str, dict[str, int]] = {}  # 퀘스트 키 → {아이템 키: 준비 수량}(할 일 계획에서 더하는 데)
        self._nodes: dict[str, dict] = {}
        self._closure: dict[str, frozenset] = {}

    def rec(self, category: str, item_id: int) -> dict | None:
        k = (category, item_id)
        if k not in self._recs:
            self._recs[k] = self._fetch(category, item_id)
        return self._recs[k]

    # ── 노드 하나: 이름·종류·직접 선행(all) 또는 하나만 고르는 선택지(options)·스킬·기타 조건 ──
    def node(self, key: str) -> dict:
        if key in self._nodes:
            return self._nodes[key]
        n = {"key": key, "category": None, "item_id": None, "name": key, "kind": "기타",
             "all": [], "options": [], "skills": [], "conds": [], "note": None, "missing": False}
        self._nodes[key] = n
        parsed = parse_key(key)
        if parsed is None:
            return n  # 획득처 끝 단계(가상 노드)는 만들 때 채운다(_acq_options)
        cat, iid = parsed
        n.update(category=cat, item_id=iid)
        rec = self.rec(cat, iid)
        if rec is None:
            n.update(missing=True, dead=True, kind=_KIND_LABEL.get(cat, "항목"))
            return n
        n["name"] = rec.get("name") or key
        if cat == "pet":
            n["kind"] = "애완동물"
            n["note"] = "권리서를 사용해 얻습니다"
            n["options"] = [key_of(r["category"], r["item_id"]) for r in _refs(rec.get("권리서"))]
        elif cat in ("quest", "treasureMap"):
            n["kind"] = "퀘스트" if cat == "quest" else "보물지도"
            n["skills"] = _skills(rec)
            n["all"], n["conds"] = self._prereqs(rec)
            if cat == "quest":
                n["places"] = [r.get("name") for r in _refs(rec.get("의뢰 장소")) if r.get("name")]
                n["prepare"] = [f"{(a.get('아이템') or {}).get('name')} {a.get('수량') or ''}".strip()
                                for a in rec.get("준비 아이템") or [] if isinstance(a, dict) and a.get("아이템")]
                for a in rec.get("준비 아이템") or []:
                    for t in _refs(a.get("아이템") if isinstance(a, dict) else None):
                        k = key_of(t["category"], t["item_id"])
                        if k != key and k not in n["all"]:
                            n["all"].append(k)
                        if isinstance(a.get("수량"), int):
                            self.amounts[k] = max(self.amounts.get(k, 0), a["수량"])
                            prep = self.prep.setdefault(key, {})
                            prep[k] = prep.get(k, 0) + a["수량"]
        elif cat == "recipe":
            n["kind"] = "레시피"
            n["skills"] = _skills(rec)
            book = rec.get("레시피 책")
            if isinstance(book, int):
                n["all"] = [key_of("recipeBook", book)]
            mats = [f"{(m.get('아이템') or {}).get('name')} {m.get('수량') or ''}".strip()
                    for m in rec.get("재료") or [] if isinstance(m, dict) and m.get("아이템")]
            n["note"] = f"재료(1회) {', '.join(mats)}" if mats else None
        elif cat == "job":
            # 전직 = 추천장(면허장) + 레벨 + 비용 — 추천장은 아이템이라 획득처(퀘스트 …)를 따라간다
            n["kind"] = "직업"
            letter = rec.get("추천장")
            if isinstance(letter, int):
                n["all"] = [key_of("certificate", letter)]
            levels = rec.get("필요 레벨") or {}
            if levels:
                n["conds"].append({"kind": "레벨", "text": ", ".join(
                    f"{k} {levels[k]}" for k in sorted(levels, key=lambda k: _LEVEL_ORDER.get(k, 9)))})
            if isinstance(rec.get("전직 비용"), int):
                n["conds"].append({"kind": "전직 비용", "text": f"{rec['전직 비용']:,} 두캇"})
        elif cat == "discovery":
            n["kind"] = "발견물"
            n["note"] = rec.get("발견 방법 원문")
            n["options"] = [key_of(r["category"], r["item_id"]) for r in _refs(rec.get("발견 방법 출처"))
                            if r["category"] in ("quest", "treasureMap")]
        elif cat == "city":  # 할 일 계획에 담은 도시 — 얻는 것이 아니라 가는 곳이라 획득처를 따라가지 않는다
            n["kind"] = "도시"
        else:
            n["kind"] = _KIND_LABEL.get(cat, "아이템")
            opts = self._acq_options(key, rec.get("획득처") or [])
            for q in (self._rewarders(cat, iid) if self._rewarders else []):
                k = key_of(q["category"], q["item_id"])
                if k != key and k not in opts:
                    opts.append(k)
            n["options"] = opts
            if not opts:
                n["note"] = "획득 방법 정보가 없습니다"
                n["dead"] = True
        return n

    def _prereqs(self, rec: dict) -> tuple[list[str], list[dict]]:
        deps, conds = [], []
        for c in rec.get("필요 조건") or []:
            if not isinstance(c, dict):
                continue
            if c.get("종류") not in PREREQ_KINDS:
                conds.append({"kind": c.get("종류") or "조건", "text": c.get("내용") or ""})
                continue
            targets = [t for t in _refs(c.get("대상")) if t["category"] in ("discovery", "quest", "treasureMap")]
            discs = [key_of("discovery", t["item_id"]) for t in targets if t["category"] == "discovery"]
            # 같은 줄의 발견물을 찾는 퀘스트면 힌트로만(발견물이 그 퀘스트를 선행으로 갖는다)
            found_by = {}
            for d in discs:
                for o in self.node(d)["options"]:
                    found_by.setdefault(o, d)
            for t in targets:
                k = key_of(t["category"], t["item_id"])
                if t["category"] != "discovery" and k in found_by:
                    self.hints.setdefault(found_by[k], k)
                elif k not in deps:
                    deps.append(k)
        return deps, conds

    def _acq_options(self, key: str, rows: list) -> list[str]:
        opts = []
        for i, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            kind = row.get("종류")
            if kind in FOLLOW_ACQ:
                allowed = FOLLOW_ACQ[kind]
                for s in _refs(row.get("출처")):
                    if allowed is None or s["category"] in allowed:
                        k = key_of(s["category"], s["item_id"])
                        if k != key and k not in opts:
                            opts.append(k)
                continue
            leaf = f"{key}#{i}"
            self._nodes[leaf] = {"key": leaf, "category": None, "item_id": None, "name": _acq_label(row),
                                 "kind": kind or "획득", "all": [], "options": [], "skills": [], "conds": [],
                                 "note": None, "missing": False,
                                 "links": [s for s in _refs(row.get("출처"))]}
            opts.append(leaf)
        return opts

    # ── 고르기 ──
    def closure(self, key: str, stack: frozenset = frozenset()) -> frozenset | None:
        """이 노드까지 필요한 노드 집합(자동 선택 기준). 순환이면 None."""
        if key in self._closure:
            return self._closure[key]
        if key in stack or len(stack) > 60:
            return None
        stack = stack | {key}
        n = self.node(key)
        out = {key}
        for d in n["all"]:
            c = self.closure(d, stack)
            if c:
                out |= c
        pick = self.choose(key, stack)
        if pick is not None:
            out |= self.closure(pick, stack) or {pick}
        res = frozenset(out)
        self._closure[key] = res
        return res

    def choose(self, key: str, stack: frozenset = frozenset()) -> str | None:
        opts = self.node(key)["options"]
        if not opts:
            return None
        for want in (self.picks.get(key), self.hints.get(key)):
            if want in opts:
                return want
        best, best_size = opts[0], None
        for o in opts:
            c = self.closure(o, stack | {key})
            # 방법을 모르는 곳(획득 정보·정제 데이터 없음)으로 가는 선택지는 단계가 적어도 뒤로
            size = (len(c) + 1000 * sum(1 for x in c if self.node(x).get("dead"))) if c is not None else 10**6
            if best_size is None or size < best_size:
                best, best_size = o, size
        return best

    # ── 전체 계획 ──
    def plan(self, goal: str) -> dict:
        return {"goal": goal, **self._walk([goal])}

    def plan_many(self, targets: list[dict]) -> dict:
        """할 일 계획(plan-todo-plan.md) — 담은 순서대로 목표마다 아직 없는 선행을 그 앞에 붙인다. 겹치는 단계는 하나.
        targets = [{"key", "with_prereq"(기본 True)}]. 선행을 끈 목표는 그 항목만 한 단계(다른 목표의 선행으로 이미 있으면 그대로).
        단계마다 target(담은 목표인지), prep(계획에 든 퀘스트들의 준비 아이템 수량 합)을 붙인다."""
        keys = [t["key"] for t in targets]
        out = self._walk(keys, alone={t["key"] for t in targets if t.get("with_prereq") is False})
        quests = [s["key"] for s in out["steps"] if s["key"] in self.prep]
        for s in out["steps"]:
            s["target"] = s["key"] in keys
            s["prep"] = sum(self.prep[q].get(s["key"], 0) for q in quests) or None
        return out

    def _walk(self, goals: list[str], alone: set[str] = frozenset()) -> dict:
        order: list[str] = []
        deps: dict[str, list[str]] = {}
        chosen: dict[str, str] = {}
        visiting: set[str] = set()

        def visit(k: str):
            if k in deps or k in visiting or len(deps) >= MAX_NODES:
                return
            visiting.add(k)
            n = self.node(k)
            ds = list(n["all"])
            pick = self.choose(k)
            if pick is not None:
                chosen[k] = pick
                ds.append(pick)
            ds = [d for d in ds if d not in visiting]  # 순환은 끊는다
            for d in ds:
                visit(d)
            visiting.discard(k)
            deps[k] = [d for d in ds if d in deps]
            order.append(k)

        for g in goals:
            if g in alone:
                if g not in deps and len(deps) < MAX_NODES:
                    self.node(g)
                    deps[g] = []
                    order.append(g)
            else:
                visit(g)
        steps = []
        for k in order:
            n = dict(self.node(k))
            n["deps"] = deps[k]
            n["chosen"] = chosen.get(k)
            n["option_nodes"] = [{"key": o, "name": self.node(o)["name"], "kind": self.node(o)["kind"]}
                                 for o in n["options"]] if len(n["options"]) > 1 else []
            n["amount"] = self.amounts.get(k)
            n["makes"] = None  # 레시피 단계: 이 레시피로 만들 아이템 {key, name, amount}(생산 계획 횟수)
            steps.append(n)
        by_key = {s["key"]: s for s in steps}
        for s in steps:
            r = by_key.get(s["chosen"]) if s["chosen"] else None
            if r is not None and r["category"] == "recipe" and r["makes"] is None:
                r["makes"] = {"key": s["key"], "name": s["name"], "amount": s["amount"]}
        return {"steps": steps, "truncated": len(deps) >= MAX_NODES}


_KIND_LABEL = {"quest": "퀘스트", "discovery": "발견물", "treasureMap": "보물지도", "pet": "애완동물", "recipe": "레시피",
               "recipeBook": "레시피 책", "job": "직업", "certificate": "추천장"}
_LEVEL_ORDER = {"모험": 0, "교역": 1, "전투": 2, "합계": 3}  # jsonb가 키 순서를 바꿔 저장해서 게임 화면 순서로


def summarize(steps: list[dict], done: set[str] = frozenset()) -> dict:
    """남은 단계 기준 요약 — 스킬별 최고 레벨(그 레벨이 필요한 단계), 기타 조건(중복 제거), 종류별 개수, 지금 할 수 있는 단계."""
    left = [s for s in steps if s["key"] not in done]
    skills: dict[str, dict] = {}
    for s in left:
        for sk in s["skills"]:
            cur = skills.get(sk["skill"])
            lv = sk["level"] or 0
            if cur is None or lv > (cur["level"] or 0):
                skills[sk["skill"]] = {**sk, "step": s["name"], "step_key": s["key"]}
    conds: dict[tuple, dict] = {}
    for s in left:
        for c in s["conds"]:
            conds.setdefault((c["kind"], c["text"]), {**c, "steps": []})["steps"].append(s["name"])
    counts: dict[str, int] = {}
    for s in left:
        counts[s["kind"]] = counts.get(s["kind"], 0) + 1
    ready = [s for s in left if all(d in done for d in s["deps"])]
    return {
        "skills": sorted(skills.values(), key=lambda x: (-(x["level"] or 0), x["name"])),
        "conds": list(conds.values()),
        "counts": counts,
        "left": len(left),
        "total": len(steps),
        "ready": ready,
    }


def build(fetch: Fetch, goal: str, picks: dict[str, str] | None = None, rewarders: Rewarders | None = None) -> dict:
    planner = Planner(fetch, picks, rewarders)
    out = planner.plan(goal)
    out["summary"] = summarize(out["steps"])
    return out
