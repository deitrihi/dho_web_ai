// 할 일 계획의 완료 상태 — 캐릭터 완료 기록(서버)과 계획 안의 체크를 합쳐 단계의 완료를 정하고, 체크를 기록에 반영한다(plan.js, plan_route.js가 같이 쓴다)
//
// - 퀘스트·발견물처럼 캐릭터 완료 기록이 있는 단계(record)는 기록이 기준이다. 나머지 단계는 계획의 char_done에 둔다.
// - 완료한 단계의 선행은 완료로 본다. 이때 기록에는 직접 체크한 단계와 그때 안 끝난 선행만 남긴다.
// - 도시 단계에 적은 할 일(todos)은 그 도시의 선행처럼 다룬다. 모두 체크하면 도시도 완료, 도시를 해제하면 모두 해제한다.
// - 캐릭터를 고르지 않았으면 예전처럼 계획에 체크 하나(done)만 둔다.
function createPlanDone(opts) {
  // opts: {data, post(add, remove, steps) → Promise<records>, onChange(), onError(message)}
  const arr = (v) => (Array.isArray(v) ? v : []);
  const data = opts.data;
  const base = new Set(arr(data.done));
  const local = new Map(Object.entries(data.char_done || {}).map(([id, keys]) => [Number(id), new Set(arr(keys))]));
  let characters = arr(data.characters);
  characters.forEach((id) => { if (!local.has(id)) local.set(id, new Set()); });
  let steps = new Map();       // 키 → {deps, record, todos}
  let dependents = new Map();
  let records = {};            // 캐릭터 id → {단계 키: 함께 완료로 만든 출처 [[키, 이름], …]}
  let confirmed = {};          // 서버가 마지막으로 알려 준 records
  let effective = new Map();   // 캐릭터 id → 완료한 단계(선행 포함)
  let queue = Promise.resolve();
  let seq = 0;
  let sending = 0;

  function walk(starts, next, enter) {
    const seen = new Set();
    const stack = [...starts];
    while (stack.length) {
      const k = stack.pop();
      if (seen.has(k) || (enter && !enter(k))) continue;
      seen.add(k);
      stack.push(...(next(k) || []));
    }
    return seen;
  }
  const depsOf = (k) => (steps.has(k) ? steps.get(k).deps : []);
  const isRecord = (k) => steps.has(k) && steps.get(k).record;
  const todosOf = (k) => (steps.has(k) && steps.get(k).todos) || [];
  // 할 일 k를 체크하면(keys) 그 도시의 할 일이 모두 끝나는지 — 끝나면 도시 키를 함께 돌려준다
  function withOwner(k, keys, has) {
    const owner = (dependents.get(k) || []).find((x) => todosOf(x).includes(k));
    return owner && todosOf(owner).every((x) => has.has(x) || keys.has(x)) ? [...keys, owner] : [...keys];
  }
  const recordOf = (id) => records[id] || (records[id] = {});

  function link() {
    dependents = new Map();
    for (const [k, s] of steps) s.deps.forEach((d) => dependents.set(d, [...(dependents.get(d) || []), k]));
  }

  function refresh() {
    effective = new Map([...local.keys()].map((id) => [id, walk([...local.get(id), ...Object.keys(recordOf(id))], depsOf)]));
  }

  function send(add, remove) {
    const n = ++seq;
    sending++;
    queue = queue.then(async () => {
      try {
        confirmed = await opts.post(add, remove, [...steps.keys()]);
        // 기록에 남은 체크는 계획에 두지 않는다
        for (const [id, keys] of Object.entries(add)) keys.forEach((k) => local.get(Number(id))?.delete(k));
      } catch (e) {
        opts.onError(`완료 기록을 저장하지 못했습니다(${e.message}).`);
      }
      sending--;
      if (n !== seq) return;  // 뒤에 누른 것이 있으면 그 결과까지 기다린다
      records = structuredClone(confirmed);
      refresh();
      opts.onChange();
    });
  }

  // 기록이 있는 단계인데 계획에만 남은 체크(기록에 반영하기 전에 저장한 계획, 이어받은 체크)를 기록으로 옮긴다
  function pushLocal() {
    const add = {};
    for (const [id, set] of local) {
      const keys = [...set].filter((k) => isRecord(k) && !recordOf(id)[k]);
      set.forEach((k) => { if (isRecord(k) && recordOf(id)[k]) set.delete(k); });
      if (keys.length) add[id] = keys;
    }
    if (Object.keys(add).length) send(add, {});
  }

  return {
    get characters() { return characters; },
    has: (id, k) => !!effective.get(id)?.has(k),
    isDone: (k) => (characters.length ? characters.every((id) => effective.get(id)?.has(k)) : base.has(k)),
    busy: () => sending > 0,
    settled: () => queue,

    // 단계를 다시 계산했을 때 — list: [{key, deps, record}], recs: 서버의 완료 기록
    setSteps(list, recs) {
      steps = new Map();
      list.forEach((s) => {
        const todos = s.todos || [];
        steps.set(s.key, {deps: [...s.deps, ...todos], record: s.record, todos});
        todos.forEach((x) => steps.set(x, {deps: [], record: false}));
      });
      link();
      confirmed = recs || {};
      records = structuredClone(confirmed);
      refresh();
      pushLocal();
    },

    // 도시의 할 일을 더하거나 뺐을 때 — 남은 할 일이 모두 끝났으면 도시도 완료, 아니면 미완료. 할 일이 없어지면 도시는 그대로
    setTodos(k, todos) {
      const s = steps.get(k);
      s.todos.forEach((x) => steps.delete(x));
      s.deps = [...s.deps.filter((d) => !s.todos.includes(d)), ...todos];
      s.todos = todos;
      todos.forEach((x) => steps.set(x, {deps: [], record: false}));
      link();
      if (todos.length) {
        [base, ...local.values()].forEach((set) => (todos.every((x) => set.has(x)) ? set.add(k) : set.delete(k)));
      }
      refresh();
    },

    // 캐릭터를 처음 고르기 전에 한 체크 중 이 캐릭터의 기록에 없는 것(이어받을 수 있는 체크)
    inheritable(id) {
      if (local.size) return [];
      const has = walk(Object.keys(recordOf(id)), depsOf);
      return [...base].filter((k) => !has.has(k));
    },
    setCharacters(ids, inherit) {
      if (characters.length && !ids.length) {  // 모두 빼면 마지막에 보던 완료를 계획의 체크로 남긴다
        const [first, ...rest] = characters.map((id) => effective.get(id));
        base.clear();
        first.forEach((k) => { if (rest.every((s) => s.has(k))) base.add(k); });
      }
      ids.forEach((id) => { if (!local.has(id)) local.set(id, new Set(inherit || [])); });
      characters = ids;
      refresh();
      pushLocal();
    },
    dropCharacters(keep) {
      for (const id of [...local.keys()]) if (!keep.has(id)) local.delete(id);
      characters = characters.filter((id) => keep.has(id));
    },

    // 체크하면 안 끝난 선행도 완료, 해제하면 그 단계에 기대는 뒤 단계(도시면 그 할 일도)도 해제. 막히면 이유를 돌려준다
    toggle(k, on) {
      if (!characters.length) {
        if (on) withOwner(k, walk([k], depsOf), base).forEach((x) => base.add(x));
        else walk([k, ...todosOf(k)], (x) => dependents.get(x)).forEach((x) => base.delete(x));
        return null;
      }
      const add = {};
      const remove = {};
      if (on) {
        characters.forEach((id) => {
          const has = effective.get(id);
          const keys = withOwner(k, walk([k], depsOf, (x) => !has.has(x)), has);
          keys.filter((x) => !isRecord(x)).forEach((x) => local.get(id).add(x));
          const recs = keys.filter(isRecord);
          recs.forEach((x) => { recordOf(id)[x] = []; });
          if (recs.length) add[id] = recs;
        });
      } else {
        const gone = walk([k, ...todosOf(k)], (x) => dependents.get(x));
        // 다른 항목을 완료해서 함께 완료된 단계는 여기서 못 푼다(완료 팝업과 같은 규칙)
        for (const id of characters) {
          for (const x of gone) {
            const src = (recordOf(id)[x] || []).find(([key]) => !gone.has(key));
            if (src) return {step: x, source: src[1], character: id};
          }
        }
        characters.forEach((id) => {
          const recs = [...gone].filter((x) => recordOf(id)[x]);
          gone.forEach((x) => { local.get(id).delete(x); delete recordOf(id)[x]; });
          if (recs.length) remove[id] = recs;
        });
      }
      refresh();
      if (Object.keys(add).length || Object.keys(remove).length) send(add, remove);
      return null;
    },
    anyDone: () => (characters.length ? characters.some((id) => effective.get(id).size) : base.size > 0),
    clear() {
      if (!characters.length) { base.clear(); return; }
      const remove = {};
      characters.forEach((id) => {
        const recs = Object.keys(recordOf(id));
        if (recs.length) remove[id] = recs;
        local.get(id).clear();
        records[id] = {};
      });
      refresh();
      if (Object.keys(remove).length) send({}, remove);
    },

    // 계획에 저장할 값 — order: 지금 계획에 있는 단계 키
    dump(order) {
      return {
        characters,
        done: order.filter((k) => this.isDone(k)),
        char_done: Object.fromEntries([...local].map(([id, set]) => [id, order.filter((k) => set.has(k))])),  // 기록이 없는 단계만
      };
    },
  };
}
if (typeof module !== "undefined") module.exports = {createPlanDone};
