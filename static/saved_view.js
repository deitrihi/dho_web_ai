// 저장 화면(/saved/<id>)의 스냅샷 안 계산 폼을 원래 페이지로 보내도록 바꾼다 — 입력을 바꿔 재계산하면 원래 페이지에서 계산되고, saved=<id>가 따라가서 "새 버전으로 저장"할 수 있다
(function () {
  var snap = document.querySelector('[data-saved-snapshot]');
  if (!snap) return;
  snap.querySelectorAll('form').forEach(function (f) {
    if ((f.getAttribute('method') || 'get').toLowerCase() !== 'get') return;
    f.setAttribute('action', snap.dataset.livePath);
    var input = document.createElement('input');
    input.type = 'hidden';
    input.name = 'saved';
    input.value = snap.dataset.savedId;
    f.append(input);
  });
})();
