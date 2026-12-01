// 해역조사 경로 편집 화면 — SVG 지도에서 점 추가·선택·이동·삭제, 표에서 좌표·앞 점 수정, 해역 한 곳을 통째로 PUT 저장
// 점은 [x, y, 앞 점 번호(-1 = 시작점)] 지도 픽셀(시작점과 가까운 쪽 장, 가로 순환이라 지도 밖 x도 그대로 둔다).
// 저장할 때 게임 좌표(× scale, x는 세계 폭으로 감음)로 바꾼다. 앞 점은 항상 자기보다 앞 번호라 경로가 끊기지 않는다.
(function () {
  var root = document.getElementById('sse');
  if (!root) return;
  var NS = 'http://www.w3.org/2000/svg';
  var data = JSON.parse(document.getElementById('sse-data').textContent);
  var svg = document.getElementById('sse-map');
  var rowsEl = document.getElementById('sse-rows');
  var statusEl = document.getElementById('sse-status');
  var W = data.map_w, H = data.map_h, S = data.scale;
  var pts, sel, dirty = false, view;

  function reset() {
    pts = data.points.map(function (p) { return p.slice(); });
    sel = pts.length ? pts.length - 1 : -1;
    dirty = false;
    status('');
  }

  function status(text) { statusEl.textContent = text; }
  function touch() { dirty = true; status('저장 안 됨'); }

  // --- 보기(viewBox) ---
  function fit() {
    var xs = pts.map(function (p) { return p[0]; }), ys = pts.map(function (p) { return p[1]; });
    if (data.bound) {
      var b = data.bound;
      xs.push(b[0], b[0] + b[2]); ys.push(b[1], b[1] + b[3]);
    }
    if (!xs.length) { view = { x: 0, y: 0, w: W, h: W * 0.625 }; return; }
    var x0 = Math.min.apply(null, xs), x1 = Math.max.apply(null, xs);
    var y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys);
    var w = Math.max((x1 - x0) * 1.2, (y1 - y0) * 1.2 / 0.625, 120);
    view = { x: (x0 + x1 - w) / 2, y: (y0 + y1 - w * 0.625) / 2, w: w, h: w * 0.625 };
  }

  function zoom(f, cx, cy) {
    var w = Math.min(Math.max(view.w * f, 40), W * 1.5);
    f = w / view.w;
    if (cx === undefined) { cx = view.x + view.w / 2; cy = view.y + view.h / 2; }
    view = { x: cx - (cx - view.x) * f, y: cy - (cy - view.y) * f, w: w, h: w * 0.625 };
    render();
  }

  function toMap(e) {
    var pt = svg.createSVGPoint();
    pt.x = e.clientX; pt.y = e.clientY;
    var m = pt.matrixTransform(svg.getScreenCTM().inverse());
    return [m.x, Math.min(Math.max(m.y, 0), H - 0.25)];
  }

  // --- 그리기 ---
  function el(name, attrs) {
    var e = document.createElementNS(NS, name);
    for (var k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }

  function render() {
    svg.setAttribute('viewBox', [view.x, view.y, view.w, view.h].join(' '));
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    var u = view.w / 120;
    for (var k = Math.floor(view.x / W); k * W < view.x + view.w; k++) {
      svg.appendChild(el('image', { href: root.dataset.bg, x: k * W, y: 0, width: W + 1, height: H, preserveAspectRatio: 'none' }));
    }
    if (data.bound) {
      var b = data.bound;
      svg.appendChild(el('rect', { x: b[0], y: b[1], width: b[2], height: b[3], fill: 'none', stroke: '#1c7ed6',
        'stroke-width': u * 0.4, 'stroke-dasharray': u * 1.5 + ' ' + u }));
    }
    pts.forEach(function (p) {
      if (p[2] < 0) return;
      var a = pts[p[2]];
      svg.appendChild(el('line', { x1: a[0], y1: a[1], x2: p[0], y2: p[1], stroke: '#f08c00', 'stroke-width': u * 0.8 }));
    });
    pts.forEach(function (p, i) {
      var g = el('g', { 'data-i': i, style: 'cursor: move' });
      if (i === sel) g.appendChild(el('circle', { cx: p[0], cy: p[1], r: u * 3.4, fill: 'none', stroke: '#1c7ed6', 'stroke-width': u * 0.8 }));
      g.appendChild(el('circle', { cx: p[0], cy: p[1], r: u * (i === 0 ? 2.2 : 1.6), fill: i === 0 ? '#e03131' : '#fff',
        stroke: '#212529', 'stroke-width': u * 0.5 }));
      var t = el('text', { x: p[0] + u * 2.5, y: p[1], 'font-size': u * 4.5, fill: '#212529', stroke: '#fff',
        'stroke-width': u * 1.2, 'paint-order': 'stroke', 'dominant-baseline': 'central' });
      t.textContent = i;
      g.appendChild(t);
      svg.appendChild(g);
    });
  }

  // --- 표 ---
  function gameX(px) { return ((Math.round(px * S) % (W * S)) + W * S) % (W * S); }
  function gameY(py) { return Math.min(Math.max(Math.round(py * S), 0), H * S - 1); }

  function renderRows() {
    rowsEl.innerHTML = pts.length ? '' : '<tr><td colspan="5" class="text-body-secondary">점이 없습니다. 지도를 눌러 시작점을 만드세요.</td></tr>';
    pts.forEach(function (p, i) {
      var tr = document.createElement('tr');
      if (i === sel) tr.className = 'table-primary';
      var parent = '<span class="text-body-secondary">시작점</span>';
      if (i > 0) {
        parent = '<select class="form-select form-select-sm" data-f="parent" aria-label="' + i + '번 앞 점">';
        for (var j = 0; j < i; j++) parent += '<option value="' + j + '"' + (j === p[2] ? ' selected' : '') + '>' + j + '</option>';
        parent += '</select>';
      }
      tr.innerHTML = '<td class="text-end"><a href="#" data-f="select">' + i + '</a></td><td>' + parent + '</td>' +
        '<td><input type="number" class="form-control form-control-sm" style="width: 6.5rem" data-f="x" min="0" max="' + (W * S - 1) + '" value="' + gameX(p[0]) + '" aria-label="' + i + '번 X"></td>' +
        '<td><input type="number" class="form-control form-control-sm" style="width: 6rem" data-f="y" min="0" max="' + (H * S - 1) + '" value="' + gameY(p[1]) + '" aria-label="' + i + '번 Y"></td>' +
        '<td><button type="button" class="btn btn-sm btn-outline-danger" data-f="delete">삭제</button></td>';
      tr.dataset.i = i;
      rowsEl.appendChild(tr);
    });
  }

  function refresh() { render(); renderRows(); }

  rowsEl.addEventListener('change', function (e) {
    var f = e.target.dataset.f, i = +e.target.closest('tr').dataset.i, p = pts[i];
    var v = parseInt(e.target.value, 10);
    if (isNaN(v)) { renderRows(); return; }
    if (f === 'parent') p[2] = v;
    if (f === 'x') {  // 지금 보이는 장 근처에 둔다
      var x = Math.min(Math.max(v, 0), W * S - 1) / S;
      p[0] = x + W * Math.round((p[0] - x) / W);
    }
    if (f === 'y') p[1] = Math.min(Math.max(v, 0), H * S - 1) / S;
    sel = i;
    touch();
    refresh();
  });

  rowsEl.addEventListener('click', function (e) {
    var f = e.target.dataset.f;
    if (f !== 'select' && f !== 'delete') return;
    e.preventDefault();
    var i = +e.target.closest('tr').dataset.i;
    if (f === 'select') { sel = i; refresh(); return; }
    if (i === 0 && pts.length > 1) { alert('시작점은 다른 점이 남아 있으면 지울 수 없습니다. 옮겨서 쓰세요.'); return; }
    var up = pts[i][2];
    pts.splice(i, 1);
    pts.forEach(function (p) {  // 지운 점에 이어진 점은 지운 점의 앞 점에, 뒤 번호는 하나씩 당긴다
      if (p[2] === i) p[2] = up;
      else if (p[2] > i) p[2] -= 1;
    });
    sel = Math.min(sel > i ? sel - 1 : sel, pts.length - 1);
    touch();
    refresh();
  });

  // --- 지도 조작: 점 끌기 = 이동, 빈 곳 끌기 = 지도 이동, 움직이지 않고 떼면 선택(점)·추가(빈 곳) ---
  var drag = null;
  svg.addEventListener('pointerdown', function (e) {
    if (e.button !== 0) return;
    var g = e.target.closest('[data-i]');
    drag = { i: g ? +g.dataset.i : -1, sx: e.clientX, sy: e.clientY, moved: false, start: toMap(e), view: view };
    svg.setPointerCapture(e.pointerId);
  });
  svg.addEventListener('pointermove', function (e) {
    if (!drag) return;
    if (!drag.moved && Math.abs(e.clientX - drag.sx) + Math.abs(e.clientY - drag.sy) < 4) return;
    drag.moved = true;
    if (drag.i >= 0) {
      var m = toMap(e);
      pts[drag.i][0] = m[0]; pts[drag.i][1] = m[1];
      sel = drag.i;
      render();
    } else {  // 지도 옮기기 — 화면 이동량을 지도 픽셀로
      var k = drag.view.w / svg.clientWidth;
      view = { x: drag.view.x - (e.clientX - drag.sx) * k, y: drag.view.y - (e.clientY - drag.sy) * k, w: drag.view.w, h: drag.view.h };
      render();
    }
  });
  svg.addEventListener('pointerup', function () {
    if (!drag) return;
    var d = drag;
    drag = null;
    if (d.moved) {
      if (d.i >= 0) { touch(); renderRows(); }
      return;
    }
    if (d.i >= 0) sel = d.i;
    else {
      pts.push([d.start[0], d.start[1], pts.length ? (sel >= 0 ? sel : pts.length - 1) : -1]);
      sel = pts.length - 1;
      touch();
    }
    refresh();
  });
  svg.addEventListener('pointercancel', function () { drag = null; });
  svg.addEventListener('wheel', function (e) {
    e.preventDefault();
    var m = toMap(e);
    zoom(e.deltaY > 0 ? 1.15 : 1 / 1.15, m[0], m[1]);
  }, { passive: false });

  root.querySelectorAll('[data-sse-zoom]').forEach(function (b) {
    b.addEventListener('click', function () { zoom(+b.dataset.sseZoom); });
  });
  document.getElementById('sse-fit').addEventListener('click', function () { fit(); render(); });
  document.getElementById('sse-revert').addEventListener('click', function () {
    if (dirty && !confirm('저장하지 않은 수정을 버리고 마지막 저장 상태로 되돌릴까요?')) return;
    reset(); fit(); refresh();
  });

  document.getElementById('sse-save').addEventListener('click', function () {
    var btn = this;
    btn.disabled = true;
    status('저장 중…');
    var body = { points: pts.map(function (p) { return { x: gameX(p[0]), y: gameY(p[1]), parent: p[2] < 0 ? null : p[2] }; }) };
    fetch(root.dataset.saveUrl, {
      method: 'PUT', credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body)
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) throw new Error(j.error || ('저장 실패(' + r.status + ')'));
      });
    }).then(function () {
      data.points = pts.map(function (p) { return p.slice(); });  // 되돌리기 기준을 저장한 상태로
      dirty = false;
      status('저장했습니다');
    }, function (e) {
      status('');
      alert(e.message);
    }).then(function () { btn.disabled = false; });
  });

  window.addEventListener('beforeunload', function (e) {
    if (dirty) { e.preventDefault(); e.returnValue = ''; }
  });

  reset();
  fit();
  refresh();
})();
