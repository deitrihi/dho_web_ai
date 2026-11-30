// 동선 보기 팝업 지도의 이동(끌기)·확대/축소(휠·두 손가락·더블클릭·버튼)를 SVG viewBox로 처리하고 점·글자 크기를 화면 기준으로 유지
// viewBox는 [x, y, 너비, 높이](지도 픽셀). 지도 칸 비율에 맞춰 높이를 정하고, 옮길 수 있는 범위(data-bounds)를 넘지 않게 한다.
(function () {
  var modal = document.getElementById('route-map-modal');
  if (!modal) return;
  document.body.appendChild(modal);  // 카드·폼 안에 두면 쌓임 순서가 꼬일 수 있어 body로 옮긴다
  var box = modal.querySelector('[data-map-box]');
  var svg = box.querySelector('svg');
  var home = svg.dataset.view.split(' ').map(Number);
  var bounds = svg.dataset.bounds.split(' ').map(Number);  // x0, x1, y0, y1
  var marks = Array.prototype.slice.call(svg.querySelectorAll('[data-mark]'));
  var MIN_W = 40;  // 가장 크게 확대했을 때 보이는 지도 폭(px, 지도 기준)
  var MAX_W = Math.min(+svg.dataset.mapW * 1.1, bounds[1] - bounds[0]);  // 가장 작게 축소하면 세계 지도 한 장 남짓
  var vb = null;

  function aspect() { return box.clientHeight / box.clientWidth; }

  function clamp() {
    var a = aspect();
    vb[2] = Math.min(Math.max(vb[2], MIN_W), MAX_W);
    vb[3] = vb[2] * a;
    vb[0] = Math.min(Math.max(vb[0], bounds[0]), bounds[1] - vb[2]);
    var spanY = bounds[3] - bounds[2];
    vb[1] = vb[3] >= spanY ? bounds[2] + (spanY - vb[3]) / 2 : Math.min(Math.max(vb[1], bounds[2]), bounds[3] - vb[3]);
  }

  function apply() {
    clamp();
    svg.setAttribute('viewBox', vb.join(' '));
    var k = vb[2] / box.clientWidth;  // 화면 1px이 지도에서 차지하는 길이
    marks.forEach(function (g) {
      var x = +g.dataset.x, y = +g.dataset.y;
      var circle = g.querySelector('circle');
      var label = g.querySelector('[data-mark-label]');
      var name = g.querySelector('[data-mark-name]');
      var r = (+g.dataset.r || 9) * k;  // data-r = 점 반지름(화면 px), 없으면 번호가 들어가는 9
      circle.setAttribute('r', r);
      label.setAttribute('font-size', (label.textContent.length <= 2 ? 11 : 8) * k);
      name.setAttribute('x', x + r * 1.3);
      name.setAttribute('y', y - r * 1.1);
      name.setAttribute('font-size', 12 * k);
      name.setAttribute('stroke-width', 3 * k);
    });
  }

  function fit() {
    var a = aspect(), w = home[2], h = home[3];
    if (h / w > a) w = h / a; else h = w * a;
    vb = [home[0] + home[2] / 2 - w / 2, home[1] + home[3] / 2 - h / 2, w, h];
    apply();
  }

  // 화면 좌표 → 지도 좌표
  function toMap(clientX, clientY) {
    var rect = box.getBoundingClientRect();
    return [vb[0] + (clientX - rect.left) / rect.width * vb[2], vb[1] + (clientY - rect.top) / rect.height * vb[3]];
  }

  // 지도 좌표 p를 화면의 같은 자리에 둔 채 f배로 넓히거나 좁힌다(f < 1 = 확대)
  function zoom(f, p) {
    p = p || [vb[0] + vb[2] / 2, vb[1] + vb[3] / 2];
    var w = Math.min(Math.max(vb[2] * f, MIN_W), MAX_W);
    f = w / vb[2];
    vb = [p[0] - (p[0] - vb[0]) * f, p[1] - (p[1] - vb[1]) * f, w, vb[3] * f];
    apply();
  }

  box.addEventListener('wheel', function (e) {
    e.preventDefault();
    zoom(e.deltaY > 0 ? 1.2 : 1 / 1.2, toMap(e.clientX, e.clientY));
  }, { passive: false });

  box.addEventListener('dblclick', function (e) {
    zoom(1 / 2, toMap(e.clientX, e.clientY));
  });

  // 끌기(마우스·한 손가락)와 두 손가락 확대/축소
  var pointers = {}, pinch = null;
  box.addEventListener('pointerdown', function (e) {
    try { box.setPointerCapture(e.pointerId); } catch (err) {}
    pointers[e.pointerId] = [e.clientX, e.clientY];
    box.style.cursor = 'grabbing';
    pinch = null;
  });
  box.addEventListener('pointermove', function (e) {
    var prev = pointers[e.pointerId];
    if (!prev) return;
    var ids = Object.keys(pointers);
    if (ids.length === 1) {
      var k = vb[2] / box.clientWidth;
      vb[0] -= (e.clientX - prev[0]) * k;
      vb[1] -= (e.clientY - prev[1]) * k;
      pointers[e.pointerId] = [e.clientX, e.clientY];
      apply();
    } else if (ids.length === 2) {
      pointers[e.pointerId] = [e.clientX, e.clientY];
      var a = pointers[ids[0]], b = pointers[ids[1]];
      var dist = Math.hypot(a[0] - b[0], a[1] - b[1]);
      var mid = toMap((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
      if (pinch) zoom(pinch / dist, mid);
      pinch = dist;
    }
  });
  function release(e) {
    delete pointers[e.pointerId];
    pinch = null;
    if (!Object.keys(pointers).length) box.style.cursor = 'grab';
  }
  box.addEventListener('pointerup', release);
  box.addEventListener('pointercancel', release);

  modal.querySelectorAll('[data-map-zoom]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var kind = btn.dataset.mapZoom;
      if (kind === 'fit') fit(); else zoom(kind === 'in' ? 1 / 1.5 : 1.5);
    });
  });

  // 처음 열 때는 동선 전체에 맞추고, 다시 열면 보던 자리를 그대로 둔다
  modal.addEventListener('shown.bs.modal', function () { if (vb) apply(); else fit(); });
  window.addEventListener('resize', function () {
    if (vb && modal.classList.contains('show')) apply();
  });
})();
