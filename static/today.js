// 오늘의 할일 화면(plan-today-todo.md) — 할일을 한 줄씩 더하고 체크하며, 줄마다 퀘스트·생산을 찾아 붙인다. 바꿀 때마다 저장한다.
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

  function row(item) {
    const url = `${cfg.urls.items}/${item.id}`;
    const li = el("li", "list-group-item");
    const top = el("div", "d-flex align-items-start gap-2");
    const box = el("input", "form-check-input mt-1 flex-shrink-0");
    box.type = "checkbox";
    box.id = "today-" + item.id;
    box.checked = item.done;
    box.setAttribute("autocomplete", "off");
    const title = el("label", "text-break");
    title.htmlFor = box.id;
    title.textContent = item.title;
    const showDone = () => { title.classList.toggle("text-decoration-line-through", box.checked); title.classList.toggle("text-body-secondary", box.checked); };
    box.addEventListener("change", async () => {
      showDone();
      if (!await attempt(() => send("PATCH", url, {done: box.checked}))) { box.checked = !box.checked; showDone(); }
    });
    showDone();
    const chips = el("span", "d-inline-flex flex-wrap gap-1");
    const body = el("div", "flex-grow-1 min-w-0 d-flex flex-wrap align-items-center column-gap-2 row-gap-1");
    const attach = button("btn btn-sm btn-link p-0 text-nowrap", "+ 퀘스트·생산", `${item.title}에 퀘스트·생산 붙이기`, () => (panel.hidden ? open() : close()));
    attach.setAttribute("aria-expanded", "false");
    body.append(title, chips, attach);
    top.append(box, body, button("btn btn-sm btn-outline-danger py-0 flex-shrink-0", "✕", `${item.title} 삭제`, async () => {
      if (await attempt(() => send("DELETE", url))) { li.remove(); showEmpty(); input.focus(); }
    }));

    async function setLinks(keys) {
      return attempt(async () => { item.links = (await send("PATCH", url, {links: keys})).links; renderLinks(); });
    }
    const keys = () => item.links.map((l) => l.key);
    function renderLinks() {
      chips.replaceChildren(...item.links.map((l) => {
        const chip = el("span", "btn-group btn-group-sm");
        const a = el("a", "btn btn-outline-primary py-0 text-break", `${l.label} · ${l.name}`);
        a.href = l.url;
        chip.append(a, button("btn btn-outline-primary py-0", "✕", `${l.name} 떼기`, () => setLinks(keys().filter((k) => k !== l.key))));
        return chip;
      }));
    }
    renderLinks();

    // 붙일 항목 찾기 — 적은 할일로 먼저 찾아 둔다
    const panel = el("div", "mt-2 ms-4");
    panel.hidden = true;
    const q = el("input", "form-control form-control-sm");
    q.type = "search";
    q.placeholder = "퀘스트·레시피·생산품 이름";
    q.setAttribute("aria-label", "붙일 퀘스트·생산 이름");
    q.setAttribute("autocomplete", "off");
    const results = el("div", "list-group list-group-flush small mt-1");
    results.setAttribute("aria-live", "polite");
    panel.append(q, results);
    let timer = null;
    let seq = 0;
    async function search() {
      const text = q.value.trim();
      const mine = ++seq;
      if (!text) { results.replaceChildren(); return; }
      let nodes;
      try {
        const res = await fetch(cfg.urls.search + "?q=" + encodeURIComponent(text));
        if (!res.ok) throw new Error(res.status);
        nodes = (await res.json()).results.filter((r) => !keys().includes(r.key)).map((r) => {
          const b = button("list-group-item list-group-item-action py-1", null, null, async () => {
            if (await setLinks([...keys(), r.key])) { close(); attach.focus(); }
          });
          b.append(el("span", "badge text-bg-secondary me-2", r.label), r.name);
          if (r.place) b.append(" ", el("span", "text-body-secondary", r.place));
          return b;
        });
        if (!nodes.length) nodes = [el("p", "text-body-secondary mb-0", `‘${text}’에 맞는 퀘스트나 생산이 없습니다. 이름을 바꿔 찾아보세요.`)];
      } catch (e) {
        nodes = [el("p", "text-danger mb-0", "찾지 못했습니다. 잠시 뒤 다시 해 보세요.")];
      }
      if (mine === seq) results.replaceChildren(...nodes);
    }
    q.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(search, 250); });
    q.addEventListener("keydown", (e) => { if (e.key === "Escape") { close(); attach.focus(); } });
    function open() {
      panel.hidden = false;
      attach.setAttribute("aria-expanded", "true");
      q.value = item.title;
      q.focus();
      q.select();
      search();
    }
    function close() {
      panel.hidden = true;
      attach.setAttribute("aria-expanded", "false");
      clearTimeout(timer);
      seq++;
      results.replaceChildren();
    }
    li.append(top, panel);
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
