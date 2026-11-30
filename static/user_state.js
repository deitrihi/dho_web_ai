// 로그인 사용자의 작업 중 목록(localStorage)을 계정과 맞춘다 — 페이지에 심긴 서버 값과 브라우저 값 중 최신 쪽을 쓰고, 바뀌면 서버에 올린다
// compare.js/produce_cart.js/quest_cart.js보다 먼저 실행된다. 비로그인이면 아무것도 하지 않는다(loggedIn=false).
window.DHOState = (function () {
  var el = document.getElementById('dho-user-state');
  var server = el ? JSON.parse(el.textContent) : null;
  var url = el ? el.dataset.url : null;

  function get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function push(key, list, ts) {
    fetch(url.replace('__KEY__', encodeURIComponent(key)), {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ value: list, ts: ts }),
      credentials: 'same-origin',
      keepalive: true,  // 저장 직후 페이지를 이동해도 요청이 끝까지 가게
    }).catch(function () {});
  }

  // 페이지 시작 시 한 번 — 서버 값이 더 최신이면 브라우저에 쓰고, 브라우저 값이 더 최신이면 서버에 올린다
  function sync(key) {
    if (!server) return;
    var s = server[key];
    var raw = get(key);
    var localTs = Number(get(key + '-ts')) || 0;
    if (!localTs && raw && raw !== '[]') {  // 로그인 기능 이전부터 있던 목록 — 처음 로그인할 때 계정으로 옮긴다
      localTs = Date.now();
      set(key + '-ts', String(localTs));
    }
    if (s && s.ts > localTs) {
      set(key, JSON.stringify(s.value));
      set(key + '-ts', String(s.ts));
    } else if (localTs && (!s || localTs > s.ts)) {
      try { push(key, JSON.parse(raw || '[]'), localTs); } catch (e) {}
    }
  }

  // 목록을 바꿀 때마다 — 실제로 바뀐 경우만 시각을 찍고 서버에 올린다
  function changed(key, before, list) {
    if (!server || before === JSON.stringify(list)) return;
    var ts = Date.now();
    set(key + '-ts', String(ts));
    push(key, list, ts);
  }

  document.addEventListener('DOMContentLoaded', function () {
    // 로그아웃하면 이 브라우저의 작업 목록을 비운다(계정에 남아 있음) — 다음 사람이 이어받지 않게
    var form = document.querySelector('[data-logout-form]');
    if (form) form.addEventListener('submit', function () {
      ['dho-compare', 'dho-produce', 'dho-quest', 'dho-goal-done'].forEach(function (k) {
        try { localStorage.removeItem(k); localStorage.removeItem(k + '-ts'); } catch (e) {}
      });
    });
  });

  return { loggedIn: !!server, sync: sync, changed: changed };
})();
