// 기준 시세 계산기 떠 있는 창 — 기준 시세대로 두 칸을 환산하고 합계를 낸다. 기준값은 게임 서버별로 서버(/rate-calc/bases)에, 나머지는 브라우저에 둔다
(function () {
  const box = document.getElementById('rate-calc');
  if (!box) return;
  const $ = id => document.getElementById(id);
  const KEY = 'dho-rate-calc', MIN = 10, DEF = { r1: '10,000,000,000', r2: '12,000' };  // 기본 기준 시세: 두캇 100억 = ㄱㅈ 12000
  const url = box.dataset.url;
  // 브라우저에 두는 값: 컬럼 이름, 소수 자리, 입력 줄, 고른 서버, 창 열림·위치. bases는 서버 값을 받기 전까지 보여 줄 마지막 사본
  const state = { n1: '두캇', n2: 'ㄱㅈ', dec: 4, rows: [], server: '', open: false, pos: null, bases: {} };
  let servers = [], loaded = false, prev = null, saveTimer = null, pending = null;

  try {
    const s = JSON.parse(localStorage.getItem(KEY));
    if (s && typeof s === 'object') {
      for (const k of ['n1', 'n2', 'server']) if (typeof s[k] === 'string') state[k] = s[k];
      // 예전 기본 이름(1번 컬럼·2번 컬럼)이 저장돼 있으면 새 기본 이름으로 바꾼다
      if (state.n1 === '1번 컬럼') state.n1 = '두캇';
      if (state.n2 === '2번 컬럼') state.n2 = 'ㄱㅈ';
      if ([0, 1, 2, 3, 4, 6].includes(s.dec)) state.dec = s.dec;
      if (Array.isArray(s.rows)) state.rows = s.rows.filter(r => r && typeof r.v === 'string').map(r => ({ v: r.v, s: r.s === 2 ? 2 : 1 }));
      state.open = !!s.open;
      if (s.pos && isFinite(s.pos.left) && isFinite(s.pos.top)) state.pos = { left: +s.pos.left, top: +s.pos.top };
      if (s.bases && typeof s.bases === 'object') state.bases = s.bases;
    }
  } catch (e) {}
  const store = () => { try { localStorage.setItem(KEY, JSON.stringify(state)); } catch (e) {} };
  const esc = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  /* 숫자 읽기: 쉼표·공백 허용, 빈칸은 null, 못 읽으면 NaN */
  const parse = s => { s = String(s ?? '').replace(/[,\s]/g, '').replace(/[−–]/g, '-'); if (!s) return null; return /^-?(\d+\.?\d*|\.\d+)$/.test(s) ? Number(s) : NaN; };
  const fmt = x => { if (x === null || !isFinite(x)) return ''; const d = state.dec; let r = Number(x.toFixed(d)); if (Object.is(r, -0)) r = 0; return r.toLocaleString('ko-KR', { maximumFractionDigits: d }); };
  /* 한글 단위: 52,512,340,000 → 525억 1234만 (정수 부분만, 1만 미만은 빈칸) */
  const kor = x => {
    if (!isFinite(x) || Math.abs(x) < 10000) return '';
    let n = Math.floor(Math.abs(x)); const out = [];
    for (const u of ['', '만', '억', '조', '경']) { const g = n % 10000; if (g) out.unshift(g + u); n = Math.floor(n / 10000); if (!n) break; }
    return (x < 0 ? '-' : '') + out.join(' ');
  };
  const base = () => state.bases[state.server] || DEF;
  const rate = () => { const b = base(), a = parse(b.r1), c = parse(b.r2); return a && c && isFinite(a) && isFinite(c) ? { a, b: c } : null; };
  /* 한 줄의 두 칸 값 (정확한 수) */
  function vals(row) {
    const v = parse(row.v); if (v === null) return [null, null]; if (isNaN(v)) return row.s === 1 ? [NaN, null] : [null, NaN];
    const r = rate(); if (!r) return row.s === 1 ? [v, null] : [null, v];
    return row.s === 1 ? [v, v * r.b / r.a] : [v * r.a / r.b, v];
  }
  const filled = row => parse(row.v) !== null;
  const lastFilled = () => { for (let i = state.rows.length - 1; i >= 0; i--) if (filled(state.rows[i])) return i; return -1; };
  const target = () => Math.max(MIN, lastFilled() + 2);
  const names = () => [state.n1.trim() || '두캇', state.n2.trim() || 'ㄱㅈ'];

  function cellHTML(row, i, c) {
    const own = row.s === c, [a, b] = vals(row), x = c === 1 ? a : b;
    const val = own ? row.v : fmt(x), cls = own ? (isNaN(x) && x !== null ? 'is-invalid' : '') : (x !== null && !isNaN(x) ? 'rc-calc' : '');
    return `<input data-i="${i}" data-c="${c}" class="form-control form-control-sm text-end ${cls}" value="${esc(val)}" inputmode="decimal" autocomplete="off" aria-label="${i + 1}번째 줄 ${esc(names()[c - 1])}">`;
  }
  const rowHTML = (row, i) => `<tr><td class="rc-n">${i + 1}</td><td>${cellHTML(row, i, 1)}</td><td>${cellHTML(row, i, 2)}</td><td class="rc-x"><button type="button" class="btn btn-sm btn-link text-body-secondary px-1" data-del="${i}" aria-label="${i + 1}번째 줄 지우기" title="이 줄 지우기">×</button></td></tr>`;
  const tb = $('rc-rows');
  function renderRows() {
    while (state.rows.length < target()) state.rows.push({ v: '', s: 1 });
    while (state.rows.length > target()) state.rows.pop();
    tb.innerHTML = state.rows.map(rowHTML).join('');
  }
  /* 입력 중에는 줄을 늘리기만 하고, 칸을 벗어날 때 남는 빈 줄을 정리 */
  function grow() { while (state.rows.length < target()) { const i = state.rows.length; state.rows.push({ v: '', s: 1 }); tb.insertAdjacentHTML('beforeend', rowHTML(state.rows[i], i)); } }
  function trim() {
    const a = document.activeElement;
    while (state.rows.length > target()) { const i = state.rows.length - 1; if (a && a.dataset && +a.dataset.i === i) break; state.rows.pop(); tb.lastElementChild.remove(); }
  }
  function updateRow(i) {
    const row = state.rows[i], tr = tb.children[i]; if (!tr) return;
    const [a, b] = vals(row);
    [[1, a], [2, b]].forEach(([c, x]) => {
      const el = tr.querySelector(`[data-c="${c}"]`);
      el.classList.remove('is-invalid', 'rc-calc');
      if (row.s === c) { if (isNaN(x) && x !== null) el.classList.add('is-invalid'); }
      else { el.value = fmt(x); if (x !== null && !isNaN(x)) el.classList.add('rc-calc'); }
    });
  }
  function sums() {
    let s1 = 0, s2 = 0;  // 못 읽은 칸이 있는 줄은 빼고 더한다
    for (const row of state.rows) {
      if (!filled(row)) continue; const [a, b] = vals(row);
      if (isNaN(a) || isNaN(b) || a === null || b === null) continue;
      s1 += a; s2 += b;
    }
    $('rc-s1').textContent = fmt(Number(s1.toFixed(10)));
    const k1 = kor(s1); $('rc-s1k').textContent = k1 ? `( ${k1} )` : ''; $('rc-s2').textContent = fmt(Number(s2.toFixed(10)));
  }
  function labels() {
    const [n1, n2] = names();
    $('rc-h1').textContent = n1; $('rc-h2').textContent = n2;
    const r = rate(), h = $('rc-hint');
    h.classList.toggle('text-danger', !r); h.classList.toggle('text-body-secondary', !!r);
    if (!r) { h.textContent = '기준 시세 두 칸에 0이 아닌 숫자를 넣어 주세요. 그동안은 줄을 환산하거나 합계를 내지 않아요.'; return; }
    const old = state.dec; state.dec = Math.max(state.dec, 6);
    h.textContent = `${n1} 1 → ${n2} ${fmt(r.b / r.a)} · ${n2} 1 → ${n1} ${fmt(r.a / r.b)}`;
    state.dec = old;
  }
  function all() { labels(); renderRows(); sums(); store(); }
  function showBase() { const b = base(); $('rc-r1').value = b.r1; $('rc-r2').value = b.r2; }
  function fillServers() {
    if (!servers.includes(state.server)) state.server = servers[0] || '';
    $('rc-server').innerHTML = servers.map(s => `<option${s === state.server ? ' selected' : ''}>${esc(s)}</option>`).join('');
  }
  const status = t => { $('rc-status').textContent = t; };

  /* 서버 값 — 처음 열 때 한 번 받고, 기준값을 고치면 잠깐 뒤 그 서버 값만 올린다 */
  function load() {
    if (loaded) return; loaded = true;
    fetch(url, { credentials: 'same-origin' }).then(r => r.ok ? r.json() : Promise.reject(r)).then(d => {
      servers = d.servers || []; fillServers();
      for (const s of servers) if (!(pending && pending.server === s)) {
        if (d.bases && d.bases[s]) state.bases[s] = d.bases[s]; else delete state.bases[s];
      }
      showBase(); all();
    }).catch(() => { loaded = false; status('서버 기준값을 못 불러왔어요'); });
  }
  function flush() {
    clearTimeout(saveTimer); if (!pending) return;
    const body = pending; pending = null; status('저장 중…');
    fetch(url, { method: 'POST', credentials: 'same-origin', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      .then(r => { status(r.ok ? `${body.server} 기준값을 저장했어요` : '기준값을 저장하지 못했어요'); })
      .catch(() => status('기준값을 저장하지 못했어요'));
  }
  function rateInput() {
    state.bases[state.server] = { r1: $('rc-r1').value, r2: $('rc-r2').value };
    labels(); renderRows(); sums(); store();
    clearTimeout(saveTimer);
    if (!state.server || !rate()) { pending = null; status(''); return; }
    pending = { server: state.server, r1: $('rc-r1').value, r2: $('rc-r2').value };
    status(''); saveTimer = setTimeout(flush, 700);
  }
  $('rc-r1').addEventListener('input', rateInput);
  $('rc-r2').addEventListener('input', rateInput);
  $('rc-server').addEventListener('change', e => { flush(); state.server = e.target.value; status(''); showBase(); all(); });
  ['n1', 'n2'].forEach(k => $('rc-' + k).addEventListener('input', e => { state[k] = e.target.value; labels(); renderRows(); store(); }));
  $('rc-dec').addEventListener('change', e => { state.dec = +e.target.value; all(); });
  window.addEventListener('pagehide', flush);

  /* 가운데 줄 입력 */
  tb.addEventListener('input', e => {
    const el = e.target; if (!el.dataset.c) return; const i = +el.dataset.i, c = +el.dataset.c;
    state.rows[i] = { v: el.value, s: c }; touched(); updateRow(i); grow(); sums(); store();
  });
  tb.addEventListener('focusout', () => setTimeout(trim, 0));
  tb.addEventListener('keydown', e => {
    const el = e.target; if (!el.dataset.c) return; const i = +el.dataset.i, c = el.dataset.c;
    const go = j => { const t = tb.querySelector(`input[data-i="${j}"][data-c="${c}"]`); if (t) { e.preventDefault(); t.focus(); t.select(); } };
    if (e.key === 'Enter' || e.key === 'ArrowDown') go(i + 1); else if (e.key === 'ArrowUp') go(i - 1);
  });
  tb.addEventListener('click', e => { const b = e.target.closest('[data-del]'); if (!b) return; touched(); state.rows.splice(+b.dataset.del, 1); renderRows(); sums(); store(); });
  function touched() { if (prev) { prev = null; $('rc-undo').hidden = true; } }
  $('rc-clear').onclick = () => { if (!state.rows.some(filled)) return; const keep = JSON.stringify(state.rows); touched(); prev = keep; state.rows = []; renderRows(); sums(); store(); $('rc-undo').hidden = false; };
  $('rc-undo').onclick = () => { if (!prev) return; state.rows = JSON.parse(prev); prev = null; $('rc-undo').hidden = true; renderRows(); sums(); store(); };

  /* 창 열기·닫기·옮기기 — 열어 둔 채 다른 페이지로 가면 그 자리에 다시 연다.
     좁은 화면(메뉴가 접히는 너비)에서는 모달로 열어 바깥을 누르거나 뒤로 가기로 닫고, 옮기지 않는다 */
  const narrow = matchMedia('(max-width: 991.98px)'), modal = () => box.matches(':modal');
  function place() {
    if (modal() || !state.pos) { box.style.inset = ''; return; }
    const w = box.offsetWidth, h = box.offsetHeight;
    const left = Math.min(Math.max(0, state.pos.left), Math.max(0, innerWidth - w));
    const top = Math.min(Math.max(0, state.pos.top), Math.max(0, innerHeight - Math.min(h, 120)));
    box.style.left = left + 'px'; box.style.top = top + 'px'; box.style.right = 'auto'; box.style.bottom = 'auto';
  }
  function setOpen(open) {
    state.open = open; store();
    if (open && !box.open) { if (narrow.matches) box.showModal(); else box.open = true; }  // show()는 페이지를 열 때마다 포커스를 가져가서 쓰지 않는다
    else if (!open && box.open) box.close();
    if (open) { load(); place(); }
    else flush();
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-rate-calc-open]'); if (!b) return;
    const side = b.closest('.offcanvas.show');  // 좁은 화면의 메뉴는 닫고 창을 보인다
    if (side && window.bootstrap) bootstrap.Offcanvas.getOrCreateInstance(side).hide();
    setOpen(!box.open); if (box.open && !modal()) $('rc-r1').focus();  // 모달에서는 화면 키보드가 창을 가리지 않게 둔다
  });
  box.querySelector('[data-rc-close]').addEventListener('click', () => setOpen(false));
  box.addEventListener('keydown', e => { if (e.key === 'Escape') setOpen(false); });
  box.addEventListener('close', () => { if (!box.open && state.open) setOpen(false); });  // 뒤로 가기로 닫힌 경우
  const outside = e => { const r = box.getBoundingClientRect(); return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom; };
  let pressedOutside = false;  // 안에서 누른 채 밖으로 끌어 뗀 것은 닫지 않는다
  box.addEventListener('pointerdown', e => { pressedOutside = modal() && outside(e); });
  box.addEventListener('click', e => { if (pressedOutside && outside(e)) setOpen(false); });
  const head = box.querySelector('[data-rc-drag]');
  head.addEventListener('pointerdown', e => {
    if (modal() || e.button !== 0 || e.target.closest('button, input, select')) return;
    const r = box.getBoundingClientRect(), dx = e.clientX - r.left, dy = e.clientY - r.top;
    head.setPointerCapture(e.pointerId);
    const move = ev => { state.pos = { left: ev.clientX - dx, top: ev.clientY - dy }; place(); };
    const up = () => { head.removeEventListener('pointermove', move); head.removeEventListener('pointerup', up); head.removeEventListener('pointercancel', up); store(); };
    head.addEventListener('pointermove', move); head.addEventListener('pointerup', up); head.addEventListener('pointercancel', up);
  });
  window.addEventListener('resize', () => { if (box.open) place(); });

  $('rc-n1').value = state.n1; $('rc-n2').value = state.n2; $('rc-dec').value = String(state.dec);
  servers = state.server ? [state.server] : []; fillServers(); showBase(); all();
  if (state.open) setOpen(true);
})();
