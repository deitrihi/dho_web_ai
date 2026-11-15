// webapp 항목 페이지 댓글 입력칸·정보 수정 화면 설명/텍스트 칸에 클립보드 이미지를 붙여넣으면 서버를 거쳐 위키 에셋에 올리고 이미지 Markdown을 넣는 스크립트
// 서버(POST data-image-url)가 댓글봇 계정으로 업로드한다 — webapp에선 사용자의 위키 로그인 쿠키를 못 읽어서.
(function () {
  document.querySelectorAll('[data-image-url]').forEach(function (ta) {
    // 업로드 중에 사용자가 계속 타이핑해도 맞는 위치를 바꾸도록 자리 표시 문자열을 찾아서 교체한다.
    function replacePlaceholder(placeholder, text) {
      var idx = ta.value.indexOf(placeholder);
      if (idx === -1) return;
      ta.value = ta.value.slice(0, idx) + text + ta.value.slice(idx + placeholder.length);
    }

    ta.addEventListener('paste', function (ev) {
      var items = (ev.clipboardData && ev.clipboardData.items) || [];
      var file = null;
      for (var i = 0; i < items.length; i++) {
        if (items[i].kind === 'file' && items[i].type.indexOf('image/') === 0) { file = items[i].getAsFile(); break; }
      }
      if (!file) return;
      ev.preventDefault();
      var placeholder = '![업로드 중…](' + Date.now() + ')';
      ta.setRangeText(placeholder, ta.selectionStart, ta.selectionEnd, 'end');
      var form = new FormData();
      form.append('image', file, file.name || 'paste');
      fetch(ta.dataset.imageUrl, { method: 'POST', body: form, credentials: 'same-origin' })
        .then(function (r) {
          return r.json().catch(function () { return {}; }).then(function (d) {
            if (!r.ok || !d.markdown) throw new Error(d.error || ('업로드 실패 (' + r.status + ')'));
            replacePlaceholder(placeholder, d.markdown);
          });
        })
        .catch(function (e) {
          replacePlaceholder(placeholder, '');
          alert('이미지 붙여넣기에 실패했어요: ' + e.message);
        });
    });
  });
})();
