// 선박 빌드 자동 강화 추천 — 목표 성능의 남은 강화 상한을 채우는 재료 조합과 강화 줄 수를 고른다(화면과 분리한 계산)
(function (root) {
  const EPS = 1e-9;

  // 후보 하나가 지금 남은 양에서 채우는 비율의 합. 성능마다 단위가 달라(돛 30, 선회 2) 필요량 대비 비율로 잰다
  function gain(c, rem, need) {
    let g = 0;
    for (const t in rem) {
      if (c.only && !c.only.includes(t)) continue;
      const v = c.stats[t] || 0;
      if (rem[t] > 0 && v > 0) g += Math.min(v, rem[t]) / need[t];
    }
    return g;
  }

  // 정해진 칸 수(free) 안에서 욕심쟁이로 채운다. prefer면 등급(즐겨찾기 0, 일반 1, 캐시 2)이 먼저, 아니면 효율이 먼저
  // start: 이미 고른 재료 {칸: [후보]}에서 이어서 채운다
  function fill(need, pools, free, prefer, avoid, start = {}) {
    const rem = {...need}, picks = {};
    free = {...free};
    for (const kind in pools) {
      picks[kind] = [...(start[kind] || [])];
      free[kind] -= picks[kind].length;
      for (const c of picks[kind]) for (const t in rem) rem[t] -= c.stats[t] || 0;
    }
    const loss = (c) => avoid.reduce((s, k) => s + Math.min(0, c.stats[k] || 0), 0);
    for (;;) {
      if (Object.values(rem).every((v) => v <= 0)) break;
      let best = null;
      for (const kind in pools) {
        if (!(free[kind] > 0)) continue;
        for (const c of pools[kind]) {
          const g = gain(c, rem, need);
          if (g <= EPS) continue;
          const cand = {kind, c, g, loss: loss(c)};
          if (!best || better(cand, best, prefer)) best = cand;
        }
      }
      if (!best) break;
      picks[best.kind].push(best.c);
      free[best.kind]--;
      for (const t in rem) rem[t] -= best.c.stats[t] || 0;
    }
    return {picks, rem, ok: Object.values(rem).every((v) => v <= 0)};
  }

  // 못 채운 양(필요량 대비 비율의 합)
  const shortfall = (res, need) => Object.keys(res.rem).reduce((s, t) => s + Math.max(0, res.rem[t]) / need[t], 0);

  // 욕심쟁이가 못 채우면 고른 재료 하나를 같은 칸의 다른 재료로 바꾸고 빈 칸을 다시 채워 본다.
  // 못 채운 양이 줄면 받아들이고, 더 줄지 않을 때까지 되풀이한다(예: 내파 붙은 세일 대신 세로돛 세일 + 일반 칸 내파)
  function improve(res, need, pools, free, avoid) {
    for (let step = 0; step < 20 && !res.ok; step++) {
      let best = res, bestShort = shortfall(res, need);
      for (const kind in res.picks) {
        const picked = res.picks[kind];
        for (const id of new Set(picked.map((c) => c.id))) {
          const at = picked.findIndex((c) => c.id === id);
          for (const alt of pools[kind]) {
            if (alt.id === id) continue;
            const start = {...res.picks, [kind]: picked.map((c, i) => (i === at ? alt : c))};
            const next = fill(need, pools, free, false, avoid, start);
            const short = shortfall(next, need);
            if (short < bestShort - EPS) { best = next; bestShort = short; }
          }
        }
      }
      if (best === res) break;
      res = best;
    }
    return res;
  }

  function better(a, b, prefer) {
    if (prefer && a.c.tier !== b.c.tier) return a.c.tier < b.c.tier;
    if (Math.abs(a.g - b.g) > EPS) return a.g > b.g;
    if (a.loss !== b.loss) return a.loss > b.loss;
    if (a.c.tier !== b.c.tier) return a.c.tier < b.c.tier;
    return a.c.order < b.c.order;
  }

  // need: {성능: 채워야 할 양}(0 이하는 이미 참), pools: {칸: [{id, stats: {성능: 기대값}, tier, order}]},
  // perRow: {칸: 강화 1줄당 칸 수}, fixed: {칸: 이미 막힌 칸 수}, minRows: 지금 줄 수, avoid: 효율이 같을 때 덜 깎을 성능.
  // 반환 {rows, picks: {칸: [id]}(칸 안에서 order 순), left: {성능: 못 채운 양}, unreachable: [올릴 재료가 없는 성능]}
  function recommend({need, pools, perRow, fixed = {}, minRows = 0, maxRows = 30, avoid = []}) {
    const targets = Object.keys(need).filter((t) => need[t] > 0);
    const goal = Object.fromEntries(targets.map((t) => [t, need[t]]));
    // 목표 성능을 하나라도 깎는 재료는 뺀다. 캐시 재료(tier 2)는 일반 재료로 못 올리는 성능에만 쓴다
    const clean = {};
    for (const kind in pools) clean[kind] = pools[kind].filter((c) => targets.every((t) => (c.stats[t] || 0) >= 0));
    const raises = (c, t) => (c.stats[t] || 0) > 0;
    const anyRaise = (t, ok) => Object.values(clean).some((list) => list.some((c) => ok(c) && raises(c, t)));
    const cashOnly = targets.filter((t) => !anyRaise(t, (c) => c.tier < 2));
    // 즐겨찾기가 아닌 캐시 재료는 그 성능을 채울 때만 고른다(다른 성능에는 일반 재료가 먼저, 사용자 2026-12-14)
    const pool = {};
    for (const kind in clean) {
      pool[kind] = clean[kind].filter((c) => c.tier < 2 || cashOnly.some((t) => raises(c, t)))
        .map((c) => (c.tier < 2 ? c : {...c, only: cashOnly.filter((t) => raises(c, t))}));
    }
    // 같은 칸에서 목표 성능이 모두 같거나 낮고 등급·덜 깎기도 나을 게 없는 재료는 빼서 계산을 줄인다(화면에서 바로 다시 계산하므로)
    const loss = (c) => avoid.reduce((sum, k) => sum + Math.min(0, c.stats[k] || 0), 0);
    const covers = (d, c) => d !== c && !d.only && d.tier <= c.tier && loss(d) >= loss(c)
      && targets.every((t) => (d.stats[t] || 0) >= (c.stats[t] || 0))
      && (d.tier < c.tier || loss(d) > loss(c) || targets.some((t) => (d.stats[t] || 0) > (c.stats[t] || 0)) || d.order < c.order);
    for (const kind in pool) {
      pool[kind] = pool[kind].filter((c) => targets.some((t) => raises(c, t)));
      pool[kind] = pool[kind].filter((c) => c.only || !pool[kind].some((d) => covers(d, c)));
    }
    const unreachable = targets.filter((t) => !anyRaise(t, () => true));
    for (const t of unreachable) delete goal[t];
    const freeFor = (r) => Object.fromEntries(Object.keys(perRow).map((k) => [k, Math.max(0, perRow[k] * r - (fixed[k] || 0))]));

    // 가장 적은 줄 수: 효율 우선으로 채워 보고 모자라면 바꿔 보기까지
    const solve = (r, prefer) => improve(fill(goal, pool, freeFor(r), prefer, avoid), goal, pool, freeFor(r), avoid);
    let rMin = maxRows, fallback = null;
    for (let r = 0; r <= maxRows; r++) {
      fallback = solve(r, false);
      if (fallback.ok) { rMin = r; break; }
    }
    // 그 줄 수(지금 줄이 더 많으면 지금 줄 수) 안에서 즐겨찾기 → 일반 → 캐시 순으로 먼저 골라 보고, 안 되면 효율 우선 조합
    const rows = Math.max(minRows, rMin);
    let res = solve(rows, true);
    if (!res.ok) res = fallback;

    const picks = {}, left = {};
    for (const kind in res.picks) picks[kind] = res.picks[kind].sort((a, b) => a.order - b.order).map((c) => c.id);
    for (const t of targets) {
      const v = t in res.rem ? res.rem[t] : need[t];
      if (v > 0) left[t] = v;
    }
    return {rows, picks, left, unreachable};
  }

  root.shipEnhRecommend = recommend;
  if (typeof module !== "undefined") module.exports = recommend;
})(typeof window !== "undefined" ? window : globalThis);
