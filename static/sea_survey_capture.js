// 해역조사 편집 — 게임 창을 화면 공유로 캡처하고, 드래그한 영역의 좌표 숫자를 Tesseract.js로 읽어 X·Y를 돌려주는 팝업
// 화면 공유는 이 페이지에 있는 동안 유지해 두 번째부터는 창을 다시 고르지 않는다. 이미지는 서버로 보내지 않는다.
// 사용: seaSurveyCapture.open(function (x, y) { ... })  — '적용'을 누르면 게임 좌표 정수 두 개로 부른다.
window.seaSurveyCapture = (function () {
  var modalEl = document.getElementById('ssc-modal');
  if (!modalEl) return null;
  var TESS = 'https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js';
  var MAX_X = 16383, MAX_Y = 8191;
  var shot = document.getElementById('ssc-shot'), crop = document.getElementById('ssc-crop');
  var statusEl = document.getElementById('ssc-status');
  var xIn = document.getElementById('ssc-x'), yIn = document.getElementById('ssc-y');
  var frame = document.createElement('canvas'), work = document.createElement('canvas');
  var stream = null, video = null, worker = null, onApply = null, rect = null, job = 0;

  function status(t) { statusEl.textContent = t; }

  // --- 화면 공유 ---
  function stop() {
    if (stream) stream.getTracks().forEach(function (t) { t.stop(); });
    stream = null;
    if (video) { video.remove(); video = null; }
  }

  function share() {
    var md = navigator.mediaDevices;
    if (!md || !md.getDisplayMedia) return Promise.reject(new Error('이 브라우저에서는 화면 캡처를 쓸 수 없습니다. PC의 Chrome·Edge(https)에서 사용하세요.'));
    var opts = { video: { displaySurface: 'window' }, audio: false, selfBrowserSurface: 'exclude' };
    var cc = window.CaptureController ? new CaptureController() : null;
    if (cc) opts.controller = cc;
    return md.getDisplayMedia(opts).then(function (s) {
      if (cc && cc.setFocusBehavior) { try { cc.setFocusBehavior('no-focus-change'); } catch (e) { /* 지원 안 하면 게임 창으로 포커스가 간다 */ } }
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
      if (video.requestVideoFrameCallback) return new Promise(function (ok) { video.requestVideoFrameCallback(function () { ok(); }); });
    });
  }

  function grab() {
    return (stream ? Promise.resolve() : share()).then(function () {
      frame.width = video.videoWidth;
      frame.height = video.videoHeight;
      frame.getContext('2d').drawImage(video, 0, 0);
      shot.width = frame.width;
      shot.height = frame.height;
      rect = null;
      job++;
      crop.hidden = true;
      xIn.value = yIn.value = '';
      status('');
      draw();
    });
  }

  // --- 영역 드래그 ---
  function draw() {
    var c = shot.getContext('2d');
    c.drawImage(frame, 0, 0);
    if (!rect) return;
    var k = shot.width / Math.max(shot.clientWidth, 1);
    c.lineWidth = 2 * k;
    c.strokeStyle = '#e03131';
    c.strokeRect(rect.x, rect.y, rect.w, rect.h);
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

  // --- OCR ---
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

  // 잘라 낸 영역을 글자 높이가 충분하도록 키우고 RGB 중 가장 어두운 채널로 Otsu 이진화, 개수가 적은 쪽(글자)을 검게 해 흰 바탕 검은 글자로 만든다
  // (게임은 청록·남색 배경 위 흰 글자 — 회색조로는 청록과 흰 글자의 대비가 작지만, 가장 어두운 채널은 배경만 낮다)
  function prepare(r) {
    var k = Math.max(1, Math.min(4, Math.ceil(60 / r.h))), pad = 12;
    var w = Math.round(r.w * k), h = Math.round(r.h * k);
    work.width = w;
    work.height = h;
    var c = work.getContext('2d');
    c.drawImage(frame, r.x, r.y, r.w, r.h, 0, 0, w, h);
    var img = c.getImageData(0, 0, w, h), d = img.data, n = d.length / 4, gray = new Uint8Array(n), hist = new Array(256).fill(0), i;
    for (i = 0; i < n; i++) {
      gray[i] = Math.min(d[i * 4], d[i * 4 + 1], d[i * 4 + 2]);
      hist[gray[i]]++;
    }
    var t = otsu(hist, n), bright = 0;
    for (i = 0; i < n; i++) if (gray[i] > t) bright++;
    var textBright = bright < n / 2;
    for (i = 0; i < n; i++) {
      var v = (gray[i] > t) === textBright ? 0 : 255;
      d[i * 4] = d[i * 4 + 1] = d[i * 4 + 2] = v;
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

  // '숫자, 숫자' 모양에서 범위에 맞는 첫 쌍을 X·Y로, 없으면 숫자 묶음 중 범위에 맞는 첫 이웃 쌍
  function parse(text) {
    var re = /(\d+)\s*,\s*(\d+)/g, m;
    while ((m = re.exec(text))) if (+m[1] <= MAX_X && +m[2] <= MAX_Y) return [+m[1], +m[2]];
    var n = (text.match(/\d+/g) || []).map(Number);
    for (var i = 0; i + 1 < n.length; i++) if (n[i] <= MAX_X && n[i + 1] <= MAX_Y) return [n[i], n[i + 1]];
    return null;
  }

  function read(r) {
    var my = ++job;
    xIn.value = yIn.value = '';
    prepare({ x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.w), h: Math.round(r.h) });
    status(worker ? '읽는 중…' : '글자 인식 도구를 불러오는 중…(처음 한 번)');
    loadWorker().then(function (w) {
      if (my === job) status('읽는 중…');
      return w.recognize(crop);
    }).then(function (res) {
      if (my !== job) return;
      var text = res.data.text.replace(/\s+/g, ' ').trim(), xy = parse(text);
      if (xy) {
        xIn.value = xy[0];
        yIn.value = xy[1];
        status('읽은 글자: "' + text + '" — 확인 후 적용하세요.');
        xIn.focus();
      } else {
        status('좌표를 찾지 못했습니다(읽은 글자: "' + text + '"). 숫자 부분만 다시 드래그하거나 직접 입력하세요.');
      }
    }, function (e) {
      if (my === job) status(e.message || String(e));
    });
  }

  // --- 버튼 ---
  function fail(e) {
    if (e && e.name === 'NotAllowedError') return;  // 창 선택 취소
    alert(e.message || String(e));
  }

  document.getElementById('ssc-retake').addEventListener('click', function () { grab().catch(fail); });
  document.getElementById('ssc-switch').addEventListener('click', function () {
    stop();
    grab().catch(fail);
  });
  document.getElementById('ssc-form').addEventListener('submit', function (e) {
    e.preventDefault();
    var x = parseInt(xIn.value, 10), y = parseInt(yIn.value, 10);
    if (isNaN(x) || isNaN(y)) return;
    if (onApply) onApply(Math.min(Math.max(x, 0), MAX_X), Math.min(Math.max(y, 0), MAX_Y));
    bootstrap.Modal.getOrCreateInstance(modalEl).hide();
  });

  return {
    open: function (cb) {
      onApply = cb;
      grab().then(function () { bootstrap.Modal.getOrCreateInstance(modalEl).show(); }, fail);
    }
  };
})();
