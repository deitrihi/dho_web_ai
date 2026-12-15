// 상세 화면 '완료' 팝업의 캐릭터 체크박스를 바로 저장한다(plan-character-completion.md) — 연결로 완료된 캐릭터는 직접 체크를 풀어도 완료로 남는다
(function () {
  var modal = document.getElementById('completion-modal');
  if (!modal) return;
  var count = document.querySelector('[data-completion-count]');
  var error = modal.querySelector('[data-completion-error]');
  var rows = modal.querySelectorAll('[data-completion-row]');

  function updateCount() {
    var n = 0;
    rows.forEach(function (r) { if (r.querySelector('input').checked) n++; });
    count.textContent = n + '/' + rows.length;
  }

  modal.addEventListener('change', function (e) {
    var box = e.target;
    if (!box.matches('input[type=checkbox]')) return;
    var row = box.closest('[data-completion-row]');
    var done = box.checked;
    box.disabled = true;
    error.classList.add('d-none');
    fetch(modal.dataset.completionUrl, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({
        character_id: Number(box.value), category: modal.dataset.category,
        item_id: Number(modal.dataset.itemId), done: done,
      }),
    }).then(function (r) {
      if (!r.ok) throw new Error(String(r.status));
      // 퀘스트 등 출처로 완료된 캐릭터는 출처에서 풀어야 한다 — 체크된 채 잠근다
      if (!done && row.dataset.derived === '1') { box.checked = true; return; }
      box.disabled = false;
    }).catch(function () {
      box.checked = !done;
      box.disabled = false;
      error.classList.remove('d-none');
    }).then(updateCount);
  });
})();
