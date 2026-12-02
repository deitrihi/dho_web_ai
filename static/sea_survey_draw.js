// 내 지도에 해역조사 경로 그리기 — 고른 지도 이미지 위에 조사 경로를 canvas로 그려 PNG로 저장(이미지는 서버로 안 보냄)
// 전체 사이트는 전역 팝업(base.html), 공개 사이트는 페이지(sea_survey_draw.html)에서 같은 UI(_sea_survey_draw.html)를 쓴다.
// 경로 데이터([data-ssd] data-url의 JSON)는 처음 이미지를 고를 때 한 번 받아 온다. 좌표는 지도 픽셀(map_w × map_h = 4096 × 2048,
// 게임 좌표 ÷ 4), 해역마다 [x, y, 앞 점 번호(-1 = 시작점), 예비 여부(1/0)] 목록이고 점 번호 = 목록 위치. 예비 점은 보라, 예비에 닿는 선은 점선. 기본 맞춤은 이미지 전체를 세계 지도로 보고
// 비율대로, 이동·배율로 미세 조정한다.
(function () {
  var root = document.querySelector('[data-ssd]');
  if (!root) return;
  var modal = document.getElementById('sea-survey-draw-modal');
  if (modal) document.body.appendChild(modal);  // 카드·폼 안에 두면 쌓임 순서가 꼬일 수 있어 body로 옮긴다
  var fileInput = document.getElementById('ssd-file');
  var canvas = document.getElementById('ssd-canvas');
  var empty = document.getElementById('ssd-empty');
  var saveBtn = document.getElementById('ssd-save');
  var adjust = { dx: 'ssd-dx', dy: 'ssd-dy', sx: 'ssd-sx', sy: 'ssd-sy' };
  var img = null, data = null, loading = null, baseName = 'map';

  function loadData() {
    if (!loading) {
      loading = fetch(root.dataset.url, { credentials: 'same-origin' })
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function (d) { data = d; return d; })
        .catch(function (e) { loading = null; throw e; });  // 실패하면 다음에 다시 받는다
    }
    return loading;
  }

  function val(key) {
    var v = parseFloat(document.getElementById(adjust[key]).value);
    return isNaN(v) ? (key === 'sx' || key === 'sy' ? 100 : 0) : v;
  }

  function draw() {
    if (!img || !data) return;
    var W = img.naturalWidth, H = img.naturalHeight;
    canvas.width = W;
    canvas.height = H;
    var ctx = canvas.getContext('2d');
    ctx.drawImage(img, 0, 0);
    var kx = W / data.map_w * val('sx') / 100, ky = H / data.map_h * val('sy') / 100;
    var dx = val('dx'), dy = val('dy');
    var u = Math.max(W / data.map_w, 0.8);  // 4096px 지도 기준 크기를 이미지 크기에 맞춘다(작은 지도도 선이 보이게 하한)
    // 이음매를 넘는 경로는 지도 한 장 폭만큼 옮겨 양쪽에 한 번 더 그린다(캔버스 밖은 잘림)
    var shifts = [-data.map_w, 0, data.map_w];
    function pt(p, s) { return [(p[0] + s) * kx + dx, p[1] * ky + dy]; }

    ctx.lineCap = 'round';
    ctx.strokeStyle = 'rgb(255,220,0)';
    ctx.lineWidth = 2 * u;
    data.seas.forEach(function (pts) {
      pts.forEach(function (p) {
        if (p[2] < 0) return;
        ctx.setLineDash(p[3] || pts[p[2]][3] ? [4 * u, 4 * u] : []);
        shifts.forEach(function (s) {
          var a = pt(pts[p[2]], s), b = pt(p, s);
          ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
        });
      });
    });
    ctx.setLineDash([]);
    // 점: 경유점 → 예비 → 시작점 순서(시작점이 위에 보이게)
    [['via', 'rgb(240,240,240)', 3], ['spare', 'rgb(190,75,219)', 3], ['start', 'rgb(255,0,0)', 4]].forEach(function (kind) {
      data.seas.forEach(function (pts) {
        pts.forEach(function (p) {
          if ((p[2] < 0 ? 'start' : p[3] ? 'spare' : 'via') !== kind[0]) return;
          shifts.forEach(function (s) {
            var c = pt(p, s);
            ctx.beginPath(); ctx.arc(c[0], c[1], kind[2] * u, 0, Math.PI * 2);
            ctx.fillStyle = kind[1]; ctx.fill();
            ctx.lineWidth = u; ctx.strokeStyle = 'rgb(20,20,20)'; ctx.stroke();
          });
        });
      });
    });
  }

  fileInput.addEventListener('change', function () {
    var file = fileInput.files[0];
    if (!file) return;
    baseName = file.name.replace(/\.[^.]+$/, '') || 'map';
    var url = URL.createObjectURL(file);
    var next = new Image();
    var loaded = new Promise(function (resolve, reject) { next.onload = resolve; next.onerror = reject; });
    next.src = url;
    Promise.all([loaded, loadData()]).then(function () {
      URL.revokeObjectURL(url);
      img = next;
      empty.classList.add('d-none');
      canvas.classList.remove('d-none');
      saveBtn.disabled = false;
      draw();
    }, function (e) {
      URL.revokeObjectURL(url);
      alert(e && e.type === 'error'
        ? '이미지를 읽지 못했습니다. PNG·JPG 같은 이미지 파일을 골라 주세요.'
        : '해역조사 경로 데이터를 받지 못했습니다. 잠시 뒤 다시 골라 주세요.');
    });
  });

  root.querySelectorAll('[data-ssd-adjust]').forEach(function (el) { el.addEventListener('input', draw); });
  document.getElementById('ssd-reset').addEventListener('click', function () {
    document.getElementById('ssd-dx').value = 0;
    document.getElementById('ssd-dy').value = 0;
    document.getElementById('ssd-sx').value = 100;
    document.getElementById('ssd-sy').value = 100;
    draw();
  });

  saveBtn.addEventListener('click', function () {
    if (!img) return;
    canvas.toBlob(function (blob) {
      var a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = baseName + '_해역조사.png';
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    }, 'image/png');
  });
})();
