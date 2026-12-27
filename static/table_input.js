// 새 항목 등록 화면의 표 칸(탭 구분 글자 textarea)을 칸별 입력 표로 바꾸는 스크립트. 값은 계속 textarea에 탭 구분 글자로 모아 보낸다
(function () {
  document.querySelectorAll('textarea[data-columns]').forEach(function (ta) {
    var columns = JSON.parse(ta.dataset.columns);
    var hints = JSON.parse(ta.dataset.hints);
    var title = ta.closest('div').querySelector('strong').textContent;

    var table = document.createElement('table');
    table.className = 'table table-bordered table-sm align-middle mb-1';
    var headRow = table.createTHead().insertRow();
    columns.concat('').forEach(function (c) {
      var th = document.createElement('th');
      th.className = 'small';
      th.textContent = c;
      headRow.appendChild(th);
    });
    var body = table.createTBody();

    function sync() {
      var lines = Array.from(body.rows).map(function (tr) {
        return Array.from(tr.querySelectorAll('input')).map(function (i) { return i.value.trim(); });
      }).filter(function (cells) { return cells.some(Boolean); });
      ta.value = lines.length ? [columns].concat(lines).map(function (l) { return l.join('\t'); }).join('\n') : '';
    }

    function addRow(values) {
      var tr = body.insertRow();
      columns.forEach(function (c, n) {
        var input = document.createElement('input');
        input.type = 'text';
        input.className = 'form-control form-control-sm';
        input.style.minWidth = '6rem';
        input.placeholder = hints[n];
        input.setAttribute('aria-label', title + ' ' + c);
        input.value = (values && values[n]) || '';
        tr.insertCell().appendChild(input);
      });
      var del = document.createElement('button');
      del.type = 'button';
      del.className = 'btn btn-sm btn-outline-secondary';
      del.textContent = '✕';
      del.setAttribute('aria-label', title + ' 행 삭제');
      del.addEventListener('click', function () { tr.remove(); sync(); });
      tr.insertCell().appendChild(del);
      return tr;
    }

    // 엑셀에서 여러 칸을 복사해 붙여넣으면 그 칸부터 오른쪽·아래로 채운다
    body.addEventListener('paste', function (ev) {
      var text = ev.clipboardData.getData('text/plain').replace(/\r\n/g, '\n').replace(/\n$/, '');
      if (!/[\t\n]/.test(text)) return;
      ev.preventDefault();
      var tr = ev.target.closest('tr');
      var col = ev.target.closest('td').cellIndex;
      text.split('\n').forEach(function (line, r) {
        if (r) tr = tr.nextElementSibling || addRow();
        var inputs = tr.querySelectorAll('input');
        line.split('\t').forEach(function (v, c) { if (inputs[col + c]) inputs[col + c].value = v.trim(); });
      });
      sync();
    });
    body.addEventListener('input', sync);

    var lines = ta.value.split('\n').slice(1).filter(function (l) { return l.trim(); });
    lines.forEach(function (l) { addRow(l.split('\t')); });
    if (!lines.length) addRow();

    var add = document.createElement('button');
    add.type = 'button';
    add.className = 'btn btn-sm btn-outline-primary';
    add.textContent = '+ 행 추가';
    add.setAttribute('aria-label', title + ' 행 추가');
    add.addEventListener('click', function () { addRow().querySelector('input').focus(); });

    var wrap = document.createElement('div');
    wrap.className = 'table-responsive';
    wrap.appendChild(table);
    ta.before(wrap, add);
    ta.hidden = true;
  });
  document.querySelectorAll('[data-table-help]').forEach(function (p) {
    p.textContent = '칸마다 입력하고, 줄이 더 필요하면 행을 추가하세요. 엑셀에서 복사한 여러 칸도 그대로 붙여넣을 수 있습니다.';
  });
})();
