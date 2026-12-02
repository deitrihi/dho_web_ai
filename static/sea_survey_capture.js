// 해역조사 편집 — 게임 창을 화면 공유로 원본 해상도 캡처하고, 드래그한 줄의 좌표를 글자 샘플(없으면 Tesseract.js)로 읽어 X·Y를 돌려주는 팝업
// 화면 공유는 팝업이 열려 있는 동안만(닫으면 바로 끈다, 초당 5장) — 팝업 안 '다시 찍기'는 창을 다시 고르지 않는다(창만 허용).
// 이미지는 서버로 보내지 않는다.
// 글자 샘플: '적용'한 X·Y로 줄의 글자 모양(원본 해상도 이진 비트맵)에 라벨을 붙여 서버(/sea/survey/glyphs)에 쌓고,
// 다음부터는 쉼표 양쪽 글자를 샘플과 맞춰 읽는다. 모르는 글자가 끼면 Tesseract.js로 넘어간다.
// 사용: seaSurveyCapture.open(function (x, y) { ... })  — '적용'을 누르면 게임 좌표 정수 두 개로 부른다.
window.seaSurveyCapture = (function () {
  var modalEl = document.getElementById('ssc-modal');
  if (!modalEl) return null;
  var TESS = 'https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js';
  var MAX_X = 16383, MAX_Y = 8191, MATCH = 0.85;
  var shot = document.getElementById('ssc-shot'), crop = document.getElementById('ssc-crop');
  var statusEl = document.getElementById('ssc-status');
  var xIn = document.getElementById('ssc-x'), yIn = document.getElementById('ssc-y');
  var frame = document.createElement('canvas'), work = document.createElement('canvas');
  var stream = null, video = null, worker = null, onApply = null, rect = null, job = 0;
  var samples = null, lastLine = null;  // samples: Promise<{map: {shape: 글자}, list: [{w, h, on, ch}]}>

  function status(t) { statusEl.textContent = t; }

  // --- 화면 공유(창만, 원본 해상도) ---
  function stop() {
    if (stream) stream.getTracks().forEach(function (t) { t.stop(); });
    stream = null;
    if (video) { video.remove(); video = null; }
  }

  function share() {
    var md = navigator.mediaDevices;
    if (!md || !md.getDisplayMedia) return Promise.reject(new Error('이 브라우저에서는 화면 캡처를 쓸 수 없습니다. PC의 Chrome·Edge(https)에서 사용하세요.'));
    var opts = {
      video: { displaySurface: 'window', resizeMode: 'none', width: { max: 7680 }, height: { max: 4320 }, frameRate: { max: 5 } },
      audio: false, selfBrowserSurface: 'exclude', monitorTypeSurfaces: 'exclude', surfaceSwitching: 'exclude'
    };
    var cc = window.CaptureController ? new CaptureController() : null;
    if (cc) opts.controller = cc;
    return md.getDisplayMedia(opts).then(function (s) {
      if (cc && cc.setFocusBehavior) { try { cc.setFocusBehavior('no-focus-change'); } catch (e) { /* 지원 안 하면 게임 창으로 포커스가 간다 */ } }
      var surface = s.getVideoTracks()[0].getSettings().displaySurface;
      if (surface && surface !== 'window') {
        s.getTracks().forEach(function (t) { t.stop(); });
        throw new Error("'창' 탭에서 '대항해시대 온라인' 창을 골라 주세요(화면 전체·브라우저 탭은 안 됩니다).");
      }
      stop();
      stream = s;
      s.getVideoTracks()[0].addEventListener('ended', function () { if (stream === s) stop(); });  // 브라우저의 '공유 중지'
      video = document.createElement('video');
      video.muted = true;
      video.playsInline = true;
      video.style.cssText = 'position: fixed; left: 0; top: 0; width: 1px; height: 1px; opacity: 0; pointer-events: none;';
      document.body.appendChild(video);  // 문서에 붙여야 프레임이 계속 갱신된다
      video.srcObject = s;
      return video.play();
    }).then(function () {
      if (video.requestVideoFrameCallback) return new Promise(function (ok) {  // 첫 프레임(안 오면 1초 뒤 그대로 진행)
        video.requestVideoFrameCallback(function () { ok(); });
        setTimeout(ok, 1000);
      });
    });
  }

  function grab() {
    return (stream ? Promise.resolve() : share()).then(function () {
      frame.width = video.videoWidth;
      frame.height = video.videoHeight;
      frame.getContext('2d').drawImage(video, 0, 0);
      shot.width = frame.width;
      shot.height = frame.height;
      shot.style.width = frame.width / (window.devicePixelRatio || 1) + 'px';  // 화면 픽셀 1:1(축소 없음)
      rect = null;
      lastLine = null;
      job++;
      crop.hidden = true;
      xIn.value = yIn.value = '';
      status('캡처 ' + frame.width + '×' + frame.height);
      draw();
    });
  }

  // --- 영역 드래그 ---
  function draw() {
    var c = shot.getContext('2d');
    c.drawImage(frame, 0, 0);
    if (!rect) return;
    c.lineWidth = Math.max(1, shot.width / Math.max(shot.clientWidth, 1));
    c.strokeStyle = '#e03131';
    c.strokeRect(rect.x - 1, rect.y - 1, rect.w + 2, rect.h + 2);
  }

  function toShot(e) {
    var r = shot.getBoundingClientRect();
    return [Math.min(Math.max((e.clientX - r.left) * shot.width / r.width, 0), shot.width),
            Math.min(Math.max((e.clientY - r.top) * shot.height / r.height, 0), shot.height)];
  }

  var start = null;
  shot.addEventListener('pointerdown', function (e) {
    if (e.button !== 0 || !frame.width) return;
    start = toShot(e);
    shot.setPointerCapture(e.pointerId);
  });
  shot.addEventListener('pointermove', function (e) {
    if (!start) return;
    var p = toShot(e);
    rect = { x: Math.min(start[0], p[0]), y: Math.min(start[1], p[1]), w: Math.abs(p[0] - start[0]), h: Math.abs(p[1] - start[1]) };
    draw();
  });
  shot.addEventListener('pointerup', function () {
    if (!start) return;
    start = null;
    if (rect && rect.w >= 4 && rect.h >= 4) read(rect);
  });
  shot.addEventListener('pointercancel', function () { start = null; });

  // --- 이진화: RGB 중 가장 어두운 채널로 Otsu, 개수가 적은 쪽을 글자(1)로 ---
  // (게임은 청록·남색 배경 위 흰 글자 — 회색조로는 청록과 흰 글자의 대비가 작지만, 가장 어두운 채널은 배경만 낮다)
  function binarize(d, n) {
    var v = new Uint8Array(n), hist = new Array(256).fill(0), on = new Uint8Array(n), i, bright = 0;
    for (i = 0; i < n; i++) {
      v[i] = Math.min(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]);
      hist[v[i]]++;
    }
    var t = otsu(hist, n);
    for (i = 0; i < n; i++) if (v[i] > t) bright++;
    var textBright = bright < n / 2;
    for (i = 0; i < n; i++) on[i] = (v[i] > t) === textBright ? 1 : 0;
    return on;
  }

  function otsu(hist, n) {  // 두 묶음의 분산이 가장 크게 갈리는 밝기 기준
    var sum = 0, sumB = 0, wB = 0, best = 0, t = 127, i;
    for (i = 0; i < 256; i++) sum += i * hist[i];
    for (i = 0; i < 256; i++) {
      wB += hist[i];
      if (!wB || wB === n) continue;
      sumB += i * hist[i];
      var mB = sumB / wB, mF = (sum - sumB) / (n - wB), between = wB * (n - wB) * (mB - mF) * (mB - mF);
      if (between > best) { best = between; t = i; }
    }
    return t;
  }

  // --- 글자 나누기(원본 해상도): 빈 세로줄로 끊고, 글자마다 위아래를 다듬는다 ---
  function segment(r) {
    var c = work.getContext('2d', { willReadFrequently: true });
    work.width = r.w;
    work.height = r.h;
    c.drawImage(frame, r.x, r.y, r.w, r.h, 0, 0, r.w, r.h);
    var on = binarize(c.getImageData(0, 0, r.w, r.h).data, r.w * r.h), glyphs = [], x, y, x0 = -1;
    function colHas(x) { for (var y = 0; y < r.h; y++) if (on[y * r.w + x]) return true; return false; }
    for (x = 0; x <= r.w; x++) {
      var has = x < r.w && colHas(x);
      if (has && x0 < 0) x0 = x;
      if (!has && x0 >= 0) {
        var y0 = r.h, y1 = -1, xx;
        for (y = 0; y < r.h; y++) for (xx = x0; xx < x; xx++) if (on[y * r.w + xx]) { y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
        var g = { x0: x0, x1: x - 1, y0: y0, y1: y1, w: x - x0, h: y1 - y0 + 1 };
        g.on = new Uint8Array(g.w * g.h);
        for (y = 0; y < g.h; y++) for (xx = 0; xx < g.w; xx++) g.on[y * g.w + xx] = on[(y0 + y) * r.w + x0 + xx];
        g.shape = encode(g);
        glyphs.push(g);
        x0 = -1;
      }
    }
    if (!glyphs.length) return null;
    var maxH = Math.max.apply(null, glyphs.map(function (g) { return g.h; }));
    var top = Math.min.apply(null, glyphs.map(function (g) { return g.y0; }));
    var bot = Math.max.apply(null, glyphs.map(function (g) { return g.y1; }));
    glyphs.forEach(function (g) {
      g.tall = g.h >= maxH * 0.6;  // 숫자·괄호 높이
      g.comma = g.h < maxH * 0.5 && g.y0 > top + (bot - top) * 0.4;  // 아래쪽 작은 글자
    });
    return { glyphs: glyphs, near: Math.max(2, Math.round(maxH * 0.5)), far: maxH * 3 };
  }

  function encode(g) {  // "<w>x<h>:<행 우선 비트 hex>"
    var hex = '', i, nib;
    for (i = 0; i < g.on.length; i += 4) {
      nib = (g.on[i] << 3) | ((g.on[i + 1] || 0) << 2) | ((g.on[i + 2] || 0) << 1) | (g.on[i + 3] || 0);
      hex += nib.toString(16);
    }
    return g.w + 'x' + g.h + ':' + hex;
  }

  function decode(shape, ch) {
    var m = /^(\d+)x(\d+):([0-9a-f]+)$/.exec(shape), w = +m[1], h = +m[2], on = new Uint8Array(w * h);
    for (var i = 0; i < on.length; i++) on[i] = (parseInt(m[3][i >> 2], 16) >> (3 - (i & 3))) & 1;
    return { w: w, h: h, on: on, ch: ch };
  }

  // --- 글자 샘플 ---
  function loadSamples() {
    if (!samples) {
      samples = fetch(modalEl.dataset.glyphsUrl, { credentials: 'same-origin' }).then(function (r) {
        return r.ok ? r.json() : { samples: [] };
      }).catch(function () { return { samples: [] }; }).then(function (j) {
        var s = { map: {}, list: [] };
        j.samples.forEach(function (x) { s.map[x[0]] = x[1]; s.list.push(decode(x[0], x[1])); });
        return s;
      });
    }
    return samples;
  }

  function iou(a, b) {  // 크기 ±1 안에서 위치를 맞춰 본 가장 큰 겹침 비율
    var W = Math.max(a.w, b.w), H = Math.max(a.h, b.h), best = 0, ax, ay, bx, by, x, y;
    for (ax = 0; ax <= W - a.w; ax++) for (ay = 0; ay <= H - a.h; ay++) for (bx = 0; bx <= W - b.w; bx++) for (by = 0; by <= H - b.h; by++) {
      var both = 0, any = 0;
      for (y = 0; y < H; y++) for (x = 0; x < W; x++) {
        var p = x >= ax && x < ax + a.w && y >= ay && y < ay + a.h && a.on[(y - ay) * a.w + x - ax];
        var q = x >= bx && x < bx + b.w && y >= by && y < by + b.h && b.on[(y - by) * b.w + x - bx];
        if (p && q) both++;
        if (p || q) any++;
      }
      if (any && both / any > best) best = both / any;
    }
    return best;
  }

  function match(s, g) {
    if (s.map[g.shape]) return s.map[g.shape];
    var best = 0, ch = null;
    s.list.forEach(function (t) {
      if (Math.abs(t.w - g.w) > 1 || Math.abs(t.h - g.h) > 1) return;
      var v = iou(g, t);
      if (v > best) { best = v; ch = t.ch; }
    });
    return best >= MATCH ? ch : null;
  }

  function gap(a, b) { return b.x0 - a.x1 - 1; }

  // 쉼표 양쪽으로 샘플과 맞는 숫자를 모은다. 숫자 줄 끝은 멀리 떨어진 글자·괄호·키 작은 글자·영역 끝이어야 하고,
  // 모르는 키 큰 글자가 붙어 있으면(숫자일 수 있음) 포기한다.
  function readBySamples(s, line) {
    var gl = line.glyphs;
    for (var c = 0; c < gl.length; c++) {
      if (!gl[c].comma) continue;
      var x = side(s, line, c, -1), y = side(s, line, c, 1);
      if (x && y && x.length <= 5 && y.length <= 4 && +x <= MAX_X && +y <= MAX_Y) return [+x, +y];
    }
    return null;
  }

  function side(s, line, c, dir) {
    var gl = line.glyphs, digits = '', prev = gl[c], i = c + dir;
    for (; i >= 0 && i < gl.length; i += dir) {
      var g = gl[i], d = dir < 0 ? gap(g, prev) : gap(prev, g);
      if (d > (dir > 0 && prev === gl[c] ? line.far : line.near)) break;  // 쉼표 뒤 띄어쓰기는 넓게 허용
      var ch = match(s, g);
      if (ch && /\d/.test(ch)) { digits = dir < 0 ? ch + digits : digits + ch; prev = g; continue; }
      if (ch || !g.tall) break;
      return null;
    }
    return digits || null;
  }

  // 적용한 X·Y로 라벨 붙이기 — 쉼표 앞 X 자릿수, 뒤 Y 자릿수만큼 키 큰 글자가 붙어 있는 쉼표가 딱 하나일 때만.
  // 숫자 바로 앞·뒤에 붙은 키 큰 글자는 '(' · ')'(숫자 샘플과 맞으면 건너뜀).
  function learn(line, x, y) {
    var gl = line.glyphs, sx = String(x), sy = String(y), found = [];
    for (var c = 0; c < gl.length; c++) {
      if (!gl[c].comma || c < sx.length || c + sy.length >= gl.length) continue;
      var ok = true, i;
      for (i = c - sx.length; i < c; i++) ok = ok && gl[i].tall && gap(gl[i], gl[i + 1]) <= line.near;
      for (i = c + 1; i <= c + sy.length; i++) ok = ok && gl[i].tall && gap(gl[i - 1], gl[i]) <= (i === c + 1 ? line.far : line.near);
      if (ok) found.push(c);
    }
    if (found.length !== 1) return;
    var c0 = found[0], labels = [];
    sx.split('').forEach(function (ch, k) { labels.push([gl[c0 - sx.length + k], ch]); });
    sy.split('').forEach(function (ch, k) { labels.push([gl[c0 + 1 + k], ch]); });
    loadSamples().then(function (s) {
      var a = gl[c0 - sx.length - 1], b = gl[c0 + sy.length + 1];
      var digitLike = function (g) { var m = match(s, g); return m && /\d/.test(m); };
      if (a && a.tall && gap(a, gl[c0 - sx.length]) <= line.near && !digitLike(a)) labels.push([a, '(']);
      if (b && b.tall && gap(gl[c0 + sy.length], b) <= line.near && !digitLike(b)) labels.push([b, ')']);
      var fresh = labels.filter(function (l) { return l[0].w <= 64 && l[0].h <= 64 && s.map[l[0].shape] !== l[1]; })
        .map(function (l) { return { shape: l[0].shape, ch: l[1] }; });
      if (!fresh.length) return;
      fresh.forEach(function (f) {
        if (!(f.shape in s.map)) s.list.push(decode(f.shape, f.ch));
        else s.list.forEach(function (t) { if (encode(t) === f.shape) t.ch = f.ch; });
        s.map[f.shape] = f.ch;
      });
      fetch(modalEl.dataset.glyphsUrl, {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ samples: fresh.slice(0, 64) })
      }).catch(function () { /* 다음 적용 때 다시 보낸다 */ });
    });
  }

  // --- OCR(샘플로 못 읽을 때) ---
  function loadWorker() {
    if (!worker) {
      worker = new Promise(function (ok, fail) {
        if (window.Tesseract) return ok();
        var s = document.createElement('script');
        s.src = TESS;
        s.onload = ok;
        s.onerror = function () { fail(new Error('글자 인식 도구(Tesseract.js)를 불러오지 못했습니다.')); };
        document.head.appendChild(s);
      }).then(function () {
        return Tesseract.createWorker('eng');
      }).then(function (w) {
        return w.setParameters({ tessedit_char_whitelist: '0123456789,() ', tessedit_pageseg_mode: '7' }).then(function () { return w; });
      });
      worker.catch(function () { worker = null; });  // 실패하면 다음에 다시 시도
    }
    return worker;
  }

  // 잘라 낸 영역을 글자 높이가 충분하도록 키워 이진화(흰 바탕 검은 글자) — Tesseract 입력이자 미리보기
  function prepare(r) {
    var k = Math.max(1, Math.min(4, Math.ceil(60 / r.h))), pad = 12;
    var w = Math.round(r.w * k), h = Math.round(r.h * k);
    work.width = w;
    work.height = h;
    var c = work.getContext('2d', { willReadFrequently: true });
    c.drawImage(frame, r.x, r.y, r.w, r.h, 0, 0, w, h);
    var img = c.getImageData(0, 0, w, h), d = img.data, on = binarize(d, w * h);
    for (var i = 0; i < on.length; i++) {
      d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = on[i] ? 0 : 255;
      d[i * 4 + 3] = 255;
    }
    c.putImageData(img, 0, 0);
    crop.width = w + pad * 2;
    crop.height = h + pad * 2;
    var cc = crop.getContext('2d');
    cc.fillStyle = '#fff';
    cc.fillRect(0, 0, crop.width, crop.height);
    cc.drawImage(work, pad, pad);
    crop.hidden = false;
  }

  // '숫자, 숫자' 모양에서 범위에 맞는 첫 쌍을 X·Y로, 없으면 숫자 묶음 중 범위에 맞는 첫 이웃 쌍
  function parse(text) {
    var re = /(\d+)\s*,\s*(\d+)/g, m;
    while ((m = re.exec(text))) if (+m[1] <= MAX_X && +m[2] <= MAX_Y) return [+m[1], +m[2]];
    var n = (text.match(/\d+/g) || []).map(Number);
    for (var i = 0; i + 1 < n.length; i++) if (n[i] <= MAX_X && n[i + 1] <= MAX_Y) return [n[i], n[i + 1]];
    return null;
  }

  function fill(xy, text) {
    xIn.value = xy[0];
    yIn.value = xy[1];
    status(text + ' — 확인 후 적용하세요.');
    xIn.focus();
  }

  function read(r) {
    var my = ++job;
    r = { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.w), h: Math.round(r.h) };
    xIn.value = yIn.value = '';
    lastLine = segment(r);
    prepare(r);
    loadSamples().then(function (s) {
      if (my !== job) return;
      var xy = lastLine && readBySamples(s, lastLine);
      if (xy) { fill(xy, '숫자 샘플로 읽음: ' + xy[0] + ', ' + xy[1]); return; }
      status(worker ? '읽는 중…' : '글자 인식 도구를 불러오는 중…(처음 한 번)');
      return loadWorker().then(function (w) {
        if (my === job) status('읽는 중…');
        return w.recognize(crop);
      }).then(function (res) {
        if (my !== job) return;
        var text = res.data.text.replace(/\s+/g, ' ').trim(), xy2 = parse(text);
        if (xy2) fill(xy2, 'OCR로 읽은 글자: "' + text + '"');
        else status('좌표를 찾지 못했습니다(읽은 글자: "' + text + '"). 좌표 한 줄을 괄호까지 다시 드래그하거나 직접 입력하세요.');
      });
    }).catch(function (e) {
      if (my === job) status(e.message || String(e));
    });
  }

  // --- 버튼 ---
  function fail(e) {
    if (e && e.name === 'NotAllowedError') return;  // 창 선택 취소
    alert(e.message || String(e));
  }

  document.getElementById('ssc-retake').addEventListener('click', function () { grab().catch(fail); });
  modalEl.addEventListener('hidden.bs.modal', stop);  // 적용·닫기로 팝업이 사라지면 공유 끝

  document.getElementById('ssc-switch').addEventListener('click', function () {
    stop();
    grab().catch(fail);
  });
  document.getElementById('ssc-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var x = parseInt(xIn.value, 10), y = parseInt(yIn.value, 10);
    if (isNaN(x) || isNaN(y)) return;
    x = Math.min(Math.max(x, 0), MAX_X);
    y = Math.min(Math.max(y, 0), MAX_Y);
    if (lastLine) learn(lastLine, x, y);
    if (onApply) onApply(x, y);
    bootstrap.Modal.getOrCreateInstance(modalEl).hide();
  });

  return {
    open: function (cb) {
      onApply = cb;
      loadSamples();
      grab().then(function () { bootstrap.Modal.getOrCreateInstance(modalEl).show(); }, fail);
    }
  };
})();
