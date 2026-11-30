// 생산 페이지의 도시 선택 팝업 — 빠른 선택 버튼, 검색, 목록 클릭으로 값을 넣는다(계산은 재계산 버튼으로)
(function () {
  var modalEl = document.getElementById('city-picker-modal');
  if (!modalEl) return;
  var title = modalEl.querySelector('[data-city-title]');
  var search = modalEl.querySelector('[data-city-search]');
  var clear = modalEl.querySelector('[data-city-clear]');
  var empty = modalEl.querySelector('[data-city-empty]');
  var items = Array.from(modalEl.querySelectorAll('[data-city-item]'));
  var quicks = Array.from(modalEl.querySelectorAll('[data-city-quick]'));
  var trigger = null;

  function filter() {
    var q = search.value.trim().toLowerCase();
    var shown = 0;
    items.forEach(function (b) {
      var match = !q || b.dataset.search.toLowerCase().indexOf(q) !== -1;
      b.hidden = !match;
      if (match) shown++;
    });
    empty.hidden = shown > 0;
  }

  function choose(value) {
    var input = trigger.previousElementSibling;
    bootstrap.Modal.getOrCreateInstance(modalEl).hide();
    if (input.value === value) return;
    input.value = value;
    trigger.textContent = value ? value + (trigger.dataset.suffix || '') : trigger.dataset.emptyLabel;
    input.dispatchEvent(new Event('change', { bubbles: true }));
  }

  document.addEventListener('click', function (e) {
    var open = e.target.closest('[data-city-picker]');
    if (!open) return;
    trigger = open;
    var current = open.previousElementSibling.value;
    title.textContent = open.dataset.title;
    clear.textContent = open.dataset.emptyLabel;
    clear.classList.toggle('active', !current);
    search.value = '';
    filter();
    items.concat(quicks).forEach(function (b) {
      b.classList.toggle('active', b.dataset.city === current);
    });
    bootstrap.Modal.getOrCreateInstance(modalEl).show();
  });

  modalEl.addEventListener('shown.bs.modal', function () {
    search.focus();
    var active = items.find(function (b) { return b.classList.contains('active'); });
    if (active) active.scrollIntoView({ block: 'center' });
  });

  modalEl.addEventListener('click', function (e) {
    var picked = e.target.closest('[data-city]');
    if (picked) choose(picked.dataset.city);
    else if (e.target.closest('[data-city-clear]')) choose('');
  });

  search.addEventListener('input', filter);
  // 팝업이 계산 폼 안에 있어서 Enter가 폼을 제출하지 않게 막고, 검색 결과 첫 도시를 고른다
  search.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    var first = items.find(function (b) { return !b.hidden; });
    if (first) choose(first.dataset.city);
  });
})();
