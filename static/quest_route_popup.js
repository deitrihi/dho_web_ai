// 퀘스트 상세의 공략 버튼 — 페이지 이동 대신 공략 본문(/quest/<id>/route?partial=1)을 불러와 팝업으로 띄운다
// 처음 열 때 한 번만 불러온다. 본문의 동선 보기 지도 팝업(route_map.js)으로 넘어갔다가 닫으면 공략 팝업으로 돌아온다.
(function () {
  var btn = document.querySelector('[data-quest-route]');
  var modalEl = document.getElementById('quest-route-modal');
  if (!btn || !modalEl || !window.bootstrap) return;
  document.body.appendChild(modalEl);  // 카드 머리글(flex) 안에 두지 않고 body로 옮긴다
  var body = modalEl.querySelector('[data-quest-route-body]');
  var modal = bootstrap.Modal.getOrCreateInstance(modalEl);
  var loaded = false;

  // innerHTML로 넣은 <script>는 실행되지 않아 새 요소로 바꿔 실행한다 (route_map.js)
  function runScripts(root) {
    root.querySelectorAll('script').forEach(function (old) {
      var s = document.createElement('script');
      if (old.src) s.src = old.src; else s.textContent = old.textContent;
      old.replaceWith(s);
    });
  }

  function load() {
    loaded = true;
    body.innerHTML = '<p class="small text-body-secondary mb-0">불러오는 중…</p>';
    fetch(btn.dataset.questRoute, { credentials: 'same-origin' })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.text(); })
      .then(function (html) { body.innerHTML = html; runScripts(body); })
      .catch(function () {
        loaded = false;
        body.innerHTML = '<p class="small text-danger mb-0">공략을 불러오지 못했습니다. <a href="' + btn.href + '">공략 페이지로 이동</a></p>';
      });
  }

  btn.addEventListener('click', function (e) {
    e.preventDefault();
    if (!loaded) load();
    modal.show();
  });

  // 지도 팝업(공략 팝업 안의 동선 보기로만 열림)을 닫으면 공략 팝업을 다시 연다
  document.addEventListener('hidden.bs.modal', function (e) {
    if (e.target.id === 'route-map-modal') modal.show();
  });
})();
