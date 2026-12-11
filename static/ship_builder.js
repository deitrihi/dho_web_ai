// 선박 빌더의 그레이드 보너스·강화 슬롯 고르기 — 최종 그레이드에 맞춰 보너스 칸을 보이고, '강화 추가'로 줄을 더하고, 슬롯마다 넣을 수 있는 재료만 팝업에 보인다. 넣은 재료로 강화 결과(기대값 합·재료 개수)를 바로 고친다. 고른 값은 주소(grade·bonus·add·slots)에 남긴다
(function () {
  // 소수 한 자리까지, 천 단위 쉼표(기대값은 중간값이라 .5가 나온다)
  function fmt(n) { return (Math.round(n * 10) / 10).toLocaleString('ko-KR', { maximumFractionDigits: 1 }); }

  function init(query) {
    var root = document.querySelector('[data-ship-builder]');
    if (!root) return;
    var grade = root.querySelector('[data-grade]');
    var bonusBoxes = Array.from(root.querySelectorAll('[data-bonus-grade]'));
    var body = root.querySelector('[data-enhance-rows]');
    var rowTemplate = root.querySelector('[data-enhance-template]');
    var base = parseInt(body.dataset.base, 10) || 0;
    function slots() { return Array.from(body.querySelectorAll('[data-slot]')); }
    function added() { return body.children.length - base; }
    var modalEl = root.querySelector('#sb-material-modal');
    var title = modalEl.querySelector('[data-material-title]');
    var search = modalEl.querySelector('[data-material-search]');
    var empty = modalEl.querySelector('[data-material-empty]');
    var items = Array.from(modalEl.querySelectorAll('[data-material]'));
    var byId = {};
    items.forEach(function (b) { byId[b.dataset.material] = b; });
    var trigger = null;

    function showBonuses() {
      var g = parseInt(grade.value, 10) || 0;
      bonusBoxes.forEach(function (box) { box.hidden = g < parseInt(box.dataset.bonusGrade, 10); });
    }

    function setSlot(btn, id) {
      var m = id && byId[id];
      btn.dataset.value = m ? id : '';
      btn.textContent = m ? m.dataset.name : btn.dataset.label + ' 선택';
      btn.title = m ? m.dataset.perf : '';
      btn.classList.toggle('btn-outline-secondary', !m);
      btn.classList.toggle('btn-outline-primary', !!m);
    }

    function addRow() {
      body.appendChild(rowTemplate.content.cloneNode(true));
      var label = body.lastElementChild.querySelector('[data-row-label]');
      label.textContent = '강화 ' + body.children.length;
    }

    function relabel() {
      Array.from(body.children).forEach(function (tr, i) { tr.querySelector('[data-row-label]').textContent = '강화 ' + (i + 1); });
    }

    // 주소: grade=6&bonus=12,,3&add=2&slots=5,,8,... (보너스는 1·3·6G 순서, add는 '강화 추가'로 더한 줄 수, 슬롯은 줄 순서로 4칸씩)
    function save() {
      var p = new URLSearchParams(location.search);
      var g = grade.value;
      var bonus = bonusBoxes.filter(function (b) { return !b.hidden; })
        .map(function (b) { return b.querySelector('[data-bonus]').value; });
      var sl = slots().map(function (b) { return b.dataset.value || ''; });
      g ? p.set('grade', g) : p.delete('grade');
      bonus.some(Boolean) ? p.set('bonus', bonus.join(',').replace(/,+$/, '')) : p.delete('bonus');
      added() > 0 ? p.set('add', added()) : p.delete('add');
      sl.some(Boolean) ? p.set('slots', sl.join(',').replace(/,+$/, '')) : p.delete('slots');
      var q = p.toString().replace(/%2C/g, ',');  // 쉼표는 읽기 쉽게 그대로
      try { history.replaceState(null, '', location.pathname + (q ? '?' + q : '')); } catch (e) { /* 미리보기 등 */ }
      update();
    }

    // 강화 결과: 성능마다 넣은 재료의 기대값을 더하고(상한을 넘으면 빨갛게, 자르지 않음), 재료는 처음 넣은 순서로 개수를 센다
    function update() {
      var gain = {}, counts = [], seen = {};
      slots().forEach(function (b) {
        var m = b.dataset.value && byId[b.dataset.value];
        if (!m) return;
        var exp = JSON.parse(m.dataset.expect || '{}');
        Object.keys(exp).forEach(function (k) { gain[k] = (gain[k] || 0) + exp[k]; });
        if (!(m.dataset.material in seen)) { seen[m.dataset.material] = counts.length; counts.push([m.dataset.name, 0]); }
        counts[seen[m.dataset.material]][1]++;
      });
      root.querySelectorAll('[data-gain]').forEach(function (td) {
        var g = gain[td.dataset.gain] || 0;
        var over = td.dataset.cap !== '' && g > parseFloat(td.dataset.cap);
        td.textContent = (g > 0 ? '+' : '') + fmt(g);
        td.classList.toggle('text-danger', over);
        td.classList.toggle('fw-bold', over);
        td.title = over ? '강화 상한 ' + fmt(parseFloat(td.dataset.cap)) + '을 넘음' : '';
      });
      root.querySelectorAll('[data-total]').forEach(function (td) {
        td.textContent = td.dataset.base === '' ? '–' : fmt(parseFloat(td.dataset.base) + (gain[td.dataset.total] || 0));
      });
      var list = root.querySelector('[data-material-counts]');
      list.innerHTML = '';
      counts.forEach(function (c) {
        var li = document.createElement('li');
        li.textContent = c[0] + ' × ' + c[1];
        list.appendChild(li);
      });
      root.querySelector('[data-material-counts-empty]').hidden = counts.length > 0;
    }

    // query: 주소 대신 쓸 쿼리 문자열(미리보기용). 없으면 지금 주소
    function restore() {
      var p = new URLSearchParams(typeof query === 'string' ? query : location.search);
      if (p.get('grade') && grade.querySelector('option[value="' + p.get('grade') + '"]')) grade.value = p.get('grade');
      showBonuses();
      (p.get('bonus') || '').split(',').forEach(function (v, i) {
        var sel = bonusBoxes[i] && bonusBoxes[i].querySelector('[data-bonus]');
        if (sel && v && sel.querySelector('option[value="' + v + '"]')) sel.value = v;
      });
      var extra = Math.min(parseInt(p.get('add'), 10) || 0, 100);
      for (var n = 0; n < extra; n++) addRow();
      var sl = (p.get('slots') || '').split(',');
      slots().forEach(function (b, i) {
        var m = byId[sl[i]];
        setSlot(b, m && b.dataset.kinds.split(',').indexOf(m.dataset.kind) !== -1 ? sl[i] : '');
      });
      update();
    }

    function filter() {
      var q = search.value.trim().toLowerCase();
      var kinds = trigger ? trigger.dataset.kinds.split(',') : [];
      var shown = 0;
      items.forEach(function (b) {
        var ok = kinds.indexOf(b.dataset.kind) !== -1 && (!q || b.dataset.name.toLowerCase().indexOf(q) !== -1);
        b.hidden = !ok;
        if (ok) shown++;
      });
      empty.hidden = shown > 0;
    }

    grade.addEventListener('change', function () { showBonuses(); save(); });
    bonusBoxes.forEach(function (b) { b.querySelector('[data-bonus]').addEventListener('change', save); });
    body.addEventListener('click', function (e) {
      var b = e.target.closest('[data-slot]');
      var rm = e.target.closest('[data-row-remove]');
      if (rm) { rm.closest('tr').remove(); relabel(); save(); return; }
      if (!b) return;
      trigger = b;
      title.textContent = b.dataset.label + ' 재료 선택';
      search.value = '';
      filter();
      bootstrap.Modal.getOrCreateInstance(modalEl).show();
    });
    root.querySelector('[data-enhance-add]').addEventListener('click', function () { addRow(); save(); });
    search.addEventListener('input', filter);
    function choose(id) {
      bootstrap.Modal.getOrCreateInstance(modalEl).hide();
      if (trigger) { setSlot(trigger, id); save(); }
    }
    items.forEach(function (b) { b.addEventListener('click', function () { choose(b.dataset.material); }); });
    modalEl.querySelector('[data-material-clear]').addEventListener('click', function () { choose(''); });
    restore();
  }

  window.shipBuilderInit = init;  // 미리보기처럼 화면을 바꿔 끼운 뒤 다시 부를 수 있게
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
