// 생산 페이지 입력 처리 — 값을 바꿔도 제출하지 않고, 같은 재료 행을 맞추고 재계산 버튼으로 변경 사실을 알린다
(function () {
  var countEdited = false;

  function markChanged(form) {
    form.querySelectorAll('[data-recalc]').forEach(function (b) {
      b.classList.replace('btn-primary', 'btn-warning');
      b.textContent = '재계산 (변경 있음)';
    });
  }

  document.addEventListener('change', function (e) {
    var t = e.target;
    var form = t.form;
    if (!form || !form.hasAttribute('data-produce-form')) return;
    if (t.matches('[data-skip-toggle]')) {
      // 체크 해제 = 이미 있는 재료. 해제된 칸만 hidden skip이 제출된다. 같은 재료의 다른 행도 같이 바꾼다.
      var skipKey = t.nextElementSibling.value;
      form.querySelectorAll('[data-skip-toggle]').forEach(function (box) {
        if (box.nextElementSibling.value === skipKey) {
          box.checked = t.checked;
          box.nextElementSibling.disabled = t.checked;
        }
      });
    } else if (!t.name) {
      return;  // 동선 정류지 체크, 검색창처럼 계산에 안 들어가는 칸
    } else if (t.name.indexOf('src_') === 0) {
      // 서버는 같은 이름의 첫 값을 읽으므로 같은 재료의 다른 행도 같은 값으로 맞춘다
      form.querySelectorAll('[name="' + CSS.escape(t.name) + '"]').forEach(function (o) { o.value = t.value; });
    }
    var fill = form.elements.fill;
    if (fill) {
      // 재료·슬롯을 바꾸면 재계산 때 제작 횟수를 창고 최대값으로 채운다. 횟수를 직접 고쳤으면 그 값을 쓴다.
      if (t.matches('[data-count]')) {
        countEdited = true;
        fill.disabled = true;
      } else if (t.matches('[data-fill-on-change]') && !countEdited) {
        fill.disabled = false;
      }
    }
    markChanged(form);
  });
})();
