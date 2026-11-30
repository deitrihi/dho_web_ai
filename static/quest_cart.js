// 퀘스트 공략 담기 목록(localStorage)을 관리하고 퀘스트 페이지 담기 버튼·네비 개수·통합 공략 페이지 검색/빼기를 처리
// 목록은 퀘스트 id 문자열 배열(최대 data-max개). 통합 공략 페이지에서는 URL(items=)이 기준이고 목록이 URL을 따라간다.
// 로그인 사용자는 static/user_state.js로 계정에도 저장한다.
(function () {
  var KEY = 'dho-quest';
  var script = document.currentScript;
  window.DHOState.sync(KEY);
  var pageBase = script.dataset.questUrl;
  var searchUrl = script.dataset.searchUrl;
  var max = parseInt(script.dataset.max, 10) || 2;

  function load() {
    try {
      var list = JSON.parse(localStorage.getItem(KEY) || '[]');
      return Array.isArray(list) ? list.map(String).slice(0, max) : [];
    } catch (e) { return []; }
  }
  function save(list) {
    var before = null;
    try { before = localStorage.getItem(KEY); localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {}
    window.DHOState.changed(KEY, before, list);
  }
  function pageUrl(list) {
    if (!list.length) return pageBase;
    // 통합 공략 페이지의 보고 옵션(return·report)은 퀘스트를 빼거나 더해도 유지한다
    var keep = new URLSearchParams(location.search), extra = '';
    ['return', 'report'].forEach(function (k) {
      if (keep.has(k)) extra += '&' + k + '=' + encodeURIComponent(keep.get(k));
    });
    return pageBase + '?items=' + list.join(',') + extra;
  }
  function renderCount() {
    var n = load().length;
    document.querySelectorAll('[data-quest-count]').forEach(function (el) {
      el.textContent = n;
      el.hidden = !n;
    });
  }

  document.addEventListener('DOMContentLoaded', function () {
    // 퀘스트 페이지: 공략 담기 / 빼기 토글. 목록이 가득 차면 담기를 막는다
    document.querySelectorAll('[data-quest-toggle]').forEach(function (btn) {
      var id = btn.dataset.questToggle;
      function render() {
        var list = load();
        var inList = list.indexOf(id) !== -1;
        var full = !inList && list.length >= max;
        btn.textContent = inList ? '공략에서 빼기' : full ? '공략 담기 (' + max + '개 가득)' : '공략 담기';
        btn.disabled = full;
        btn.classList.toggle('btn-primary', inList);
        btn.classList.toggle('btn-secondary', !inList);
      }
      btn.addEventListener('click', function () {
        var list = load();
        var i = list.indexOf(id);
        if (i === -1) list.push(id); else list.splice(i, 1);
        save(list.slice(0, max));
        render();
        renderCount();
      });
      render();
    });

    var page = document.getElementById('quest-cart-page');
    if (page && page.closest('[data-saved-snapshot], [data-share-snapshot]')) page = null;  // 저장·공유 화면: 담기 목록을 건드리지 않음
    if (page) {
      var ids = JSON.parse(page.dataset.entries);
      if (!new URLSearchParams(location.search).has('items')) {
        var stored = load();
        if (stored.length) { location.replace(pageUrl(stored)); return; }
      } else {
        save(ids);  // 없는 퀘스트/잘못된 id/넘친 개수는 서버가 이미 걸러냄
      }
      function goWith(newIds) {
        save(newIds);
        location.href = pageUrl(newIds);
      }
      document.querySelectorAll('[data-quest-remove]').forEach(function (btn) {
        btn.addEventListener('click', function () {
          var id = btn.dataset.questRemove;
          goWith(ids.filter(function (k) { return k !== id; }));
        });
      });
      var clear = document.querySelector('[data-quest-clear]');
      if (clear) clear.addEventListener('click', function () { goWith([]); });

      var input = document.getElementById('quest-cart-search');
      var box = document.getElementById('quest-cart-search-results');
      var timer = null, seq = 0;
      if (input) {
        input.addEventListener('input', function () {
          clearTimeout(timer);
          var q = input.value.trim();
          if (!q) { box.hidden = true; return; }
          timer = setTimeout(function () {
            var mine = ++seq;
            fetch(searchUrl + '?category=quest&q=' + encodeURIComponent(q))
              .then(function (r) { return r.json(); })
              .then(function (data) {
                if (mine !== seq) return;  // 늦게 도착한 이전 검색 결과는 버림
                box.replaceChildren();
                data.results.forEach(function (it) {
                  var id = it.key.split(':')[1];
                  var added = ids.indexOf(id) !== -1;
                  var b = document.createElement('button');
                  b.type = 'button';
                  b.className = 'list-group-item list-group-item-action d-flex justify-content-between align-items-center gap-2';
                  b.disabled = added;
                  var name = document.createElement('span');
                  name.textContent = it.name;
                  if (it.place) {  // 같은 이름 퀘스트를 구분하는 수주 위치 "[리스본]"(이름 앞)
                    var place = document.createElement('span');
                    place.className = 'text-body-secondary small me-1';
                    place.textContent = it.place;
                    name.prepend(place);
                  }
                  var tag = document.createElement('span');
                  tag.className = 'badge text-bg-secondary fw-normal';
                  tag.textContent = added ? '담김' : it.category_label;
                  b.append(name, tag);
                  b.addEventListener('click', function () { goWith(ids.concat(id)); });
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
    }

    renderCount();
  });
})();
