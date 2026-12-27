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

  const order = cfg.steps.flatMap((s) => [s.key, ...s.todos]);
  const checked = new Set(arr(data.route_done));
  const show = (text, tone) => { statusEl.textContent = text; statusEl.className = "small fw-normal ms-auto " + tone; };
  const done = createPlanDone({
    data,
    post: async (add, remove, keys) => {
      const body = JSON.stringify({steps: keys, add, remove});
      const res = await fetch(cfg.records_url, {method: "POST", headers: {"Content-Type": "application/json"}, body, keepalive: true});
      if (!res.ok) throw new Error(res.status);
      return (await res.json()).records;
    },
    onChange: () => { render(); save(); },
    onError: (text) => { failed = text; show(text, "text-danger"); },
  });
  let failed = null;  // 완료 기록을 저장하지 못했으면 뒤이은 계획 저장 성공 문구로 가리지 않는다
  const isDone = done.isDone;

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
      if (order.includes(key) && mine.every(lineDone)) done.toggle(key, true);
    } else {
      // 완료한 단계에서 하나를 풀면 나머지 행동의 체크는 남기고, 이 단계에 기대는 뒤 단계도 해제한다
      if (isDone(key)) {
        const why = done.toggle(key, false);
        if (why) {
          show(`‘${why.source}’ 완료 기록으로 함께 완료된 단계라 여기서 해제할 수 없습니다.`, "text-danger");
          return false;
        }
        mine.forEach((x) => checked.add(x.dataset.routeCheck));
      }
      checked.delete(check);
    }
    lines.forEach((x) => { if (isDone(stepOf(x.dataset.routeCheck))) checked.delete(x.dataset.routeCheck); });
    return true;
  }

  let saving = Promise.resolve();
  let saveSeq = 0;
  function save() {
    data.route_done = [...checked];
    Object.assign(data, done.dump(order));
    form.elements.data.value = JSON.stringify(data);  // 재계산할 때 지금 체크를 보낸다
    if (cfg.id === null) {
      try {
        localStorage.setItem(DRAFT_KEY, JSON.stringify(data));
        show(failed || "이 브라우저에 저장했습니다.", failed ? "text-danger" : "text-success");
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
        if (seq === saveSeq) show(failed || "저장했습니다.", failed ? "text-danger" : "text-success");
      } catch (e) {
        if (seq === saveSeq) show(`저장하지 못했습니다(${e.message}).`, "text-danger");
      }
    });
  }

  lines.forEach((li) => li.querySelector("input").addEventListener("change", (e) => {
    failed = null;
    const ok = toggle(li, e.target.checked);
    render();
    if (ok) save();
  }));
  form.elements.data.value = JSON.stringify(data);
  done.setSteps(cfg.steps, cfg.records);
  render();
})();
