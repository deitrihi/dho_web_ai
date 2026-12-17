// 선박 빌드 자동 강화 추천 — 목표 성능의 남은 강화 상한을 채우는 재료 조합과 강화 줄 배치를 고른다(화면과 분리한 계산)
(function (root) {
  const EPS = 1e-7;

  // 단체법(2단계). 최소화 c·x, 제약 [{a, op: "<=" | ">=", b}], x ≥ 0. 해가 없으면 null.
  // 목적 계수가 모두 0 이상이라 무한히 내려가는 경우는 없다
  function solveLP(c, cons) {
    const n = c.length, m = cons.length;
    const rows = cons.map(({a, op, b}) => (b < 0 ? {a: a.map((v) => -v), op: op === "<=" ? ">=" : "<=", b: -b} : {a, op, b}));
    const nSlack = m, nArt = rows.filter((r) => r.op === ">=").length, N = n + nSlack + nArt;
    const T = [], basis = [], inBasis = new Array(N).fill(false);
    let art = n + nSlack;
    rows.forEach((r, i) => {
      const row = new Array(N + 1).fill(0);
      r.a.forEach((v, j) => { row[j] = v; });
      row[n + i] = r.op === "<=" ? 1 : -1;
      if (r.op === ">=") { row[art] = 1; basis.push(art++); } else basis.push(n + i);
      row[N] = r.b;
      T.push(row);
    });
    basis.forEach((b) => { inBasis[b] = true; });
    const isArt = (j) => j >= n + nSlack;
    let d = null;  // 줄인 비용 행(피벗 때 함께 갱신)
    function pivot(r, j) {
      const p = T[r][j], R = T[r];
      for (let k = 0; k <= N; k++) R[k] /= p;
      for (let i = 0; i < m; i++) {
        const f = T[i][j];
        if (i === r || Math.abs(f) < 1e-12) continue;
        const Ti = T[i];
        for (let k = 0; k <= N; k++) Ti[k] -= f * R[k];
      }
      if (d) { const f = d[j]; if (f) for (let k = 0; k < N; k++) d[k] -= f * R[k]; }
      inBasis[basis[r]] = false;
      inBasis[j] = true;
      basis[r] = j;
    }
    function run(cost, allowed) {
      // 줄인 비용 = cost_j − Σ cost_basis · T[i][j]
      d = cost.slice();
      for (let i = 0; i < m; i++) { const cb = cost[basis[i]]; if (cb) for (let k = 0; k < N; k++) d[k] -= cb * T[i][k]; }
      for (let iter = 0; iter < 5000; iter++) {
        // 들어갈 열: 처음엔 줄인 비용이 가장 작은 열(빠름), 오래 돌면 번호가 가장 작은 열(Bland, 순환 방지)
        let enter = -1, most = -EPS;
        for (let j = 0; j < N; j++) {
          if (inBasis[j] || !allowed(j) || !(d[j] < most)) continue;
          most = d[j]; enter = j;
          if (iter > 200) break;
        }
        if (enter < 0) break;
        let leave = -1, best = Infinity;
        for (let i = 0; i < m; i++) {
          if (T[i][enter] > EPS) {
            const ratio = T[i][N] / T[i][enter];
            if (ratio < best - EPS || (Math.abs(ratio - best) <= EPS && basis[i] < basis[leave])) { best = ratio; leave = i; }
          }
        }
        if (leave < 0) break;
        pivot(leave, enter);
      }
      d = null;
    }
    if (nArt) {
      run(Array.from({length: N}, (_, j) => (isArt(j) ? 1 : 0)), () => true);
      const infeas = basis.reduce((s, b, i) => s + (isArt(b) ? T[i][N] : 0), 0);
      if (infeas > 1e-6) return null;
      // 0으로 남은 인공 변수는 다른 열로 바꿔 내보낸다(못 바꾸면 그 제약은 중복이라 그대로 둔다)
      basis.forEach((b, i) => {
        if (!isArt(b)) return;
        for (let j = 0; j < n + nSlack; j++) if (Math.abs(T[i][j]) > EPS && !inBasis[j]) { pivot(i, j); return; }
      });
    }
    run(Array.from({length: N}, (_, j) => (j < n ? c[j] : 0)), (j) => !isArt(j));
    const x = new Array(n).fill(0);
    basis.forEach((b, i) => { if (b < n) x[b] = T[i][N]; });
    return {x, z: x.reduce((s, v, j) => s + v * c[j], 0)};
  }

  // 분기 한정. ints: 정수여야 하는 변수 번호. stopAt: 이 값 이하인 정수해를 찾으면 바로 멈추고,
  // 이 값을 넘는 가지는 버린다(가능 여부만 볼 때). seed: 이미 아는 정수해(이보다 나은 것만 찾는다).
  // 노드 상한에 닿으면 그때까지 찾은 가장 좋은 해(없으면 null)를 돌려준다 — 화면에서 바로 다시 계산하므로 시간을 묶는다.
  // repair(lp.x): 노드마다 LP 해로 정수해를 만들어 보는 보조 함수({x, z} 또는 null)
  function solveILP(c, cons, ints, {stopAt = -Infinity, nodeLimit = 300, seed = null, repair = null} = {}) {
    let best = seed;
    const stack = [[]];
    for (let nodes = 0; stack.length && nodes < nodeLimit; nodes++) {
      const extra = stack.pop();
      const lp = solveLP(c, cons.concat(extra));
      if (!lp || (best && lp.z >= best.z - 1e-6) || (stopAt > -Infinity && lp.z > stopAt + 1e-6)) continue;
      if (repair) {
        const h = repair(lp.x);
        if (h && (!best || h.z < best.z - 1e-6)) best = h;
        if (best && best.z <= stopAt + 1e-6) break;
      }
      let j = -1, frac = 0;
      for (const v of ints) {
        const f = lp.x[v] - Math.floor(lp.x[v] + 1e-6);
        const d = Math.min(f, 1 - f);
        if (d > 1e-6 && d > frac) { frac = d; j = v; }
      }
      if (j < 0) {
        best = {x: lp.x.map((v, k) => (ints.includes(k) ? Math.round(v) : v)), z: lp.z};
        if (best.z <= stopAt + 1e-6) break;
        continue;
      }
      const unit = (k) => Array.from({length: c.length}, (_, i) => (i === k ? 1 : 0));
      // 올림 쪽을 먼저 본다(채우는 문제라 가능한 해를 빨리 찾는다)
      stack.push([...extra, {a: unit(j), op: "<=", b: Math.floor(lp.x[j])}]);
      stack.push([...extra, {a: unit(j), op: ">=", b: Math.ceil(lp.x[j])}]);
    }
    return best;
  }

  // need: {성능: 채워야 할 양}(0 이하는 이미 참, 남은 칸 채우기에만 쓴다), cap: {성능: 강화 상한}(남은 칸 채우기의 비교 잣대),
  // pools: {칸: [{id, stats: {성능: 기대값}, tier(즐겨찾기 0, 일반 1, 캐시 2), cash, order}]}, perRow: {칸: 강화 1줄당 칸 수},
  // rows: 남길 줄마다 {free: {칸: 빈 칸 수}, cash: 직접 넣은 캐시 재료가 있는지}, base: 기본 강화 횟수,
  // avoid: 효율이 같을 때 덜 깎을 성능, maxRows: 줄 수 안전 상한, cashRule: 기본 + 2번째 줄부터 줄마다 캐시 1개(false면 캐시 줄 없음 — 재료 추천 '일반').
  // 반환 {rows, slots: 줄마다 {칸: [id]}, left: {성능: 못 채운 양}, unreachable, cashRows: 캐시가 필요한 줄 수, cashShort: 캐시를 못 넣은 줄 수}
  function recommend({need, cap = {}, pools, perRow, rows: kept = [], base = 0, avoid = [], maxRows = 60, cashRule = true}) {
    const kinds = Object.keys(perRow);
    const goalStats = Object.keys(need);
    const active = goalStats.filter((t) => need[t] > 0);
    const raises = (c, t) => (c.stats[t] || 0) > 0;
    const loss = (c) => avoid.reduce((s, k) => s + Math.min(0, c.stats[k] || 0), 0);
    const all = kinds.flatMap((k) => (pools[k] || []).map((c) => ({...c, kind: k})));
    const unreachable = active.filter((t) => !all.some((c) => raises(c, t)));
    const targets = active.filter((t) => !unreachable.includes(t));
    // 캐시로만 올릴 수 있는 성능(즐겨찾기 캐시는 일반 재료처럼 본다)
    const cashOnly = targets.filter((t) => !all.some((c) => c.tier < 2 && raises(c, t)));
    const limited = (c) => c.tier === 2 && !cashOnly.some((t) => raises(c, t));
    // 이미 상한까지 찬 목표 — 깎는 재료(대 라틴세일의 가로돛 −5 등)로 필요량 밑으로 내려가지 않게만 막는다
    const hard = goalStats.filter((t) => need[t] <= 0);
    const compared = targets.concat(hard);

    // 정수계획 후보: 목표 성능을 올리는 재료와 캐시 재료(캐시 줄에 넣을 몫). 같은 칸에서 다른 재료보다 나을 게 없는 재료는 뺀다.
    // 우선순위(등급, 같은 등급이면 설정한 재료 순서)가 뒤인 재료는 성능이 좋아도 앞선 재료를 빼지 않는다(개수를 아끼지 않으므로)
    const covers = (d, c) => d !== c && d.kind === c.kind && !!d.cash === !!c.cash && limited(d) === limited(c)
      && (d.tier < c.tier || (d.tier === c.tier && d.order <= c.order))
      && loss(d) >= loss(c) && compared.every((t) => (d.stats[t] || 0) >= (c.stats[t] || 0))
      && (d.tier < c.tier || loss(d) > loss(c) || targets.some((t) => (d.stats[t] || 0) > (c.stats[t] || 0)) || d.order < c.order);
    let cand = all.filter((c) => c.cash || targets.some((t) => raises(c, t)));
    cand = cand.filter((c) => !cand.some((d) => covers(d, c)));

    // 줄 r개일 때 칸별 빈 칸 수와 캐시가 필요한 줄(기본 + 2번째 줄부터, 직접 넣은 캐시가 없고 빈 칸이 있는 줄)
    const layout = (r) => Array.from({length: r}, (_, i) => (i < kept.length
      ? {free: {...kept[i].free}, cash: !!kept[i].cash} : {free: {...perRow}, cash: false}));
    const needsCash = (row, i) => cashRule && i >= base + 1 && !row.cash && kinds.some((k) => row.free[k] > 0);
    const W = 1000;
    // 재료 비용 = 우선순위 × 목표를 채우는 몫. 줄 수는 이미 정해졌으니 칸(재료 개수)을 아낄 이유가 없다 —
    // 같은 양을 채우면 개수와 상관없이 우선순위(즐겨찾기 1~2, 일반 3~4, 캐시 5~6, 그 안에서는 설정한 재료 순서)가 앞선 재료를 쓴다.
    // 몫은 재료 하나가 목표마다 필요량까지 채우는 비율의 합, 개수 항(0.001)은 쓸데없는 재료를 넣지 않게만
    const nOrder = Math.max(0, ...cand.map((m) => m.order)) + 1;
    const share = (m) => targets.reduce((s, t) => s + Math.min(Math.max(0, m.stats[t] || 0), need[t]) / need[t], 0);
    const cost = (m) => (2 * m.tier + 1 + m.order / nOrder) * share(m) + 0.001 * (m.tier + 1) + 0.01 * -loss(m);
    // 줄 r개의 정수계획. costs면 재료 비용(위, 덜 깎기 포함)까지, 아니면 못 채운 양만 본다
    function model(r, {costs = false, stopAt, seed} = {}) {
      const L = layout(r), y = L.filter(needsCash).length;
      const nx = cand.length, n = nx + targets.length;
      const c = new Array(n).fill(0);
      cand.forEach((m, j) => { if (costs) c[j] = cost(m); });
      targets.forEach((t, i) => { c[nx + i] = W / need[t]; });
      const row = (f) => Array.from({length: n}, (_, j) => f(j));
      const cons = [];
      targets.forEach((t, i) => cons.push({a: row((j) => (j < nx ? cand[j].stats[t] || 0 : j === nx + i ? 1 : 0)), op: ">=", b: need[t]}));
      for (const k of kinds) {
        const free = L.reduce((s, x) => s + (x.free[k] || 0), 0);
        cons.push({a: row((j) => (j < nx && cand[j].kind === k ? 1 : 0)), op: "<=", b: free});
      }
      if (y && cand.some((m) => m.cash)) cons.push({a: row((j) => (j < nx && cand[j].cash ? 1 : 0)), op: ">=", b: y});
      cons.push({a: row((j) => (j < nx && limited(cand[j]) ? 1 : 0)), op: "<=", b: y});
      const hardCut = hard.filter((t) => cand.some((m) => (m.stats[t] || 0) < 0));
      for (const t of hardCut) cons.push({a: row((j) => (j < nx ? cand[j].stats[t] || 0 : 0)), op: ">=", b: need[t]});
      const z = (x) => x.reduce((s, v, j) => s + v * c[j], 0);
      const freeK = Object.fromEntries(kinds.map((k) => [k, L.reduce((s, x) => s + (x.free[k] || 0), 0)]));
      // LP 해를 내림하고, 캐시 줄 몫과 모자란 양을 욕심쟁이로 채운다(남은 양을 가장 많이 줄이는 재료)
      function repair(lpx) {
        const x = cand.map((_, j) => Math.floor(lpx[j] + 1e-6));
        const free = {...freeK}, rem = {};
        targets.concat(hardCut).forEach((t) => { rem[t] = need[t]; });
        let cash = 0, lim = 0;
        const add = (j) => {
          const m = cand[j];
          x[j]++; free[m.kind]--; if (m.cash) cash++; if (limited(m)) lim++;
          for (const t in rem) rem[t] -= m.stats[t] || 0;
        };
        cand.forEach((m, j) => {
          free[m.kind] -= x[j]; if (m.cash) cash += x[j]; if (limited(m)) lim += x[j];
          for (const t in rem) rem[t] -= (m.stats[t] || 0) * x[j];
        });
        // 넣으면 이미 찬 목표가 필요량 밑으로 내려가는 재료
        const breaks = (m) => hardCut.some((t) => rem[t] - (m.stats[t] || 0) > 1e-6);
        if (kinds.some((k) => free[k] < 0) || lim > y || hardCut.some((t) => rem[t] > 1e-6)) return null;
        const gain = (m) => targets.reduce((s, t) => s + (Math.max(0, rem[t]) - Math.max(0, rem[t] - (m.stats[t] || 0))) / need[t], 0);
        const pickBest = (ok) => {
          let bj = -1, bg = -Infinity;
          cand.forEach((m, j) => {
            if (!(free[m.kind] > 0) || (limited(m) && lim >= y) || breaks(m) || !ok(m)) return;
            const g = gain(m) - 1e-4 * m.tier;
            if (g > bg) { bg = g; bj = j; }
          });
          return bj;
        };
        while (cash < y) { const j = pickBest((m) => m.cash); if (j < 0) break; add(j); }
        while (targets.some((t) => rem[t] > 1e-6)) {
          const j = pickBest(() => true);
          if (j < 0 || gain(cand[j]) <= EPS) break;
          add(j);
        }
        const full = x.concat(targets.map((t) => Math.max(0, rem[t])));
        return {x: full, z: z(full)};
      }
      const res = solveILP(c, cons, cand.map((_, j) => j),
                           {stopAt: stopAt == null ? -Infinity : stopAt * W, seed: seed && {x: seed.x, z: z(seed.x)}, repair});
      const short = res ? targets.reduce((s, t, i) => s + res.x[nx + i] / need[t], 0) : Infinity;
      return {res, short, L};
    }

    // 가장 적은 줄 수: 목표를 다 채우는 줄 수를 이분 탐색(줄 수 상한까지 가도 못 채우면 그만큼 채우는 가장 적은 줄 수).
    // 시간 안에 판정하지 못한 줄 수는 못 채우는 것으로 본다
    let lo = kept.length, hi = Math.max(lo, maxRows), target = 0;
    const found = new Map();
    const ok = (r) => {
      const m = model(r, {stopAt: target});
      if (m.short <= target + 1e-6) { found.set(r, m.res); return true; }
      return false;
    };
    if (!targets.length) hi = lo;
    else if (!ok(hi)) {
      const m = model(hi);
      target = m.short;
      found.set(hi, m.res);
    }
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (ok(mid)) hi = mid; else lo = mid + 1;
    }
    const r = lo, {res, L} = model(r, {costs: true, seed: found.get(r)});

    // 고른 재료와 남은 합
    const total = Object.fromEntries(goalStats.map((t) => [t, -need[t]]));
    const picks = Object.fromEntries(kinds.map((k) => [k, []]));
    const free = Object.fromEntries(kinds.map((k) => [k, L.reduce((s, x) => s + (x.free[k] || 0), 0)]));
    const take = (m) => {
      picks[m.kind].push(m);
      free[m.kind]--;
      for (const t of goalStats) total[t] += m.stats[t] || 0;
    };
    if (res) cand.forEach((m, j) => { for (let q = 0; q < res.x[j]; q++) take(m); });
    const left = {};
    for (const t of targets) if (total[t] < -1e-6) left[t] = -total[t];

    // 남은 칸: 아직 상한에 못 미친 목표를 더 올리는 재료로 채운다(마지막 하나의 넘침만 허용). 목표가 모두 찼으면 비운다.
    // 즐겨찾기 → 일반 순, 그 안에서 상한 대비 많이 올리는 것. 어떤 목표도 필요량 밑으로 내리지 않는 재료만, 즐겨찾기 아닌 캐시는 넣지 않는다
    const gain = (m) => goalStats.reduce((s, t) => s + Math.max(0, m.stats[t] || 0) / (cap[t] || Math.max(1, Math.abs(need[t]))), 0);
    const room = (m) => goalStats.reduce((s, t) => s + Math.min(Math.max(0, m.stats[t] || 0), Math.max(0, -total[t]))
      / (cap[t] || Math.max(1, Math.abs(need[t]))), 0);
    for (const k of kinds) {
      for (;;) {
        if (!(free[k] > 0)) break;
        let best = null;
        for (const m of all) {
          if (m.kind !== k || m.tier === 2 || room(m) <= EPS) continue;
          if (goalStats.some((t) => (m.stats[t] || 0) < 0 && total[t] + m.stats[t] < Math.min(0, total[t]) - 1e-6)) continue;
          if (!best || m.tier < best.tier || (m.tier === best.tier && (room(m) > room(best) + EPS
              || (Math.abs(room(m) - room(best)) <= EPS && (loss(m) > loss(best) || (loss(m) === loss(best) && m.order < best.order)))))) best = m;
        }
        if (!best) break;
        take(best);
      }
    }

    // 줄 배치: 캐시가 필요한 줄에 캐시 재료를 하나씩 먼저 넣고, 나머지는 칸마다 order 순으로 앞줄부터
    for (const k of kinds) picks[k].sort((a, b) => a.order - b.order);
    const slots = L.map(() => Object.fromEntries(kinds.map((k) => [k, []])));
    let cashRows = 0, cashShort = 0;
    L.forEach((row, i) => {
      if (!needsCash(row, i)) return;
      cashRows++;
      // 목표에 가장 도움 되는 캐시(즐겨찾기 먼저)를 그 줄의 빈 칸에
      let pick = null;
      for (const k of kinds) {
        if (!(row.free[k] > 0)) continue;
        for (const m of picks[k]) if (m.cash && (!pick || m.tier < pick.tier || (m.tier === pick.tier && gain(m) > gain(pick)))) pick = m;
      }
      if (!pick) { cashShort++; return; }
      picks[pick.kind].splice(picks[pick.kind].indexOf(pick), 1);
      slots[i][pick.kind].push(pick.id);
      row.free[pick.kind]--;
    });
    L.forEach((row, i) => {
      for (const k of kinds) while (row.free[k] > 0 && picks[k].length) { slots[i][k].push(picks[k].shift().id); row.free[k]--; }
    });
    return {rows: r, slots, left, unreachable, cashRows, cashShort};
  }

  // 화면은 무엇이 바뀌든 다시 부르므로, 입력이 같으면 앞 결과를 그대로 돌려준다(돌려준 값은 화면이 고치므로 복사본)
  let last = null;
  function cached(args) {
    const key = JSON.stringify(args);
    if (!last || last.key !== key) last = {key, out: JSON.stringify(recommend(args))};
    return JSON.parse(last.out);
  }

  root.shipEnhRecommend = cached;
  if (typeof module !== "undefined") module.exports = cached;
})(typeof window !== "undefined" ? window : globalThis);
