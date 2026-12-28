// 할 일 계획 화면(plan-todo-plan.md) — 담은 목표·직접 쓴 할 일·순서·완료를 들고 단계 목록과 요약을 그린다.
// 단계 계산은 서버(/plan/compute), 순서·체크·수량은 여기서. 내 계획은 바뀔 때마다 저장하고, 새 계획은 localStorage 초안에 둔다.
(() => {
  "use strict";
  const cfgEl = document.getElementById("plan-config");
  if (!cfgEl) return;
  const cfg = JSON.parse(cfgEl.textContent);
  const DRAFT_KEY = "dho-plan-draft";
  const HIDE_KEY = "dho-plan-hide-done";
  const NO_AMOUNT = new Set(["quest", "discovery", "treasureMap", "job", "pet", "city"]);  // 수량을 넣지 않는 종류
  const editable = !cfg.readonly;
  const isNew = cfg.id === null && !cfg.day;  // 브라우저 초안에 두는 새 계획. 오늘의 할일(cfg.day)은 바로 서버에 저장한다
  const $ = (sel) => document.querySelector(sel);
  // 받침에 맞는 조사(은/는, 을/를) — 한글이 아니면 둘 다 적는다
  function josa(word, withFinal, without) {
    const c = word.replace(/[’)]+$/, "").slice(-1).charCodeAt(0) - 0xac00;
    if (c < 0 || c > 11171) return `${word}${withFinal}(${without})`;
    return word + (c % 28 ? withFinal : without);
  }

  const list = $("[data-plan-steps]");
  const live = $("[data-plan-live]");
  const statusEl = $("[data-plan-status]");
  const blockedEl = $("[data-plan-blocked]");
  const hideEl = $("[data-plan-hide]");
  const titleEl = $("[data-plan-title]");
  const routeForm = $("[data-plan-route]");
  const publicEl = $("[data-plan-public]");

  // ── 상태 ──
  function loadDraft() {
    try { return JSON.parse(localStorage.getItem(DRAFT_KEY) || "null"); } catch (e) { return null; }
  }
  // '새 계획'(?new=1)은 빈 화면으로 시작한다. 작성하던 초안은 무언가 바꿀 때 새 내용으로 덮는다(그전에는 목록에서 이어 쓸 수 있다)
  const params = new URLSearchParams(location.search);
  const data = cfg.data || (isNew && !params.has("new") ? loadDraft() : null) || {};
  const arr = (v) => (Array.isArray(v) ? v : []);
  const state = {
    targets: arr(data.targets).filter((t) => t && typeof t.key === "string"),
    picks: data.picks && typeof data.picks === "object" ? data.picks : {},
    manual: arr(data.manual).filter((m) => m && m.id && typeof m.text === "string"),
    order: arr(data.order),
    // 도시 단계에 적은 할 일 {도시 키: [{id, text}]}
    todos: Object.fromEntries(Object.entries(data.todos || {}).map(([k, v]) => [k, arr(v).filter((t) => t && t.id && typeof t.text === "string")])),
    routeDone: arr(data.route_done),  // 한눈에 보기에서 체크한 행동(plan_route.js)
  };
  if (isNew && titleEl && !titleEl.value && data.title) titleEl.value = data.title;
  let steps = cfg.steps ? cfg.steps.steps : [];
  let records = cfg.steps ? cfg.steps.records : {};
  let truncated = cfg.steps ? cfg.steps.truncated : false;
  let byKey = new Map();
  let dependents = new Map();

  function indexSteps() {
    byKey = new Map(steps.map((s) => [s.key, s]));
    dependents = new Map();
    steps.forEach((s) => s.deps.forEach((d) => {
      if (!dependents.has(d)) dependents.set(d, []);
      dependents.get(d).push(s.key);
    }));
  }
  const manualKey = (m) => "m:" + m.id;
  const todoKey = (t) => "t:" + t.id;
  const todosOf = (k) => state.todos[k] || [];
  const newId = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  const manualBy = () => new Map(state.manual.map((m) => [manualKey(m), m]));
  const depsOf = (k) => (byKey.has(k) ? byKey.get(k).deps : []);
  const targetBy = () => new Map(state.targets.map((t) => [t.key, t]));
  function nameOf(k) {
    if (byKey.has(k)) return byKey.get(k).name;
    const m = manualBy().get(k);
    return m ? m.text : k;
  }
  function amountOf(k) {
    const s = byKey.get(k);
    const t = targetBy().get(k);
    return ((s && s.prep) || 0) + ((t && t.amount) || 0);
  }

  // 저장한 순서를 먼저 따르고, 새로 생긴 단계는 서버 순서로 뒤에 붙인다. 어느 단계든 선행이 아직 없으면 바로 앞으로 끌어온다.
  function arrange() {
    const present = new Set([...steps.map((s) => s.key), ...state.manual.map(manualKey)]);
    const seq = [...state.order.filter((k) => present.has(k)), ...steps.map((s) => s.key), ...state.manual.map(manualKey)];
    const placed = new Set();
    const out = [];
    const place = (k) => {
      if (placed.has(k) || !present.has(k)) return;
      placed.add(k);
      depsOf(k).forEach(place);
      out.push(k);
    };
    seq.forEach(place);
    state.order = out;
  }

  // ── 저장 ──
  function planData() {
    return {
      v: 1,
      targets: state.targets.map((t) => {
        const o = {key: t.key, name: t.name};
        if (t.amount) o.amount = t.amount;
        if (t.with_prereq === false) o.with_prereq = false;
        return o;
      }),
      picks: state.picks,
      manual: state.manual,
      order: state.order,
      todos: Object.fromEntries(state.targets.filter((t) => todosOf(t.key).length).map((t) => [t.key, todosOf(t.key)])),
      ...done.dump(state.order.flatMap((k) => [k, ...todosOf(k).map(todoKey)])),
      // 완료한 단계의 행동은 따로 남기지 않는다. 단계를 해제하면 행동도 처음부터
      route_done: state.routeDone.filter((c) => !done.isDone(c.replace(/#\d+$/, ""))),
    };
  }
  function setStatus(text, tone) {
    if (!statusEl) return;
    statusEl.textContent = text;
    statusEl.className = "small " + (tone || "text-body-secondary");
  }
  async function post(url, body, opts) {
    const res = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body), ...opts});
    if (!res.ok) throw new Error(res.status);
    return res.json();
  }
  function saveBody(id) {
    return {id, title: titleEl ? titleEl.value : "", is_public: !!(publicEl && publicEl.checked), data: planData(),
      ...(cfg.day ? {plan_date: cfg.day} : {})};
  }
  // 캐릭터 완료 기록에 반영하고 새 기록을 받는다. 기록이 바뀌면 완료한 단계도 바뀌므로 계획을 다시 저장한다
  const done = createPlanDone({
    data,
    post: async (add, remove, keys) => (await post(cfg.urls.records, {steps: keys, add, remove}, {keepalive: true})).records,
    onChange: () => { render(); changed(); },
    onError: (text) => { blockedEl.textContent = text; blockedEl.hidden = false; },
  });
  function dropParam(name) {
    params.delete(name);
    history.replaceState(null, "", location.pathname + (params.toString() ? "?" + params : ""));
  }
  let saveTimer = null;
  let creating = null;
  async function save(opts) {
    while (creating) await creating.catch(() => {});  // 처음 저장이 끝나야 id를 안다(두 번 만들지 않게)
    if (cfg.id !== null) return post(cfg.urls.save, saveBody(cfg.id), opts);
    creating = post(cfg.urls.save, saveBody(null), opts);
    try {
      created((await creating).id);
    } finally {
      creating = null;
    }
  }
  // 오늘의 할일의 새 타이틀이 저장됐다 — 쓰던 화면 그대로 저장한 타이틀로 바꾼다
  function created(id) {
    cfg.id = id;
    const url = `${cfg.urls.today}?date=${cfg.day}&id=${id}`;
    history.replaceState(null, "", url);
    routeForm.elements.id.value = id;
    const actions = $("[data-plan-actions]");
    actions.querySelectorAll("form").forEach((f) => { f.action = f.getAttribute("action").replace("/0/", `/${id}/`); });
    actions.hidden = false;
    $("[data-plan-save]").hidden = true;
    $("[data-plan-new-help]").textContent = "바꾸면 바로 저장됩니다.";
    const more = $("[data-today-more]");
    if (more) more.hidden = false;
    const tab = $(".nav-link[aria-current=page][data-plan-leave]");  // 위쪽의 '새 타이틀' 앞에 지금 타이틀을 넣는다
    if (tab) {
      tab.classList.remove("active");
      tab.removeAttribute("aria-current");
      const a = link(url, "", "nav-link py-1 active");
      a.setAttribute("aria-current", "page");
      a.dataset.todayCurrent = "";
      const name = el("span", "text-break");
      name.dataset.todayName = "";
      const count = el("span", "small");
      count.dataset.todayCount = "";
      a.append(name, " ", count);
      const li = el("li", "nav-item");
      li.append(a);
      tab.parentElement.before(li);
      renderToday();
    }
  }
  function renderToday() {
    const tab = $("[data-today-current]");
    if (!tab) return;
    tab.querySelector("[data-today-name]").textContent = titleEl.value.trim() || "할일";
    tab.querySelector("[data-today-count]").textContent = `${state.order.filter((k) => done.isDone(k)).length}/${state.order.length}`;
  }
  function changed() {
    if (!editable) return;
    if (isNew) {
      if (params.has("new")) dropParam("new");  // 이제부터 새로고침하면 지금 쓰는 초안이 나온다
      try { localStorage.setItem(DRAFT_KEY, JSON.stringify({...planData(), title: titleEl ? titleEl.value : ""})); } catch (e) {}
      return;
    }
    if (cfg.id === null && !creating && !state.order.length) return;  // 오늘의 할일의 새 타이틀은 할일이 생기면 저장한다
    clearTimeout(saveTimer);
    setStatus("저장 중…");
    saveTimer = setTimeout(async () => {
      saveTimer = null;
      try {
        await save();
        setStatus("저장했습니다.", "text-success");
      } catch (e) {
        setStatus(`저장하지 못했습니다(${e.message}).`, "text-danger");
      }
    }, 800);
  }
  $("[data-plan-save]")?.addEventListener("click", async () => {
    setStatus("저장 중…");
    try {
      if (cfg.day) {
        clearTimeout(saveTimer);
        saveTimer = null;
        await save();
        setStatus("저장했습니다.", "text-success");
        return;
      }
      const out = await post(cfg.urls.save, saveBody(null));
      try { localStorage.removeItem(DRAFT_KEY); } catch (e) {}
      location.href = out.url;  // 저장한 계획 주소로 옮겨 이후 바뀐 내용이 같은 계획에 저장되게 한다
    } catch (e) {
      setStatus(`저장하지 못했습니다(${e.message}).`, "text-danger");
    }
  });
  // 아직 저장하지 않은 변경을 화면을 떠나기 전에 보낸다
  function flush() {
    if (!saveTimer) return Promise.resolve();
    clearTimeout(saveTimer);
    saveTimer = null;
    return save({keepalive: true}).catch(() => {});
  }
  window.addEventListener("pagehide", flush);
  // 오늘의 할일의 다른 타이틀 — 완료 수가 맞게 저장한 뒤 옮긴다
  document.querySelectorAll("[data-plan-leave]").forEach((a) => a.addEventListener("click", (e) => {
    if ((!saveTimer && !creating && !done.busy()) || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    done.settled().then(flush).then(() => creating?.catch(() => {})).then(() => { location.href = a.href; });
  }));
  titleEl?.addEventListener("input", changed);
  publicEl?.addEventListener("change", changed);
  if (cfg.day) {
    titleEl.addEventListener("input", renderToday);
    titleEl.addEventListener("keydown", (e) => {  // 타이틀을 쓰고 Enter를 누르면 바로 할일을 쓴다
      if (e.key !== "Enter" || e.isComposing) return;
      e.preventDefault();
      $("#plan-manual").focus();
    });
    $("[data-plan-move]").addEventListener("click", async () => {
      const dateEl = $("[data-plan-date]");
      if (!dateEl.value || !dateEl.reportValidity()) return;
      await done.settled();
      clearTimeout(saveTimer);
      saveTimer = null;
      try {
        await post(cfg.urls.save, {...saveBody(cfg.id), plan_date: dateEl.value});
        location.href = `${cfg.urls.today}?date=${dateEl.value}&id=${cfg.id}`;
      } catch (e) {
        setStatus(`옮기지 못했습니다(${e.message}).`, "text-danger");
      }
    });
  }

  // 한눈에 보기·지도 보기 — 화면에 있는 그대로(저장 전 초안 포함) 보낸다
  routeForm.addEventListener("submit", (e) => {
    if (done.busy()) {  // 완료 기록을 저장한 뒤에 연다(한눈에 보기가 기록을 다시 읽는다)
      e.preventDefault();
      const button = e.submitter;
      done.settled().then(() => routeForm.requestSubmit(button));
      return;
    }
    if (cfg.day && cfg.id === null) {  // 새 타이틀은 저장해서 id가 생긴 뒤에 연다
      e.preventDefault();
      const button = e.submitter;
      save().then(() => routeForm.requestSubmit(button), (err) => setStatus(`저장하지 못했습니다(${err.message}).`, "text-danger"));
      return;
    }
    flush();
    routeForm.elements.data.value = JSON.stringify(planData());
    if (titleEl) routeForm.elements.title.value = titleEl.value;
  });

  // ── 계산 ──
  let computeSeq = 0;
  async function compute() {
    const seq = ++computeSeq;
    if (!state.targets.length) {
      steps = [];
      records = {};
      truncated = false;
      afterCompute();
      return;
    }
    setStatus("계산 중…");
    try {
      const out = await post(cfg.urls.compute, {
        targets: state.targets.map((t) => ({key: t.key, with_prereq: t.with_prereq !== false})), picks: state.picks,
      });
      if (seq !== computeSeq) return;
      steps = out.steps;
      records = out.records;
      truncated = out.truncated;
      setStatus("");
      afterCompute();
      changed();
    } catch (e) {
      if (seq === computeSeq) setStatus(`단계를 계산하지 못했습니다(${e.message}).`, "text-danger");
    }
  }
  function afterCompute() {
    indexSteps();
    state.targets.forEach((t) => { if (byKey.has(t.key)) t.name = byKey.get(t.key).name; });
    items.clear();
    list.textContent = "";
    arrange();
    done.setSteps(steps.map((s) => ({...s, todos: todosOf(s.key).map(todoKey)})), records);
    renderTargets();
    render();
  }

  // ── 단계 목록 ──
  const items = new Map();  // 키 → li(옮겨도 같은 노드를 쓴다 — 누른 버튼의 초점이 남게)
  let uid = 0;
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function link(href, text, cls) {
    const a = el("a", cls, text);
    a.href = href;
    return a;
  }
  function detailLine(parent, label, nodes) {
    const d = el("div");
    if (label) d.append(label + " ");
    nodes.forEach((n, i) => { if (i) d.append(", "); d.append(n); });
    parent.append(d);
  }

  function buildItem(k) {
    const s = byKey.get(k);
    const m = s ? null : manualBy().get(k);
    const li = el("li", "list-group-item goal-step plan-step");
    li.dataset.key = k;
    const row = el("div", "d-flex gap-2 align-items-start");
    const id = "plan-check-" + (++uid);
    const box = el("input", "form-check-input mt-1 flex-shrink-0");
    box.type = "checkbox";
    box.id = id;
    box.setAttribute("autocomplete", "off");  // 뒤로 왔을 때 브라우저가 예전 체크 모양을 되살리지 않게
    box.setAttribute("aria-label", nameOf(k) + " 완료");
    box.addEventListener("change", () => toggle(k, box.checked));
    const body = el("div", "flex-grow-1 min-w-0");
    const label = el("label", "d-flex flex-wrap align-items-center gap-1");
    label.htmlFor = id;
    label.append(el("span", "text-body-secondary plan-no"));
    label.append(el("span", "badge goal-kind goal-kind-" + (s ? s.category || "acq" : "manual"), s ? s.kind : "할 일"));
    if (s && s.url) label.append(link(s.url, s.name, "fw-semibold"));
    else label.append(el("span", "fw-semibold", s ? s.name : m.text));
    if (s && s.target) label.append(el("span", "badge text-bg-primary", "목표"));
    const next = el("span", "badge text-bg-success plan-next", "다음");
    next.hidden = true;
    label.append(next);
    label.append(el("span", "text-body-secondary plan-amount"));
    if (s && s.guide_url) label.append(link(s.guide_url, "공략", "btn btn-sm btn-outline-primary py-0 ms-1"));
    if (s && s.produce_url) label.append(link(s.produce_url, "생산 계획", "btn btn-sm btn-outline-primary py-0 ms-1 plan-produce"));
    body.append(label);

    if (s) {
      const det = el("div", "small text-body-secondary goal-detail");
      if (s.places.length) detailLine(det, "의뢰 장소", s.places);
      if (s.skills.length) {
        detailLine(det, "필요 스킬", s.skills.map((sk) => {
          const t = sk.name + (sk.level ? " " + sk.level : "");
          return sk.url ? link(sk.url, t) : t;
        }));
      }
      s.conds.forEach((c) => det.append(el("div", null, c.kind + " " + c.text)));
      if (s.prepare.length) detailLine(det, "준비 아이템", s.prepare);
      if (s.makes) det.append(el("div", null, s.makes.name + " 만들기 — 재료 구입 동선은 '생산 계획'에서"));
      if (s.note) det.append(el("div", null, s.note));
      if (s.links.length) detailLine(det, null, s.links.map((l) => (l.url ? link(l.url, l.name) : l.name)));
      if (s.missing) det.append(el("div", "text-warning-emphasis", "정제 데이터가 없어 선행을 따라가지 못했습니다"));
      if (s.dep_names.length) detailLine(det, "선행:", s.dep_names);
      if (s.options.length > 1) {
        if (editable) {
          // 하나만 하면 되는 방법 고르기 — 바꾸면 다시 계산한다
          const wrap = el("div", "d-flex flex-wrap align-items-center gap-2 mt-1");
          const sid = "plan-pick-" + uid;
          const lab = el("label", null, `다른 방법 ${s.options.length - 1}개 — 하나만 하면 됩니다`);
          lab.htmlFor = sid;
          const sel = el("select", "form-select form-select-sm w-auto");
          sel.id = sid;
          s.options.forEach((o) => {
            const opt = el("option", null, `${o.name} (${o.kind})`);
            opt.value = o.key;
            opt.selected = o.key === s.chosen;
            sel.append(opt);
          });
          sel.addEventListener("change", () => { state.picks[k] = sel.value; compute(); });
          wrap.append(lab, sel);
          det.append(wrap);
        } else {
          const chosen = s.options.find((o) => o.key === s.chosen);
          if (chosen) det.append(el("div", null, `고른 방법 ${chosen.name} (다른 방법 ${s.options.length - 1}개)`));
        }
      }
      body.append(det);
      if (s.category === "city") body.append(buildTodos(k));
    }
    row.append(box, body);

    if (editable) {
      const tools = el("div", "d-flex gap-1 flex-shrink-0 align-items-center");
      const handle = el("span", "plan-handle", "⠿");
      handle.setAttribute("aria-hidden", "true");  // 키보드는 옆의 ▲▼ 버튼으로 옮긴다
      handle.title = "끌어서 옮기기";
      handle.addEventListener("pointerdown", (e) => startDrag(e, li));
      const up = el("button", "btn btn-sm btn-outline-secondary py-0 plan-up", "▲");
      up.type = "button";
      up.setAttribute("aria-label", nameOf(k) + " 위로");
      up.addEventListener("click", () => step(k, -1, up));
      const down = el("button", "btn btn-sm btn-outline-secondary py-0 plan-down", "▼");
      down.type = "button";
      down.setAttribute("aria-label", nameOf(k) + " 아래로");
      down.addEventListener("click", () => step(k, 1, down));
      tools.append(handle, up, down);
      if (m) {
        const rm = el("button", "btn btn-sm btn-outline-danger py-0", "✕");
        rm.type = "button";
        rm.setAttribute("aria-label", m.text + " 빼기");
        rm.addEventListener("click", () => removeManual(m.id));
        tools.append(rm);
      }
      row.append(tools);
    }
    li.append(row);
    return li;
  }

  // 도시에서 할 일 — 체크박스 목록과 더하는 칸
  function buildTodos(k) {
    const wrap = el("div", "plan-todos mt-1");
    const ul = el("ul", "list-unstyled mb-0");
    ul.setAttribute("aria-label", nameOf(k) + "에서 할 일");
    wrap.append(ul);
    let input = null;
    const addRow = (t) => {
      const key = todoKey(t);
      const li = el("li", "d-flex gap-2 align-items-start py-1");
      li.dataset.todo = key;
      const cb = el("input", "form-check-input flex-shrink-0");
      cb.type = "checkbox";
      cb.id = "plan-todo-" + (++uid);
      cb.setAttribute("autocomplete", "off");
      cb.addEventListener("change", () => toggle(key, cb.checked));
      const lab = el("label", "flex-grow-1 min-w-0 text-break", t.text);
      lab.htmlFor = cb.id;
      li.append(cb, lab);
      if (editable) {
        const rm = el("button", "btn btn-sm btn-outline-danger py-0 flex-shrink-0", "✕");
        rm.type = "button";
        rm.setAttribute("aria-label", t.text + " 빼기");
        rm.addEventListener("click", () => {
          li.remove();
          setTodos(todosOf(k).filter((x) => x !== t));
          input.focus();
        });
        li.append(rm);
      }
      ul.append(li);
    };
    const setTodos = (todos) => {
      state.todos[k] = todos;
      done.setTodos(k, todos.map(todoKey));
      render();
      changed();
    };
    todosOf(k).forEach(addRow);
    if (editable) {
      const form = el("form", "d-flex gap-2 mt-1");
      input = el("input", "form-control form-control-sm");
      input.type = "text";
      input.maxLength = 200;
      input.placeholder = "이 도시에서 할 일 (예: 교역품 매각)";
      input.autocomplete = "off";
      input.setAttribute("aria-label", nameOf(k) + "에서 할 일");
      const add = el("button", "btn btn-sm btn-secondary text-nowrap", "추가");
      add.type = "submit";
      form.append(input, add);
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        const text = input.value.trim();
        if (!text) return;
        const t = {id: newId(), text};
        addRow(t);
        input.value = "";
        setTodos([...todosOf(k), t]);
        announce(`${nameOf(k)}에 할 일 ${josa(`‘${text}’`, "을", "를")} 더했습니다.`);
      });
      wrap.append(form);
    }
    return wrap;
  }

  function placeNode(node, ref, parent = list) {
    // moveBefore는 이미 문서에 붙은 노드만 옮길 수 있어, 새로 만든 노드는 insertBefore로 넣는다
    if ("moveBefore" in Element.prototype && node.isConnected) parent.moveBefore(node, ref);
    else parent.insertBefore(node, ref);
  }

  function render() {
    const hide = hideEl && hideEl.checked;
    for (const [k, li] of items) if (!state.order.includes(k)) { li.remove(); items.delete(k); }
    let prev = null;
    state.order.forEach((k, i) => {
      let li = items.get(k);
      if (!li) { li = buildItem(k); items.set(k, li); }
      const want = prev ? prev.nextSibling : list.firstChild;
      if (want !== li) placeNode(li, want);
      prev = li;
      const isDone = done.isDone(k);
      const ready = !isDone && depsOf(k).every((d) => done.isDone(d));
      li.id = "plan-step-" + (i + 1);
      li.querySelector(".plan-no").textContent = (i + 1) + ".";
      li.querySelector("input[type=checkbox]").checked = isDone;
      li.classList.toggle("goal-done", isDone);
      li.classList.toggle("goal-ready", ready);
      li.hidden = isDone && hide;
      li.querySelector(".plan-next").hidden = !ready;
      li.querySelectorAll("[data-todo]").forEach((x) => {
        const on = done.isDone(x.dataset.todo);
        x.querySelector("input").checked = on;
        x.classList.toggle("plan-todo-done", on);
      });
      const amount = amountOf(k);
      li.querySelector(".plan-amount").textContent = amount ? "× " + amount.toLocaleString() : "";
      const s = byKey.get(k);
      const prod = li.querySelector(".plan-produce");
      if (prod && s.makes) {
        const u = new URL(s.produce_url, location.href);
        u.searchParams.set("count", amountOf(s.makes.key) || 1);
        prod.href = u.pathname + u.search;
      }
    });
    if (editable) {
      const visible = state.order.filter((k) => !items.get(k).hidden);
      state.order.forEach((k) => {
        const li = items.get(k);
        li.querySelector(".plan-up").disabled = visible[0] === k;
        li.querySelector(".plan-down").disabled = visible[visible.length - 1] === k;
      });
    }
    $("[data-plan-empty]").hidden = state.order.length > 0;
    routeForm.hidden = state.order.length === 0;
    $("[data-plan-truncated]").hidden = !truncated;
    renderSummary();
    renderToday();
  }

  function fill(target, nodes, empty, cols) {
    target.textContent = "";
    if (!nodes.length) {
      if (cols) {
        const tr = el("tr");
        const td = el("td", "text-body-secondary", empty);
        td.colSpan = cols;
        tr.append(td);
        target.append(tr);
      } else {
        target.append(el("li", "text-body-secondary", empty));
      }
      return;
    }
    target.append(...nodes);
  }

  function renderSummary() {
    const all = state.order;
    document.querySelectorAll("[data-plan-character-progress]").forEach((x) => {
      const id = Number(x.dataset.planCharacterProgress);
      x.textContent = `${all.filter((k) => done.has(id, k)).length} / ${all.length}`;
    });
    const left = all.filter((k) => !done.isDone(k));
    $("[data-plan-left]").textContent = left.length;
    $("[data-plan-total]").textContent = all.length;
    $("[data-plan-bar]").style.width = (all.length ? Math.round((all.length - left.length) * 100 / all.length) : 0) + "%";
    const counts = new Map();
    left.forEach((k) => {
      const kind = byKey.has(k) ? byKey.get(k).kind : "할 일";
      counts.set(kind, (counts.get(kind) || 0) + 1);
    });
    $("[data-plan-counts]").textContent = [...counts].map(([k, v]) => `${k} ${v}`).join(" · ");

    const ready = left.filter((k) => depsOf(k).every((d) => done.isDone(d)));
    fill($("[data-plan-ready]"), ready.slice(0, 10).map((k) => {
      const li = el("li");
      li.append(link("#plan-step-" + (all.indexOf(k) + 1), `${all.indexOf(k) + 1}. ${nameOf(k)}`));
      return li;
    }).concat(ready.length > 10 ? [el("li", "text-body-secondary", `그 밖에 ${ready.length - 10}개`)] : []),
    all.length ? "모두 끝났습니다" : "없음");

    const skills = new Map();
    left.forEach((k) => (byKey.get(k)?.skills || []).forEach((sk) => {
      const cur = skills.get(sk.skill);
      if (!cur || (sk.level || 0) > (cur.level || 0)) skills.set(sk.skill, {...sk, step: nameOf(k)});
    }));
    const rows = [...skills.values()].sort((a, b) => (b.level || 0) - (a.level || 0) || a.name.localeCompare(b.name));
    fill($("[data-plan-skills]"), rows.map((r) => {
      const tr = el("tr");
      const td = el("td");
      td.append(r.url ? link(r.url, r.name) : r.name);
      tr.append(td, el("td", "text-end", r.level ? String(r.level) : "–"), el("td", null, r.step));
      return tr;
    }), "없음", 3);

    const conds = new Map();
    left.forEach((k) => (byKey.get(k)?.conds || []).forEach((c) => {
      const key = c.kind + "\u0000" + c.text;
      if (!conds.has(key)) conds.set(key, {c, steps: []});
      conds.get(key).steps.push(nameOf(k));
    }));
    fill($("[data-plan-conds]"), [...conds.values()].map(({c, steps: names}) => {
      const li = el("li");
      li.append(el("span", "fw-semibold", c.kind), ` ${c.text} `, el("span", "text-body-secondary", `(${names.join(", ")})`));
      return li;
    }), "없음");
  }

  // ── 체크(완료 상태는 plan_done.js) ──
  function toggle(k, on) {
    const why = done.toggle(k, on);
    blockedEl.hidden = !why;
    if (why) {
      const text = `${josa(`‘${nameOf(why.step)}’`, "은", "는")} ‘${why.source}’ 완료 기록으로 함께 완료된 단계라 여기서 해제할 수 없습니다. ‘${why.source}’의 완료를 먼저 해제하세요.`;
      blockedEl.textContent = text;
      announce(text);
      render();
      return;
    }
    render();
    changed();
  }
  $("[data-plan-reset]").addEventListener("click", () => {
    if (!(state.routeDone.length || done.anyDone())
        || !confirm(done.characters.length ? "고른 캐릭터의 체크를 모두 해제할까요? 이 계획에 있는 퀘스트·발견물 등의 캐릭터 완료 기록도 지워집니다."
          : "이 계획의 체크를 모두 해제할까요?")) return;
    done.clear();
    state.routeDone = [];
    render();
    changed();
  });
  if (hideEl) {
    try { hideEl.checked = localStorage.getItem(HIDE_KEY) === "1"; } catch (e) {}
    hideEl.addEventListener("change", () => {
      try { localStorage.setItem(HIDE_KEY, hideEl.checked ? "1" : "0"); } catch (e) {}
      render();
    });
  }

  // ── 함께 진행할 캐릭터 ──
  const charBoxes = [...document.querySelectorAll("[data-plan-character-menu] input")];
  done.dropCharacters(new Set(charBoxes.map((b) => Number(b.value))));  // 지운 캐릭터는 선택과 체크에서 뺀다
  if (charBoxes.length) {
    const pickedItems = [...document.querySelectorAll("[data-plan-character-picked] > li")];  // 드롭다운과 같은 순서
    const showPicked = () => {
      pickedItems.forEach((li, i) => { li.hidden = !charBoxes[i].checked; });
      $("[data-plan-character-count]").textContent = `${done.characters.length} / ${charBoxes.length}`;
    };
    const pick = (inherit) => {
      done.setCharacters(charBoxes.filter((b) => b.checked).map((b) => Number(b.value)), inherit);
      showPicked();
      render();
      changed();
    };
    charBoxes.forEach((b, i) => {
      b.checked = done.characters.includes(Number(b.value));
      b.addEventListener("change", () => {
        // 이 계획에서 처음 고른 캐릭터는 그때까지의 체크를 이어받을 수 있다. 완료 기록에 남으므로 먼저 묻는다
        const keys = b.checked ? done.inheritable(Number(b.value)) : [];
        const name = b.parentElement.querySelector("label").textContent.trim().replace(/\s+/g, " ");
        pick(keys.length && confirm(`지금까지 체크한 단계를 ‘${name}’ 캐릭터가 완료한 것으로 기록할까요?\n취소하면 이 캐릭터의 완료 기록에 있는 단계만 체크됩니다.`) ? keys : []);
      });
      pickedItems[i].querySelector("button").addEventListener("click", () => {
        b.checked = false;
        $("[data-plan-character-toggle]").focus();  // 누른 버튼이 사라지므로 초점을 옮긴다
        pick([]);
      });
    });
    showPicked();
  }

  // ── 순서 옮기기(선행보다 위로, 뒤 단계보다 아래로는 막는다) ──
  let announceTimer = null;
  function announce(text) {
    clearTimeout(announceTimer);
    live.textContent = "";
    announceTimer = setTimeout(() => { live.textContent = text; }, 500);
  }
  function blocked(k, from, to) {
    // 선행의 선행은 사이에 바로 앞 선행이 반드시 있어서 바로 이어진 단계만 보면 된다
    if (to < from) {
      const dep = state.order.slice(to, from).find((x) => depsOf(k).includes(x));
      if (dep) return `${josa(`‘${nameOf(k)}’`, "은", "는")} 선행인 ‘${nameOf(dep)}’보다 위로 옮길 수 없습니다.`;
    } else if (to > from) {
      const after = state.order.slice(from + 1, to + 1).find((x) => depsOf(x).includes(k));
      if (after) return `${josa(`‘${nameOf(k)}’`, "은", "는")} 이 단계가 선행인 ‘${nameOf(after)}’보다 아래로 옮길 수 없습니다.`;
    }
    return null;
  }
  function moveTo(k, to, focusEl) {
    const from = state.order.indexOf(k);
    if (to === from || to < 0 || to >= state.order.length) return false;
    const why = blocked(k, from, to);
    if (why) {
      blockedEl.textContent = why;
      blockedEl.hidden = false;
      announce(why);
      return false;
    }
    blockedEl.hidden = true;
    state.order.splice(from, 1);
    state.order.splice(to, 0, k);
    render();
    const li = items.get(k);
    li.scrollIntoView({block: "nearest", inline: "nearest"});
    if (focusEl) {
      // 끝에 닿아 누른 버튼이 꺼지면 같은 줄의 반대 버튼으로
      const target = focusEl.disabled ? li.querySelector(focusEl.classList.contains("plan-up") ? ".plan-down" : ".plan-up") : focusEl;
      if (document.activeElement !== target) target.focus({preventScroll: true});
    }
    announce(`${nameOf(k)}, ${to + 1}번째로 옮겼습니다.`);
    changed();
    return true;
  }
  function step(k, dir, btn) {
    // 완료 숨기기 중이면 보이는 이웃 단계 너머로 옮긴다
    const from = state.order.indexOf(k);
    let to = from + dir;
    while (to >= 0 && to < state.order.length && items.get(state.order[to]).hidden) to += dir;
    moveTo(k, to, btn);
  }

  // 손잡이로 끌기 — 놓을 자리는 이웃 단계의 가운데 선으로 정하고 선을 그려 보여 준다. Esc는 취소
  let drag = null;
  function scrollerOf(node) {
    for (let p = node.parentElement; p; p = p.parentElement) {
      const o = getComputedStyle(p).overflowY;
      if (o === "auto" || o === "scroll") return p;
    }
    return document.scrollingElement;
  }
  function startDrag(e, li) {
    if (e.button !== 0 || drag) return;
    e.preventDefault();
    const handle = e.currentTarget;
    const scroller = scrollerOf(list);
    drag = {li, handle, id: e.pointerId, y0: e.clientY, y: e.clientY, top0: scroller.scrollTop, scroller, before: undefined, raf: 0, t: 0};
    handle.setPointerCapture(e.pointerId);
    document.documentElement.classList.add("plan-dragging");
    li.classList.add("plan-lifted");
    drag.raf = requestAnimationFrame(autoScroll);
  }
  function dropSpot() {
    const rect = list.getBoundingClientRect();
    const y = Math.min(Math.max(drag.y, rect.top), rect.bottom) - rect.top - list.clientTop;
    const sibs = [...list.children].filter((x) => x !== drag.li && !x.hidden);
    const before = sibs.find((x) => x.offsetTop + x.offsetHeight / 2 > y) || null;
    return {before, sibs};
  }
  function targetIndex(k, before) {
    const from = state.order.indexOf(k);
    if (before === null) return state.order.length - 1;
    const b = state.order.indexOf(before.dataset.key);
    return b > from ? b - 1 : b;
  }
  function updateDrag() {
    drag.li.style.translate = `0 ${drag.y - drag.y0 + drag.scroller.scrollTop - drag.top0}px`;
    const {before, sibs} = dropSpot();
    drag.before = before;
    const k = drag.li.dataset.key;
    const from = state.order.indexOf(k);
    const to = targetIndex(k, before);
    if (to === from) { delete list.dataset.drop; return; }
    // 선은 놓일 자리 앞뒤 단계 사이 가운데에(fixed 좌표)
    const i = before ? sibs.indexOf(before) : sibs.length;
    const prev = sibs[i - 1]?.getBoundingClientRect();
    const next = sibs[i]?.getBoundingClientRect();
    const lr = list.getBoundingClientRect();
    const y = prev && next ? (prev.bottom + next.top) / 2 : prev ? prev.bottom : next.top;
    list.dataset.drop = blocked(k, from, to) ? "blocked" : "ok";
    list.style.setProperty("--drop-x", lr.left + "px");
    list.style.setProperty("--drop-w", lr.width + "px");
    list.style.setProperty("--drop-y", y + "px");
  }
  function autoScroll(t) {
    if (!drag) return;
    const dt = drag.t ? Math.min(t - drag.t, 50) : 16;
    drag.t = t;
    const r = drag.scroller === document.scrollingElement ? {top: 0, bottom: innerHeight} : drag.scroller.getBoundingClientRect();
    const zone = Math.min(drag.li.offsetHeight, (r.bottom - r.top) / 3);
    let v = 0;
    if (drag.y < r.top + zone) v = -Math.min(1.5, (r.top + zone - drag.y) / zone);
    else if (drag.y > r.bottom - zone) v = Math.min(1.5, (drag.y - (r.bottom - zone)) / zone);
    if (v) {
      drag.scroller.scrollTop += v * dt;
      updateDrag();
    }
    drag.raf = requestAnimationFrame(autoScroll);
  }
  function endDrag(commit) {
    if (!drag) return;
    const d = drag;
    drag = null;
    cancelAnimationFrame(d.raf);
    document.documentElement.classList.remove("plan-dragging");
    d.li.classList.remove("plan-lifted");
    d.li.style.translate = "";
    delete list.dataset.drop;
    if (d.handle.hasPointerCapture(d.id)) d.handle.releasePointerCapture(d.id);
    if (commit === "cancel") { announce("옮기기를 취소했습니다."); return; }
    if (commit && d.before !== undefined) moveTo(d.li.dataset.key, targetIndex(d.li.dataset.key, d.before), null);
  }
  document.addEventListener("pointermove", (e) => {
    if (!drag || e.pointerId !== drag.id) return;
    drag.y = e.clientY;
    updateDrag();
  });
  document.addEventListener("pointerup", (e) => { if (drag && e.pointerId === drag.id) endDrag(true); });
  document.addEventListener("pointercancel", (e) => { if (drag && e.pointerId === drag.id) endDrag(false); });
  document.addEventListener("lostpointercapture", (e) => { if (drag && e.pointerId === drag.id) endDrag(false); }, true);
  document.addEventListener("keydown", (e) => { if (drag && e.key === "Escape") endDrag("cancel"); });

  // ── 담은 목표 ──
  function renderTargets() {
    const body = $("[data-plan-targets]");
    if (!body) return;
    const focusId = document.activeElement?.dataset.focusId;  // 다시 그려도 쓰던 칸에 초점을 돌려준다
    $("[data-plan-target-count]").textContent = `${state.targets.length} / ${cfg.targets_max}`;
    fill(body, state.targets.map((t) => {
      const tr = el("tr");
      const s = byKey.get(t.key);
      const name = el("td");
      name.append(el("span", "fw-semibold", t.name || t.key));
      if (s) name.append(" ", el("span", "text-body-secondary", s.kind));
      const amt = el("td", "text-end");
      if (!NO_AMOUNT.has(t.key.split(":")[0])) {
        const input = el("input", "form-control form-control-sm d-inline-block text-end plan-amount-input");
        input.type = "number";
        input.min = "1";
        input.max = "99999";
        input.inputMode = "numeric";
        input.placeholder = "수량";
        input.value = t.amount || "";
        input.setAttribute("aria-label", (t.name || t.key) + " 수량");
        input.dataset.focusId = t.key + "|amount";
        input.addEventListener("change", () => {
          const n = Math.floor(Number(input.value));
          t.amount = n >= 1 ? Math.min(n, 99999) : undefined;
          input.value = t.amount || "";
          render();
          changed();
        });
        amt.append(input);
      } else {
        amt.append(el("span", "text-body-secondary", "–"));
      }
      const pre = el("td");
      const isCity = t.key.startsWith("city:");  // 도시는 선행이 없다
      if (isCity) pre.append(el("span", "text-body-secondary", "–"));
      const sw = el("div", "form-check form-switch mb-0");
      const cb = el("input", "form-check-input");
      cb.type = "checkbox";
      cb.id = "plan-pre-" + (++uid);
      cb.checked = t.with_prereq !== false;
      cb.dataset.focusId = t.key + "|prereq";
      cb.addEventListener("change", () => { t.with_prereq = cb.checked; compute(); });
      const lab = el("label", "form-check-label", "선행 함께 담기");
      lab.htmlFor = cb.id;
      sw.append(cb, lab);
      if (!isCity) pre.append(sw);
      const rmTd = el("td", "text-end text-nowrap");
      const up = el("button", "btn btn-sm btn-outline-secondary py-0 plan-up", "▲");
      up.type = "button";
      up.setAttribute("aria-label", (t.name || t.key) + " 목표 위로");
      up.dataset.focusId = t.key + "|up";
      up.addEventListener("click", () => moveTarget(t, -1, up));
      const down = el("button", "btn btn-sm btn-outline-secondary py-0 plan-down", "▼");
      down.type = "button";
      down.setAttribute("aria-label", (t.name || t.key) + " 목표 아래로");
      down.dataset.focusId = t.key + "|down";
      down.addEventListener("click", () => moveTarget(t, 1, down));
      rmTd.append(up, " ", down, " ");
      const rm = el("button", "btn btn-sm btn-outline-danger py-0", "빼기");
      rm.type = "button";
      rm.setAttribute("aria-label", (t.name || t.key) + " 빼기");
      rm.addEventListener("click", () => {
        state.targets = state.targets.filter((x) => x !== t);
        $("#plan-q")?.focus();
        compute();
      });
      rmTd.append(rm);
      tr.append(name, amt, pre, rmTd);
      return tr;
    }), "아직 담은 목표가 없습니다.", 4);
    updateTargetButtons(body);
    if (focusId) body.querySelector(`[data-focus-id="${CSS.escape(focusId)}"]`)?.focus();
  }
  function updateTargetButtons(body) {
    const rows = [...body.children].filter((tr) => tr.querySelector(".plan-up"));
    rows.forEach((tr, i) => {
      tr.querySelector(".plan-up").disabled = i === 0;
      tr.querySelector(".plan-down").disabled = i === rows.length - 1;
    });
  }
  // 목표 순서대로 진행 순서를 묶는다. 단계는 그것을 선행으로 쓰는 첫 목표의 묶음으로,
  // 직접 쓴 할 일은 바로 위 단계의 묶음으로 간다. 묶음 안의 순서(사용자가 바꾼 순서)는 그대로 둔다.
  function regroup() {
    const group = new Map();
    state.targets.forEach((t, i) => {
      const stack = [t.key];
      while (stack.length) {
        const k = stack.pop();
        if (group.has(k) || !byKey.has(k)) continue;  // 앞 목표에 이미 묶였으면 그 선행도 이미 묶였다
        group.set(k, i);
        stack.push(...depsOf(k));
      }
    });
    let g = -1;
    const rank = new Map(state.order.map((k) => {
      if (!k.startsWith("m:")) g = group.has(k) ? group.get(k) : state.targets.length;
      return [k, g];
    }));
    state.order = state.order.map((k, i) => [k, i])
      .sort((a, b) => rank.get(a[0]) - rank.get(b[0]) || a[1] - b[1]).map((x) => x[0]);
    arrange();
  }
  function moveTarget(t, dir, btn) {
    const from = state.targets.indexOf(t);
    const to = from + dir;
    if (to < 0 || to >= state.targets.length) return;
    state.targets.splice(from, 1);
    state.targets.splice(to, 0, t);
    const tr = btn.closest("tr");
    const body = tr.parentNode;
    placeNode(tr, dir < 0 ? tr.previousElementSibling : tr.nextElementSibling.nextElementSibling, body);
    updateTargetButtons(body);
    if (btn.disabled) tr.querySelector(dir < 0 ? ".plan-down" : ".plan-up").focus();
    regroup();
    render();
    announce(`${josa(`‘${t.name || t.key}’`, "을", "를")} ${to + 1}번째 목표로 옮겼습니다. 진행 순서도 목표 순서에 맞췄습니다.`);
    changed();
  }
  function addTarget(key, name) {
    if (state.targets.some((t) => t.key === key)) return "이미 담았습니다.";
    if (state.targets.length >= cfg.targets_max) return `목표는 ${cfg.targets_max}개까지 담을 수 있습니다.`;
    state.targets.push({key, name, with_prereq: true});
    compute();
    return null;
  }
  function removeManual(id) {
    state.manual = state.manual.filter((m) => m.id !== id);
    arrange();
    render();
    changed();
  }

  const searchForm = $("[data-plan-search]");
  searchForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = searchForm.elements.q.value.trim();
    const out = $("[data-plan-results]");
    if (!q) return;
    out.textContent = "";
    out.append(el("li", "list-group-item text-body-secondary", "찾는 중…"));
    try {
      const res = await fetch(cfg.urls.search + "?q=" + encodeURIComponent(q));
      if (!res.ok) throw new Error(res.status);
      const {results} = await res.json();
      fill(out, results.map((r) => {
        const li = el("li", "list-group-item d-flex align-items-center gap-2");
        const name = el("span", "flex-grow-1", r.name);
        if (r.place) name.append(" ", el("span", "text-body-secondary", r.place));
        li.append(el("span", "badge text-bg-secondary", r.label), name);
        const b = el("button", "btn btn-sm btn-outline-primary py-0 text-nowrap", "담기");
        b.type = "button";
        b.setAttribute("aria-label", r.name + " 담기");
        const has = state.targets.some((t) => t.key === r.key);
        if (has) { b.disabled = true; b.textContent = "담음"; }
        b.addEventListener("click", () => {
          const why = addTarget(r.key, r.name);
          if (why) { setStatus(why, "text-warning-emphasis"); return; }
          b.disabled = true;
          b.textContent = "담음";
          announce(`${josa(r.name, "을", "를")} 담았습니다.`);
        });
        li.append(b);
        return li;
      }), `‘${q}’에 해당하는 항목이 없습니다.`);
      out.querySelectorAll(":scope > li.text-body-secondary").forEach((x) => x.classList.add("list-group-item"));
    } catch (err) {
      out.textContent = "";
      out.append(el("li", "list-group-item text-danger", `찾지 못했습니다(${err.message}).`));
    }
  });

  const manualForm = $("[data-plan-manual]");
  manualForm?.addEventListener("submit", (e) => {
    e.preventDefault();
    const input = manualForm.querySelector("input");
    const text = input.value.trim();
    if (!text) return;
    const m = {id: newId(), text};
    state.manual.push(m);
    state.order.push(manualKey(m));
    input.value = "";
    arrange();
    render();
    announce(`할 일 ${josa(`‘${text}’`, "을", "를")} 맨 아래에 더했습니다.`);
    changed();
  });

  // 한눈에 보기에서 체크하고 뒤로 돌아왔을 때 예전 체크로 덮어쓰지 않게 다시 읽는다
  if (editable) window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });

  // ── 시작 ──
  indexSteps();
  // 목표 공략의 '계획에 담기'(?add=category:id)로 들어오면 초안에 그 목표를 더한다
  const add = params.get("add");
  if (isNew && add && /^[A-Za-z]+:\d+$/.test(add) && !state.targets.some((t) => t.key === add)
      && state.targets.length < cfg.targets_max) {
    state.targets.push({key: add, name: add, with_prereq: true});
    dropParam("add");
    compute();
  } else if (!cfg.steps && state.targets.length) {
    compute();
  } else {
    afterCompute();
  }
})();
