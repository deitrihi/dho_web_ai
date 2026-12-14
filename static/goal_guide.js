// 목표 공략 체크 목록(plan-goal-guide.md) — 완료한 단계(category:id)를 localStorage(로그인하면 계정)에 저장하고,
// 체크하면 그 단계의 선행도 모두 완료, 해제하면 그 단계에 기대는 뒤 단계도 해제한다. 요약(남은 단계·필요 스킬·기타 조건·지금 할 일)은
// 남은 단계 기준으로 다시 그린다. 완료 목록은 목표와 상관없이 하나라 다른 목표 공략에서도 같은 퀘스트·발견물은 완료로 보인다.
(function () {
  var KEY = 'dho-goal-done';
  var HIDE_KEY = 'dho-goal-hide-done';
  var MAX = 500;  // /me/state 한도
  var dataEl = document.getElementById('goal-steps');
  if (!dataEl) return;
  var steps = JSON.parse(dataEl.textContent);
  var byKey = {};
  var dependents = {};
  steps.forEach(function (s) {
    byKey[s.key] = s;
    s.deps.forEach(function (d) { (dependents[d] = dependents[d] || []).push(s.key); });
  });
  var items = Array.prototype.slice.call(document.querySelectorAll('[data-goal-step]'));
  var hide = document.querySelector('[data-goal-hide]');

  if (window.DHOState) window.DHOState.sync(KEY);
  function load() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || '[]');
      return Array.isArray(v) ? v : [];
    } catch (e) { return []; }
  }
  var doneList = load();
  var done = {};
  doneList.forEach(function (k) { done[k] = true; });

  function save() {
    // 예전 순서를 지키고 새로 끝낸 것을 뒤에 붙인다 — 한도를 넘으면 오래된 것부터 버린다
    var keep = doneList.filter(function (k) { return done[k]; });
    Object.keys(done).forEach(function (k) { if (done[k] && keep.indexOf(k) === -1) keep.push(k); });
    doneList = keep.slice(-MAX);
    var before = null;
    try {
      before = localStorage.getItem(KEY);
      localStorage.setItem(KEY, JSON.stringify(doneList));
    } catch (e) {}
    if (window.DHOState) window.DHOState.changed(KEY, before, doneList);
  }

  function walk(start, next, fn) {
    var seen = {};
    var stack = [start];
    while (stack.length) {
      var k = stack.pop();
      if (seen[k]) continue;
      seen[k] = true;
      fn(k);
      (next(k) || []).forEach(function (n) { stack.push(n); });
    }
  }
  function setDone(key, on) {
    if (on) walk(key, function (k) { return byKey[k] ? byKey[k].deps : []; }, function (k) { done[k] = true; });
    else walk(key, function (k) { return dependents[k]; }, function (k) { delete done[k]; });
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function link(href, text) {
    var a = el('a', null, text);
    a.href = href;
    return a;
  }
  function fill(target, nodes, empty, emptyTag) {
    target.textContent = '';
    if (!nodes.length) {
      var e;
      if (emptyTag === 'tr') {  // 표 안에서는 tr에 글자를 직접 넣지 않고 칸 하나로 합친다
        e = el('tr');
        var td = el('td', 'text-body-secondary', empty);
        td.colSpan = 3;
        e.appendChild(td);
      } else {
        e = el('li', 'text-body-secondary', empty);
      }
      target.appendChild(e);
      return;
    }
    nodes.forEach(function (n) { target.appendChild(n); });
  }

  function renderSummary() {
    var left = steps.filter(function (s) { return !done[s.key]; });
    document.querySelector('[data-goal-left]').textContent = left.length;
    var pct = steps.length ? Math.round((steps.length - left.length) * 100 / steps.length) : 100;
    document.querySelector('[data-goal-bar]').style.width = pct + '%';
    var counts = {};
    var order = [];
    left.forEach(function (s) {
      if (!counts[s.kind]) { counts[s.kind] = 0; order.push(s.kind); }
      counts[s.kind]++;
    });
    document.querySelector('[data-goal-counts]').textContent =
      order.map(function (k) { return k + ' ' + counts[k]; }).join(' · ');

    var ready = left.filter(function (s) { return s.deps.every(function (d) { return done[d]; }); });
    fill(document.querySelector('[data-goal-ready]'), ready.map(function (s) {
      var li = el('li');
      li.appendChild(link('#goal-step-' + s.no, s.no + '. ' + s.name));
      li.appendChild(document.createTextNode(' '));
      li.appendChild(el('span', 'text-body-secondary', s.kind));
      return li;
    }), '모두 끝났습니다');

    var skills = {};
    var skillOrder = [];
    left.forEach(function (s) {
      s.skills.forEach(function (sk) {
        var cur = skills[sk.skill];
        if (!cur) skillOrder.push(sk.skill);
        if (!cur || (sk.level || 0) > (cur.level || 0)) skills[sk.skill] = { sk: sk, step: s.name, level: sk.level };
      });
    });
    var rows = skillOrder.map(function (k) { return skills[k]; }).sort(function (a, b) {
      return (b.level || 0) - (a.level || 0) || a.sk.name.localeCompare(b.sk.name);
    });
    fill(document.querySelector('[data-goal-skills]'), rows.map(function (r) {
      var tr = el('tr');
      var td = el('td');
      td.appendChild(r.sk.url ? link(r.sk.url, r.sk.name) : document.createTextNode(r.sk.name));  // 공개 화면은 스킬 링크 없음
      tr.appendChild(td);
      tr.appendChild(el('td', 'text-end', r.level ? String(r.level) : '–'));
      tr.appendChild(el('td', null, r.step));
      return tr;
    }), '없음', 'tr');

    var conds = {};
    var condOrder = [];
    left.forEach(function (s) {
      s.conds.forEach(function (c) {
        var k = c.kind + '\u0000' + c.text;
        if (!conds[k]) { conds[k] = { c: c, steps: [] }; condOrder.push(k); }
        conds[k].steps.push(s.name);
      });
    });
    fill(document.querySelector('[data-goal-conds]'), condOrder.map(function (k) {
      var li = el('li');
      li.appendChild(el('span', 'fw-semibold', conds[k].c.kind));
      li.appendChild(document.createTextNode(' ' + conds[k].c.text + ' '));
      li.appendChild(el('span', 'text-body-secondary', '(' + conds[k].steps.join(', ') + ')'));
      return li;
    }), '없음');
  }

  function render() {
    var hideDone = hide && hide.checked;
    items.forEach(function (li) {
      var key = li.dataset.goalStep;
      var s = byKey[key];
      var isDone = !!done[key];
      li.querySelector('[data-goal-check]').checked = isDone;
      li.classList.toggle('goal-done', isDone);
      li.classList.toggle('d-none', isDone && hideDone);
      var ready = !isDone && s.deps.every(function (d) { return done[d]; });
      li.classList.toggle('goal-ready', ready);
      li.querySelector('[data-goal-next]').classList.toggle('d-none', !ready);
    });
    renderSummary();
  }

  items.forEach(function (li) {
    li.querySelector('[data-goal-check]').addEventListener('change', function (e) {
      setDone(li.dataset.goalStep, e.target.checked);
      save();
      render();
    });
  });
  if (hide) {
    try { hide.checked = localStorage.getItem(HIDE_KEY) === '1'; } catch (e) {}
    hide.addEventListener('change', function () {
      try { localStorage.setItem(HIDE_KEY, hide.checked ? '1' : '0'); } catch (e) {}
      render();
    });
  }
  document.querySelector('[data-goal-reset]').addEventListener('click', function () {
    if (!window.confirm('이 목표의 체크를 모두 해제할까요? (다른 목표 공략에서도 같은 단계가 해제됩니다)')) return;
    steps.forEach(function (s) { delete done[s.key]; });
    save();
    render();
  });
  render();
})();
