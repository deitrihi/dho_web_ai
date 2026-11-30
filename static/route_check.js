// 생산 동선 정류지 체크(진행 표시)를 localStorage에 저장·복원하고 진행 개수·초기화를 처리
// 동선 전체(정류지 값을 이은 문자열)를 키로 정류지 체크 목록을 저장한다 — 입력을 바꿔 동선이 달라지면 체크가 따로 가고,
// 같은 동선으로 돌아오면 다시 보인다. 오래된 동선부터 지워 최근 MAX개만 남긴다.
// 저장 화면(/saved/<id>) 안이면 브라우저 대신 그 저장 항목(계정)에 같은 구조로 저장한다.
(function () {
  var KEY = 'dho-route-done';
  var MAX = 30;
  var list = document.querySelector('[data-route]');
  if (!list || list.closest('[data-share-snapshot]')) return;  // 공유 화면은 읽기 전용 — 체크를 불러오거나 저장하지 않음
  var boxes = Array.prototype.slice.call(list.querySelectorAll('[data-route-step]'));
  var route = boxes.map(function (b) { return b.dataset.routeStep; }).join('\n');
  var progress = document.querySelector('[data-route-progress]');
  var reset = document.querySelector('[data-route-reset]');
  var snap = list.closest('[data-saved-snapshot]');
  var savedAll = snap ? JSON.parse(snap.dataset.routeDone || '[]') : null;

  function loadAll() {
    if (snap) return savedAll.slice();
    try {
      var all = JSON.parse(localStorage.getItem(KEY) || '[]');
      return Array.isArray(all) ? all : [];
    } catch (e) { return []; }
  }
  function saveAll(all) {
    all = all.slice(-MAX);
    if (snap) {
      savedAll = all;
      fetch(snap.dataset.routeDoneUrl, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(all), credentials: 'same-origin', keepalive: true,
      }).catch(function () {});
      return;
    }
    try { localStorage.setItem(KEY, JSON.stringify(all)); } catch (e) {}
  }
  function save() {
    var done = boxes.filter(function (b) { return b.checked; }).map(function (b) { return b.dataset.routeStep; });
    var all = loadAll().filter(function (r) { return r.route !== route; });
    if (done.length) all.push({ route: route, done: done });
    saveAll(all);
  }
  function render() {
    var n = 0;
    boxes.forEach(function (b) {
      b.closest('li').classList.toggle('opacity-50', b.checked);
      if (b.checked) n++;
    });
    progress.textContent = n + ' / ' + boxes.length + ' 완료';
  }

  var saved = loadAll().filter(function (r) { return r.route === route; })[0];
  var done = saved ? saved.done : [];
  boxes.forEach(function (b) {
    b.checked = done.indexOf(b.dataset.routeStep) !== -1;
    b.addEventListener('change', function () { save(); render(); });
  });
  reset.addEventListener('click', function () {
    boxes.forEach(function (b) { b.checked = false; });
    save();
    render();
  });
  render();
})();
