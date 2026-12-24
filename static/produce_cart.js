// 생산 담기 목록(localStorage)을 관리하고 레시피 페이지 담기 버튼·네비 개수·생산 담기 페이지 검색/빼기를 처리
// 목록은 "레시피 id:제작 횟수" 문자열 배열(변성연금은 id 앞에 t를 붙인다). 생산 담기 페이지에서는 URL(items=, count_<id>=)이 기준이고 목록이
// URL을 따라간다. 로그인 사용자는 static/user_state.js로 계정에도 저장한다.
(function () {
  var KEY = 'dho-produce';
  var script = document.currentScript;
  window.DHOState.sync(KEY);  // 로그인 사용자면 계정 목록과 브라우저 목록 중 최신 쪽으로 맞춤
  var produceUrl = script.dataset.produceUrl;
  var searchUrl = script.dataset.searchUrl;

  function load() {
    try {
      var list = JSON.parse(localStorage.getItem(KEY) || '[]');
      return Array.isArray(list) ? list : [];
    } catch (e) { return []; }
  }
  function save(list) {
    var before = null;
    try { before = localStorage.getItem(KEY); localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {}
    window.DHOState.changed(KEY, before, list);  // 로그인 사용자면 계정에도 저장
  }
  // GA4 이벤트 — gtag는 공개 페이지에만 있다(plan-ga4-events.md)
  function track(id, name) {
    if (window.gtag) gtag('event', 'produce_add', { recipe_id: id, recipe_name: name });
  }
  function idOf(entry) { return String(entry).split(':')[0]; }
  function pageUrl(list) {
    if (!list.length) return produceUrl;
    var params = new URLSearchParams();
    params.set('items', list.map(idOf).join(','));
    list.forEach(function (entry) {
      var count = String(entry).split(':')[1];
      if (count && count !== '1') params.set('count_' + idOf(entry), count);
    });
    return produceUrl + '?' + params.toString();
  }

  function renderCount() {
    var n = load().length;
    document.querySelectorAll('[data-produce-count]').forEach(function (el) {
      el.textContent = n;
      el.hidden = !n;
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    // 레시피 페이지: 생산 담기 / 빼기 토글
    document.querySelectorAll('[data-produce-toggle]').forEach(function (btn) {
      var id = btn.dataset.produceToggle;
      function index(list) { return list.map(idOf).indexOf(id); }
      function render() {
        var inList = index(load()) !== -1;
        btn.textContent = inList ? '생산에서 빼기' : '생산 담기';
        btn.classList.toggle('btn-primary', inList);
        btn.classList.toggle('btn-secondary', !inList);
      }
      btn.addEventListener('click', function () {
        var list = load();
        var i = index(list);
        if (i === -1) { list.push(id + ':1'); track(id, btn.dataset.name); } else list.splice(i, 1);
        save(list);
        render();
        renderCount();
      });
      render();
    });

    var page = document.getElementById('produce-cart-page');
    if (page && page.closest('[data-saved-snapshot], [data-share-snapshot]')) page = null;  // 저장·공유 화면: 작업 목록을 건드리지 않음
    if (page) {
      var entries = JSON.parse(page.dataset.entries);
      var ids = entries.map(idOf);
      if (!new URLSearchParams(location.search).has('items')) {
        var stored = load();
        if (stored.length) { location.replace(pageUrl(stored)); return; }
      } else {
        save(entries);  // 없는 레시피/잘못된 id는 서버가 이미 걸러냄
      }

      // 빼기/추가는 화면의 다른 입력(아직 재계산하지 않은 값 포함)을 그대로 두고 items·count_만 바꾼다
      function goWith(newIds, removed) {
        var params = new URLSearchParams(new FormData(page));
        if (removed) params.delete('count_' + removed);
        if (!newIds.length) { save([]); location.href = produceUrl; return; }
        params.set('items', newIds.join(','));
        save(newIds.map(function (id) {
          var count = params.get('count_' + id);
          return id + ':' + (count || '1');
        }));
        location.href = produceUrl + '?' + params.toString();
      }
      document.querySelectorAll('[data-produce-remove]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var id = btn.dataset.produceRemove;
          goWith(ids.filter(function (k) { return k !== id; }), id);
        });
      });
      var clear = document.querySelector('[data-produce-clear]');
      if (clear) clear.addEventListener('click', function () { goWith([]); });

      var input = document.getElementById('produce-cart-search');
      var box = document.getElementById('produce-cart-search-results');
      var timer = null, seq = 0;
      input.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') e.preventDefault();  // 검색창 엔터로 계산 폼이 제출되지 않게
      });
      input.addEventListener('input', function () {
        clearTimeout(timer);
        var q = input.value.trim();
        if (!q) { box.hidden = true; return; }
        timer = setTimeout(function () {
          var mine = ++seq;
          fetch(searchUrl + '?category=recipe,transmutation&q=' + encodeURIComponent(q))
            .then(function (r) { return r.json(); })
            .then(function (data) {
              if (mine !== seq) return;  // 늦게 도착한 이전 검색 결과는 버림
              box.replaceChildren();
              data.results.forEach(function (it) {
                var id = (it.key.indexOf('transmutation:') === 0 ? 't' : '') + it.key.split(':')[1];
                var added = ids.indexOf(id) !== -1;
                var b = document.createElement('button');
                b.type = 'button';
                b.className = 'list-group-item list-group-item-action d-flex justify-content-between align-items-center gap-2';
                b.disabled = added;
                var name = document.createElement('span');
                name.textContent = it.name;
                var tag = document.createElement('span');
                tag.className = 'badge text-bg-secondary fw-normal';
                tag.textContent = added ? '담김' : it.category_label;
                b.append(name, tag);
                b.addEventListener('click', function () { track(id, it.name); goWith(ids.concat(id)); });
                box.append(b);
              });
              if (!data.results.length) {
                var empty = document.createElement('div');
                empty.className = 'list-group-item small text-body-secondary';
                empty.textContent = '결과 없음';
                box.append(empty);
              }
              box.hidden = false;
            });
        }, 250);
      });
      document.addEventListener('click', function (e) {
        if (!box.contains(e.target) && e.target !== input) box.hidden = true;
      });
    }

    renderCount();
  });
})();
