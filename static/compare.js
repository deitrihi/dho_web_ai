// 비교 목록(localStorage)을 관리하고 상세 페이지 담기 버튼·네비 개수·비교 페이지 검색/빼기를 처리
// 목록은 "category:item_id" 문자열 배열. 비교 페이지에서는 URL(items=...)이 기준이고 목록이
// URL을 따라간다. 로그인 사용자는 static/user_state.js로 계정에도 저장한다.
(function () {
  var KEY = 'dho-compare';
  var script = document.currentScript;
  window.DHOState.sync(KEY);  // 로그인 사용자면 계정 목록과 브라우저 목록 중 최신 쪽으로 맞춤
  var compareUrl = script.dataset.compareUrl;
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
  // 비교 페이지에서 고른 선박 재질 {선박 id: 재질 id} (URL materials=...). 다른 페이지에선 비어 있음
  var materials = {};
  (new URLSearchParams(location.search).get('materials') || '').split(',').forEach(function (part) {
    var p = part.split(':');
    if (p.length === 2) materials[p[0]] = p[1];
  });
  function pageUrl(list) {
    if (!list.length) return compareUrl;
    var mat = Object.keys(materials).filter(function (id) { return list.indexOf('ship:' + id) !== -1; })
      .map(function (id) { return id + ':' + materials[id]; });
    return compareUrl + '?items=' + list.join(',') + (mat.length ? '&materials=' + mat.join(',') : '');
  }
  // GA4 이벤트 — gtag는 공개 페이지에만 있다(plan-ga4-events.md)
  function track(key, name, categoryLabel) {
    if (window.gtag) gtag('event', 'compare_add', { item_key: key, item_name: name, item_category: categoryLabel });
  }
  function go(list) {
    save(list);
    location.href = pageUrl(list);
  }

  function renderCount() {
    var n = load().length;
    document.querySelectorAll('[data-compare-count]').forEach(function (el) {
      el.textContent = n;
      el.hidden = !n;
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    // 상세 페이지: 비교에 담기 / 빼기 토글
    document.querySelectorAll('[data-compare-toggle]').forEach(function (btn) {
      var key = btn.dataset.compareToggle;
      function render() {
        var inList = load().indexOf(key) !== -1;
        btn.textContent = inList ? '비교에서 빼기' : '비교에 담기';
        btn.classList.toggle('btn-primary', inList);
        btn.classList.toggle('btn-secondary', !inList);
      }
      btn.addEventListener('click', function () {
        var list = load();
        var i = list.indexOf(key);
        if (i === -1) { list.push(key); track(key, btn.dataset.name, btn.dataset.categoryLabel); } else list.splice(i, 1);
        save(list);
        render();
        renderCount();
      });
      render();
    });

    // 목록 페이지: 체크한 항목만으로 비교 목록을 바꾸고(전에 담긴 목록은 지움) 비교 페이지로. 체크가 없으면 버튼을 끈다
    var replaceBtn = document.querySelector('[data-compare-replace]');
    if (replaceBtn) {
      var checks = Array.prototype.slice.call(document.querySelectorAll('[data-compare-check]'));
      var checked = function () { return checks.filter(function (c) { return c.checked; }); };
      var renderReplace = function () { replaceBtn.disabled = !checked().length; };
      checks.forEach(function (c) { c.addEventListener('change', renderReplace); });
      renderReplace();
      replaceBtn.addEventListener('click', function () {
        go(checked().map(function (c) { return c.value; }));
      });
    }

    var page = document.getElementById('compare-page');
    if (page && page.closest('[data-saved-snapshot], [data-share-snapshot]')) page = null;  // 저장·공유 화면: 작업 목록을 건드리지 않음
    if (page) {
      var keys = JSON.parse(page.dataset.keys);
      if (!new URLSearchParams(location.search).has('items')) {
        var stored = load();
        if (stored.length) { location.replace(pageUrl(stored)); return; }
      } else {
        save(keys);  // 없는 항목/잘못된 키는 서버가 이미 걸러냄
      }

      document.querySelectorAll('[data-compare-remove]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          go(keys.filter(function (k) { return k !== btn.dataset.compareRemove; }));
        });
      });
      document.querySelectorAll('[data-compare-material]').forEach(function (sel) {
        sel.addEventListener('change', function () {
          var id = sel.dataset.compareMaterial;
          if (sel.value === sel.dataset.original) delete materials[id]; else materials[id] = sel.value;
          go(keys);
        });
      });
      var clear = document.querySelector('[data-compare-clear]');
      if (clear) clear.addEventListener('click', function () { go([]); });

      var input = document.getElementById('compare-search');
      var box = document.getElementById('compare-search-results');
      var timer = null, seq = 0;
      input.addEventListener('input', function () {
        clearTimeout(timer);
        var q = input.value.trim();
        if (!q) { box.hidden = true; return; }
        timer = setTimeout(function () {
          var mine = ++seq;
          fetch(searchUrl + '?q=' + encodeURIComponent(q))
            .then(function (r) { return r.json(); })
            .then(function (data) {
              if (mine !== seq) return;  // 늦게 도착한 이전 검색 결과는 버림
              box.replaceChildren();
              data.results.forEach(function (it) {
                var added = keys.indexOf(it.key) !== -1;
                var b = document.createElement('button');
                b.type = 'button';
                b.className = 'list-group-item list-group-item-action d-flex justify-content-between align-items-center gap-2';
                b.disabled = added;
                var name = document.createElement('span');
                name.textContent = it.name;
                if (it.place) {  // 퀘스트: 같은 이름을 구분하는 수주 위치 "[리스본]"(이름 앞)
                  var place = document.createElement('span');
                  place.className = 'text-body-secondary small me-1';
                  place.textContent = it.place;
                  name.prepend(place);
                }
                var tag = document.createElement('span');
                tag.className = 'badge text-bg-secondary fw-normal';
                tag.textContent = added ? '담김' : it.category_label;
                b.append(name, tag);
                b.addEventListener('click', function () { track(it.key, it.name, it.category_label); go(keys.concat(it.key)); });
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
