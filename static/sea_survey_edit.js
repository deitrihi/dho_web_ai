// 해역조사 경로 편집 화면 — SVG 지도에서 점 추가·선택·이동·삭제, 표에서 종류·좌표 수정(게임 화면 캡처 OCR: sea_survey_capture.js)과 행을 끌어 순서 바꾸기, 해역 한 곳을 통째로 PUT 저장
// 경로는 분기 없는 한 줄: 목록 순서 = 경로 순서(0번 = 시작점, 이후 점은 바로 앞 점에 이어짐). 점은 [x, y, 종류] 지도 픽셀
// (시작점과 가까운 쪽 장, 가로 순환이라 지도 밖 x도 그대로 둔다) — 저장할 때 게임 좌표(× scale, x는 세계 폭으로 감음)로 바꾼다.
// 시작은 해역당 하나이고 항상 0번 — 다른 점을 '시작'으로 바꾸면 그 점이 맨 위로 가고 원래 시작점은 '경유지'가 된다.
(function () {
  var root = document.getElementById('sse');
  if (!root) return;
  var NS = 'http://www.w3.org/2000/svg';
  var data = JSON.parse(document.getElementById('sse-data').textContent);
  var svg = document.getElementById('sse-map');
  var rowsEl = document.getElementById('sse-rows');
  var statusEl = document.getElementById('sse-status');
  var W = data.map_w, H = data.map_h, S = data.scale;
  var MONITOR = '<svg width="14" height="14" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M0 2.5A1.5 1.5 0 0 1 1.5 1h13A1.5 1.5 0 0 1 16 2.5v8a1.5 1.5 0 0 1-1.5 1.5H10v2h1.5a.5.5 0 0 1 0 1h-7a.5.5 0 0 1 0-1H6v-2H1.5A1.5 1.5 0 0 1 0 10.5zm1.5-.5a.5.5 0 0 0-.5.5v8a.5.5 0 0 0 .5.5h13a.5.5 0 0 0 .5-.5v-8a.5.5 0 0 0-.5-.5z"/></svg>';
  var START = data.kinds[0], VIA = data.kinds[1], SPARE = data.kinds[2];
  var FILL = {}; FILL[START] = '#e03131'; FILL[VIA] = '#fff'; FILL[SPARE] = data.spare_color;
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
    for (var i = 1; i < pts.length; i++) {
      var line = el('line', { x1: pts[i - 1][0], y1: pts[i - 1][1], x2: pts[i][0], y2: pts[i][1], stroke: '#f08c00', 'stroke-width': u * 0.8 });
      if (pts[i - 1][2] === SPARE || pts[i][2] === SPARE) line.setAttribute('stroke-dasharray', u * 2 + ' ' + u * 1.5);  // 예비에 닿는 선은 점선
      svg.appendChild(line);
    }
    pts.forEach(function (p, i) {
      var g = el('g', { 'data-i': i, style: 'cursor: move' });
      if (i === sel) g.appendChild(el('circle', { cx: p[0], cy: p[1], r: u * 3.4, fill: 'none', stroke: '#1c7ed6', 'stroke-width': u * 0.8 }));
      g.appendChild(el('circle', { cx: p[0], cy: p[1], r: u * (p[2] === START ? 2.2 : 1.6), fill: FILL[p[2]] || '#fff',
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
    rowsEl.innerHTML = pts.length ? '' : '<tr><td colspan="7" class="text-body-secondary">점이 없습니다. 지도를 눌러 시작점을 만드세요.</td></tr>';
    pts.forEach(function (p, i) {
      var tr = document.createElement('tr');
      if (i === sel) tr.className = 'table-primary';
      var handle = i === 0
        ? '<td class="text-center text-body-tertiary" title="시작점은 항상 맨 위입니다">·</td>'
        : '<td class="text-center text-body-secondary" draggable="true" data-f="drag" style="cursor: grab" title="끌어서 순서 바꾸기">⠿</td>';
      var kind = '<select class="form-select form-select-sm" data-f="kind" aria-label="' + i + '번 종류"' + (i === 0 ? ' disabled title="다른 점을 시작으로 바꾸면 이 점은 경유지가 됩니다"' : '') + '>';
      data.kinds.forEach(function (k) { kind += '<option' + (k === p[2] ? ' selected' : '') + '>' + k + '</option>'; });
      kind += '</select>';
      tr.innerHTML = handle + '<td class="text-end"><a href="#" data-f="select">' + i + '</a></td><td>' + kind + '</td>' +
        '<td><input type="number" class="form-control form-control-sm" style="width: 6.5rem" data-f="x" min="0" max="' + (W * S - 1) + '" value="' + gameX(p[0]) + '" aria-label="' + i + '번 X"></td>' +
        '<td><input type="number" class="form-control form-control-sm" style="width: 6rem" data-f="y" min="0" max="' + (H * S - 1) + '" value="' + gameY(p[1]) + '" aria-label="' + i + '번 Y"></td>' +
        (window.seaSurveyCapture ? '<td><button type="button" class="btn btn-sm btn-outline-secondary" data-f="capture" title="게임 화면에서 좌표 읽기" aria-label="' + i + '번 좌표를 게임 화면에서 읽기">' + MONITOR + '</button></td>' : '<td></td>') +
        '<td><button type="button" class="btn btn-sm btn-outline-danger" data-f="delete">삭제</button></td>';
      tr.dataset.i = i;
      rowsEl.appendChild(tr);
    });
  }

  function refresh() { render(); renderRows(); }

  // i번 점을 to 위치로 옮긴다(선택도 따라간다)
  function move(i, to) {
    var p = pts.splice(i, 1)[0];
    pts.splice(to, 0, p);
    sel = to;
  }

  rowsEl.addEventListener('change', function (e) {
    var f = e.target.dataset.f, i = +e.target.closest('tr').dataset.i, p = pts[i];
    if (f === 'kind') {
      if (e.target.value === START) {  // 새 시작점은 맨 위로, 원래 시작점은 경유지
        pts[0][2] = VIA;
        p[2] = START;
        move(i, 0);
      } else p[2] = e.target.value;
      touch(); refresh(); return;
    }
    var v = parseInt(e.target.value, 10);
    if (isNaN(v)) { renderRows(); return; }
    if (f === 'x') setX(p, v);
    if (f === 'y') setY(p, v);
    sel = i;
    touch();
    refresh();
  });

  function setX(p, v) {  // 지금 보이는 장 근처에 둔다
    var x = Math.min(Math.max(v, 0), W * S - 1) / S;
    p[0] = x + W * Math.round((p[0] - x) / W);
  }
  function setY(p, v) { p[1] = Math.min(Math.max(v, 0), H * S - 1) / S; }

  rowsEl.addEventListener('click', function (e) {
    var b = e.target.closest('[data-f]'), f = b && b.dataset.f;
    if (f !== 'select' && f !== 'delete' && f !== 'capture') return;
    e.preventDefault();
    var i = +b.closest('tr').dataset.i;
    if (f === 'select') { sel = i; refresh(); return; }
    if (f === 'capture') {
      sel = i;
      refresh();
      window.seaSurveyCapture.open(function (x, y) {
        var p = pts[i];
        if (!p) return;
        setX(p, x);
        setY(p, y);
        sel = i;
        touch();
        refresh();
      });
      return;
    }
    if (i === 0 && pts.length > 1) { alert('시작점은 다른 점이 남아 있으면 지울 수 없습니다. 다른 점의 종류를 시작으로 바꾼 뒤 지우세요.'); return; }
    pts.splice(i, 1);
    sel = Math.min(sel > i ? sel - 1 : sel, pts.length - 1);
    touch();
    refresh();
  });

  // --- 행 끌어서 순서 바꾸기(손잡이 칸). 시작점(0번) 위로는 놓을 수 없다 ---
  var dragRow = -1;
  rowsEl.addEventListener('dragstart', function (e) {
    var tr = e.target.closest && e.target.closest('tr');
    if (!tr || e.target.dataset.f !== 'drag') return;
    dragRow = +tr.dataset.i;
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', String(dragRow));
    e.dataTransfer.setDragImage(tr, 10, 10);
    tr.classList.add('opacity-50');
  });
  function dropIndex(e) {  // 마우스가 행 위쪽 절반이면 그 행 앞, 아래쪽이면 뒤
    var tr = e.target.closest && e.target.closest('tr[data-i]');
    if (!tr) return -1;
    var r = tr.getBoundingClientRect(), i = +tr.dataset.i;
    return Math.max(e.clientY < r.top + r.height / 2 ? i : i + 1, 1);
  }
  function clearMarks() {
    rowsEl.querySelectorAll('tr').forEach(function (tr) { tr.style.boxShadow = ''; });
  }
  rowsEl.addEventListener('dragover', function (e) {
    if (dragRow < 0) return;
    var to = dropIndex(e);
    if (to < 0) return;
    e.preventDefault();
    clearMarks();
    var rows = rowsEl.querySelectorAll('tr');  // 놓일 자리 표시: 그 행 위쪽 선(맨 끝이면 마지막 행 아래쪽 선)
    if (to < rows.length) rows[to].style.boxShadow = 'inset 0 3px 0 #1c7ed6';
    else rows[rows.length - 1].style.boxShadow = 'inset 0 -3px 0 #1c7ed6';
  });
  rowsEl.addEventListener('drop', function (e) {
    if (dragRow < 0) return;
    e.preventDefault();
    var to = dropIndex(e), from = dragRow;
    dragRow = -1;
    if (to < 0) { refresh(); return; }
    if (to > from) to -= 1;  // 빼낸 뒤 위치
    if (to !== from) { move(from, to); touch(); }
    refresh();
  });
  rowsEl.addEventListener('dragend', function () { dragRow = -1; clearMarks(); renderRows(); });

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
    else {  // 선택한 점 바로 뒤에 경유지로 끼운다(점이 없으면 시작점)
      var at = pts.length ? (sel >= 0 ? sel + 1 : pts.length) : 0;
      pts.splice(at, 0, [d.start[0], d.start[1], pts.length ? VIA : START]);
      sel = at;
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
    var body = { points: pts.map(function (p) { return { x: gameX(p[0]), y: gameY(p[1]), kind: p[2] }; }) };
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
