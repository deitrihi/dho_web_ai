# 생산 동선을 따라 구매·중간 제작 시 창고 적재량을 계산하는 순수 함수 모음
"""교역품만 창고에 들어간다. 레시피 책 생산은 어디서나, NPC 생산은 그 NPC가 있는 정류지에서만 할 수 있다.
제작 비용은 없는 것으로 보고 재료가 모이는 대로 만든다. 한 항구에서 나눠 사며 만들 수 있으므로 정류지 적재량은
그 정류지의 구매와 제작을 마친 뒤의 값이다.

모든 교역품을 슬롯 용량 비율로 나눠 실으면 슬롯마다 재료 구성이 같아서, 합계가 창고 안이면 슬롯 안에서 재료를
모아 제작할 수 있다. 그래서 적재량은 슬롯 합계로 계산하고 구매량만 split_by_caps로 나눈다."""


def is_goods(key: str) -> bool:
    return key.startswith("tradeGoods_")


def collect_craft_steps(entries: list[dict]) -> list[dict]:
    """entries = [{"recipe", "count", "tree"}]. 트리의 제작을 레시피별로 합쳐 하위 생산부터 정렬한다.
    inputs는 재료별 총 소비량, output은 결과물 키(소비품도 키는 있지만 창고에는 안 들어간다)."""
    steps: dict = {}

    def add(recipe, crafts, output, per_craft, nodes, depth):
        key = (recipe["item_id"], bool(recipe["npcs"]))
        s = steps.setdefault(key, {"key": key, "name": recipe["name"], "npc": bool(recipe["npcs"]), "crafts": 0,
                                   "inputs": {}, "output": output, "yield": per_craft, "depth": depth})
        s["crafts"] += crafts
        s["depth"] = max(s["depth"], depth)
        for n in nodes:
            if n["skip"] or not n["need"]:
                continue
            material = n["key"] or n["name"]
            s["inputs"][material] = s["inputs"].get(material, 0) + n["need"]
            if n["children"] is not None and n.get("recipe"):
                add(n["recipe"], n["crafts"], material, n["yield"], n["children"], depth + 1)

    for e in entries:
        recipe = e["recipe"]
        made = next(iter(recipe["yields"].items()), None)
        output = f"{made[0][0]}_{made[0][1]}" if made else None
        add(recipe, e["count"], output, made[1] if made else 1, e["tree"], 0)
    return sorted(steps.values(), key=lambda s: -s["depth"])


def simulate_cargo(stops: list[dict], steps: list[dict], cap: int) -> dict:
    """stops = [{"buys": [(재료 키, 수량)], "npcs": 이 정류지에서 할 NPC 생산 키들}]. 정류지마다 사고 나서 재료가 모인
    제작을 한다. 교역품이 늘어나는 제작은 창고에 들어가는 만큼만 나눠서 한다. peak = 정류지 적재량의 최대값이고,
    동선이 끝나도 결과물이 창고에 안 들어가 못 한 제작이 있으면 그 제작에 필요한 적재량까지 포함한다."""
    stock: dict = {}
    done = {s["key"]: 0 for s in steps}
    load = peak = 0
    needed = 0
    out = []

    def consumed(s, need, crafted):
        return -(-need * crafted // s["crafts"])  # 올림 — 다 만들면 소비량이 총량과 정확히 같아진다

    def change_of(s, before, k):
        spent = {m: consumed(s, need, before + k) - consumed(s, need, before) for m, need in s["inputs"].items()}
        gain = k * s["yield"] if s["output"] and is_goods(s["output"]) else 0
        return spent, gain - sum(q for m, q in spent.items() if is_goods(m))

    for stop in stops:
        for key, qty in stop["buys"]:
            stock[key] = stock.get(key, 0) + qty
            if is_goods(key):
                load += qty
        made: dict = {}
        progress = True
        while progress:
            progress = False
            needed = 0
            for s in steps:
                left = s["crafts"] - done[s["key"]]
                if left <= 0 or (s["npc"] and s["key"] not in stop["npcs"]):
                    continue
                before = done[s["key"]]
                k = left
                for m, need in s["inputs"].items():
                    k = min(k, (consumed(s, need, before) + stock.get(m, 0)) * s["crafts"] // need - before)
                if k <= 0:
                    continue
                spent, change = change_of(s, before, k)
                if change > 0 and not s["npc"] and load + change > cap:
                    wanted = load + change
                    while k > 0 and load + change > cap:
                        k = min(k - 1, k * max(cap - load, 0) // change)
                        if k > 0:
                            spent, change = change_of(s, before, k)
                    if k <= 0:
                        needed = max(needed, wanted)
                        continue
                for m, q in spent.items():
                    stock[m] -= q
                if s["output"]:
                    stock[s["output"]] = stock.get(s["output"], 0) + k * s["yield"]
                load += change
                done[s["key"]] = before + k
                made[s["key"]] = made.get(s["key"], 0) + k
                progress = True
        peak = max(peak, load)
        out.append({"load": load, "crafts": [{"name": s["name"], "count": made[s["key"]]} for s in steps
                                              if s["key"] in made]})
    peak = max(peak, needed)
    return {"peak": peak, "over": max(0, peak - cap), "stops": out,
            "unfinished": [{"name": s["name"], "count": s["crafts"] - done[s["key"]]} for s in steps
                           if done[s["key"]] < s["crafts"]]}


def split_by_caps(qty: int, caps: list[int]) -> list[int]:
    """수량을 슬롯 용량 비율로 나눈다. 내림한 뒤 남은 낱개는 나머지가 큰 슬롯부터(같으면 앞 슬롯) 준다."""
    total = sum(caps)
    if not total:
        return [0] * len(caps)
    shares = [qty * c // total for c in caps]
    order = sorted(range(len(caps)), key=lambda i: (-(qty * caps[i] % total), i))
    for i in order[:qty - sum(shares)]:
        shares[i] += 1
    return shares
