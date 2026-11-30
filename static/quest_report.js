// 퀘스트 통합 공략의 보고 옵션 — 의뢰 장소 돌아가기를 체크하면 보고 도시를 막고, 옵션을 바꾸면 바로 다시 계산한다
(function () {
  var form = document.querySelector('[data-quest-report-form]');
  if (!form || form.closest('[data-share-snapshot]')) return;  // 공유 화면은 읽기 전용(share_view.js가 입력을 끔)
  var back = form.querySelector('[data-quest-return]');
  var input = form.querySelector('input[name="report"]');
  var picker = input.nextElementSibling;

  function sync() {
    input.disabled = back.checked;  // 비활성 칸은 제출되지 않는다
    picker.disabled = back.checked;
  }

  form.addEventListener('change', function () {
    sync();
    form.submit();
  });
  sync();
})();
