// 오늘의 할일 화면(plan-today-todo.md) — 타이틀을 더하고, 그 아래에 직접 쓴 할일이나 찾은 퀘스트·생산을 넣어 체크한다. 바꿀 때마다 저장한다.
(() => {
  "use strict";
  const cfgEl = document.getElementById("today-config");
  if (!cfgEl) return;
  const cfg = JSON.parse(cfgEl.textContent);
  const list = document.querySelector("[data-today-list]");
  const empty = document.querySelector("[data-today-empty]");
  const errorEl = document.querySelector("[data-today-error]");
  const form = document.querySelector("[data-today-add]");
  const input = form.querySelector("input");

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function button(cls, text, label, onClick) {
    const b = el("button", cls, text);
    b.type = "button";
    if (label) b.setAttribute("aria-label", label);
    b.addEventListener("click", onClick);
    return b;
  }
  async function send(method, url, body) {
    const res = await fetch(url, {method, headers: {"Content-Type": "application/json"}, body: body && JSON.stringify(body), keepalive: true});
    const out = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(out.error && res.status === 400 ? out.error : `저장하지 못했습니다(${res.status}).`);
    return out;
  }
  // 저장이 실패하면 이유를 보이고 false
  async function attempt(work) {
    errorEl.hidden = true;
    try {
      await work();
      return true;
    } catch (e) {
      errorEl.textContent = e instanceof TypeError ? "저장하지 못했습니다. 연결을 확인하세요." : e.message;
      errorEl.hidden = false;
      return false;
    }
  }
  const showEmpty = () => { empty.hidden = list.children.length > 0; };

  let uid = 0;
  function check(done, text, onChange) {
    const box = el("input", "form-check-input mt-1 flex-shrink-0");
    box.type = "checkbox";
    box.id = "today-check-" + (++uid);
    box.checked = done;
    box.setAttribute("autocomplete", "off");
    box.setAttribute("aria-label", text + " 완료");
    box.addEventListener("change", () => onChange(box.checked));
    return box;
  }
  const doneClass = (done) => (done ? " text-decoration-line-through text-body-secondary" : "");

  // 타이틀 하나와 그 아래 할일
  function row(item) {
    const url = `${cfg.urls.items}/${item.id}`;
    const li = el("li", "list-group-item");
    const head = el("div", "d-flex align-items-start gap-2");
    const tasks = el("ul", "list-unstyled ms-4 mb-0");
    // 이어서 누른 변경이 서로 덮지 않게 차례로 보낸다. 보낼 내용은 앞 저장이 끝난 뒤의 할일로 만든다
    let queue = Promise.resolve();
    function update(change) {
      queue = queue.then(async () => {
        const ok = await attempt(async () => { item = await send("PATCH", url, change()); });
        render();
        return ok;
      });
      return queue;
    }
    const plain = (t) => (t.key ? {key: t.key, done: t.done} : {text: t.text, done: t.done});

    function render() {
      // 다시 그려도 누른 체크박스에 초점이 남게 한다
      const boxes = () => [...li.querySelectorAll("input[type=checkbox]")];
      const focused = boxes().indexOf(document.activeElement);
      const box = check(item.done, item.title, (on) => update(() => ({done: on})));
      const title = el("label", "fw-semibold text-break" + doneClass(item.done), item.title);
      title.htmlFor = box.id;
      const body = el("div", "flex-grow-1 min-w-0 d-flex flex-wrap align-items-center column-gap-2");
      body.append(title, addButton);
      head.replaceChildren(box, body, remove);
      tasks.replaceChildren(...item.tasks.map((t, i) => {
        const name = t.key ? t.name : t.text;
        const line = el("li", "d-flex align-items-start gap-2 mt-1");
        const tick = check(t.done, name, (on) => update(() => ({tasks: item.tasks.map((x, n) => ({...plain(x), done: n === i ? on : x.done}))})));
        const what = el("div", "flex-grow-1 min-w-0 text-break");
        if (t.key) {
          const a = el("a", doneClass(t.done).trim(), t.name);
          a.href = t.url;
          what.append(el("span", "badge text-bg-secondary me-1", t.label), a);
        } else {
          const label = el("label", doneClass(t.done).trim(), t.text);
          label.htmlFor = tick.id;
          what.append(label);
        }
        line.append(tick, what, button("btn btn-sm btn-link link-danger p-0 flex-shrink-0 text-decoration-none", "✕", `${name} 빼기`,
          () => update(() => ({tasks: item.tasks.filter((x, n) => n !== i).map(plain)}))));
        return line;
      }));
      if (focused >= 0) boxes()[focused]?.focus();
    }

    const remove = button("btn btn-sm btn-outline-danger py-0 flex-shrink-0", "✕", `${item.title} 삭제`, async () => {
      if (item.tasks.length && !confirm(`‘${item.title}’ 타이틀과 그 아래 할일을 삭제할까요?`)) return;
      if (await attempt(() => send("DELETE", url))) { li.remove(); showEmpty(); input.focus(); }
    });
    const addButton = button("btn btn-sm btn-link p-0 text-nowrap", "+ 할일", `${item.title}에 할일 추가`, () => (panel.hidden ? open() : close()));
    addButton.setAttribute("aria-expanded", "false");

    // 할일 넣기 — Enter는 적은 글 그대로, 아래에 나온 퀘스트·생산을 누르면 그것을 넣는다
    const panel = el("form", "mt-2 ms-4");
    panel.hidden = true;
    const q = el("input", "form-control form-control-sm");
    q.type = "text";
    q.maxLength = 200;
    q.placeholder = "할일을 적고 Enter, 퀘스트·생산은 이름을 적고 아래에서 고르기";
    q.setAttribute("aria-label", "할일, 또는 퀘스트·생산 이름");
    q.setAttribute("autocomplete", "off");
    const results = el("div", "list-group list-group-flush small mt-1");
    results.setAttribute("aria-live", "polite");
    panel.append(q, results);
    let timer = null;
    let seq = 0;
    function clear() {
      clearTimeout(timer);
      seq++;
      results.replaceChildren();
    }
    async function add(task) {
      const text = q.value;
      q.value = "";
      clear();
      q.focus();
      if (!await update(() => ({tasks: [...item.tasks.map(plain), {...task, done: false}]})) && !q.value) q.value = text;
    }
    function option(label, name, note, task) {
      const b = button("list-group-item list-group-item-action py-1", null, null, () => add(task));
      b.append(el("span", "badge text-bg-secondary me-2", label), name);
      if (note) b.append(" ", el("span", "text-body-secondary", note));
      return b;
    }
    async function search() {
      const text = q.value.trim();
      const mine = ++seq;
      if (!text) { results.replaceChildren(); return; }
      const nodes = [option("텍스트", text, null, {text})];
      try {
        const res = await fetch(cfg.urls.search + "?q=" + encodeURIComponent(text));
        if (!res.ok) throw new Error(res.status);
        nodes.push(...(await res.json()).results.map((r) => option(r.label, r.name, r.place, {key: r.key})));
      } catch (e) {
        nodes.push(el("p", "text-danger mb-0", "퀘스트·생산을 찾지 못했습니다. 잠시 뒤 다시 해 보세요."));
      }
      if (mine === seq) results.replaceChildren(...nodes);
    }
    q.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(search, 250); });
    q.addEventListener("keydown", (e) => { if (e.key === "Escape") { close(); addButton.focus(); } });
    panel.addEventListener("submit", (e) => {
      e.preventDefault();
      const text = q.value.trim();
      if (text) add({text});
    });
    function open() {
      panel.hidden = false;
      addButton.setAttribute("aria-expanded", "true");
      q.focus();
    }
    function close() {
      panel.hidden = true;
      addButton.setAttribute("aria-expanded", "false");
      q.value = "";
      clear();
    }
    render();
    li.append(head, tasks, panel);
    return li;
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const title = input.value.trim();
    if (!title) return;
    input.value = "";
    const ok = await attempt(async () => { list.append(row(await send("POST", cfg.urls.items, {date: cfg.date, title}))); });
    if (!ok && !input.value) input.value = title;
    showEmpty();
  });
  // 뒤로 돌아왔을 때 저장된 목록을 다시 읽는다
  window.addEventListener("pageshow", (e) => { if (e.persisted) location.reload(); });

  list.append(...cfg.items.map(row));
  showEmpty();
})();
