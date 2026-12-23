// 할 일 계획 한눈에 보기의 행동 체크 — 한 단계의 행동을 모두 체크하면 계획의 단계도 완료로 바꿔 계획(또는 초안)에 저장한다
(() => {
  "use strict";
  const cfg = JSON.parse(document.getElementById("plan-route-config").textContent);
  const DRAFT_KEY = "dho-plan-draft";  // plan.js와 같은 초안
  const form = document.querySelector("[data-route-start]");
  const statusEl = document.querySelector("[data-route-status]");
  const lines = [...document.querySelectorAll("[data-route-check]")];
  const arr = (v) => (Array.isArray(v) ? v : []);
  const stepOf = (check) => check.replace(/#\d+$/, "");

  let data = JSON.parse(form.elements.data.value);
  if (cfg.id === null) {
    // 새로고침하면 처음 보낸 입력이 다시 오므로, 초안은 브라우저에 남은 것이 최신이다
    try { data = JSON.parse(localStorage.getItem(DRAFT_KEY)) || data; } catch (e) {}
  } else {
    // 새로고침하면 저장된 계획을 다시 읽게 한다
    history.replaceState(null, "", cfg.page_url);
  }

  const deps = new Map(cfg.steps.map((s) => [s.key, s.deps]));
  const dependents = new Map();
  cfg.steps.forEach((s) => s.deps.forEach((d) => dependents.set(d, [...(dependents.get(d) || []), s.key])));
  // 고른 캐릭터가 있으면 캐릭터마다, 없으면 계획에 하나(plan.js doneSets와 같게)
  const characters = arr(data.characters);
  const charDone = data.char_done || {};
  const sets = characters.length ? characters.map((id) => new Set(arr(charDone[id]))) : [new Set(arr(data.done))];
  const isDone = (key) => sets.every((s) => s.has(key));
  const checked = new Set(arr(data.route_done));

  function walk(start, next, fn) {
    const seen = new Set();
    const stack = [start];
    while (stack.length) {
      const k = stack.pop();
      if (seen.has(k)) continue;
      seen.add(k);
      fn(k);
      stack.push(...(next.get(k) || []));
    }
  }
  const lineDone = (li) => checked.has(li.dataset.routeCheck) || isDone(stepOf(li.dataset.routeCheck));

  function render() {
    lines.forEach((li) => {
      const on = lineDone(li);
      li.querySelector("input").checked = on;
      li.classList.toggle("opacity-50", on);
    });
  }

  function toggle(li, on) {
    const check = li.dataset.routeCheck;
    const key = stepOf(check);
    const mine = lines.filter((x) => stepOf(x.dataset.routeCheck) === key);
    if (on) {
      checked.add(check);
      // 행동을 모두 끝냈으면 단계 완료 — 할 일 계획처럼 선행도 완료로 본다
      if (deps.has(key) && mine.every(lineDone)) walk(key, deps, (k) => sets.forEach((s) => s.add(k)));
    } else {
      // 완료한 단계에서 하나를 풀면 나머지 행동의 체크는 남기고, 이 단계에 기대는 뒤 단계도 해제한다
      if (isDone(key)) {
        mine.forEach((x) => checked.add(x.dataset.routeCheck));
        walk(key, dependents, (k) => sets.forEach((s) => s.delete(k)));
      }
      checked.delete(check);
    }
    lines.forEach((x) => { if (isDone(stepOf(x.dataset.routeCheck))) checked.delete(x.dataset.routeCheck); });
  }

  let saving = Promise.resolve();
  let saveSeq = 0;
  function save() {
    data.route_done = [...checked];
    data.done = cfg.steps.map((s) => s.key).filter(isDone);
    if (characters.length) data.char_done = {...charDone, ...Object.fromEntries(characters.map((id, i) => [id, [...sets[i]]]))};
    form.elements.data.value = JSON.stringify(data);  // 재계산할 때 지금 체크를 보낸다
    const show = (text, tone) => { statusEl.textContent = text; statusEl.className = "small fw-normal ms-auto " + tone; };
    if (cfg.id === null) {
      try {
        localStorage.setItem(DRAFT_KEY, JSON.stringify(data));
        show("이 브라우저에 저장했습니다.", "text-success");
      } catch (e) {
        show("저장하지 못했습니다.", "text-danger");
      }
      return;
    }
    const seq = ++saveSeq;
    const body = JSON.stringify({id: cfg.id, title: form.elements.title.value, is_public: cfg.is_public, data});
    show("저장 중…", "text-body-secondary");
    // 연달아 체크해도 누른 순서대로 저장한다. 바로 화면을 떠나도 끝나게 keepalive(브라우저 한도 64KB)
    saving = saving.then(async () => {
      try {
        const res = await fetch(cfg.save_url, {
          method: "POST", headers: {"Content-Type": "application/json"}, body, keepalive: body.length < 20000,
        });
        if (!res.ok) throw new Error(res.status);
        if (seq === saveSeq) show("저장했습니다.", "text-success");
      } catch (e) {
        if (seq === saveSeq) show(`저장하지 못했습니다(${e.message}).`, "text-danger");
      }
    });
  }

  lines.forEach((li) => li.querySelector("input").addEventListener("change", (e) => {
    toggle(li, e.target.checked);
    render();
    save();
  }));
  form.elements.data.value = JSON.stringify(data);
  render();
})();
