// 저장 막대의 "공유하기" — 지금 결과(주소의 입력)로 공유 페이지를 만들고 주소를 보여주고 복사한다(plan-share-link.md)
(function () {
  var box = document.querySelector('[data-share]');
  if (!box) return;
  var button = box.querySelector('[data-share-button]');
  var result = box.querySelector('[data-share-result]');
  var link = box.querySelector('[data-share-link]');
  var status = box.querySelector('[data-share-status]');
  var MESSAGES = { 429: '공유가 너무 많아 잠시 후 다시 시도하세요.', 413: '결과가 너무 커서 공유할 수 없습니다.' };

  function copy() {
    link.select();
    var done = function () { status.textContent = '주소를 복사했습니다.'; };
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(link.value).then(done, function () { status.textContent = '주소를 직접 복사하세요.'; });
    } else {
      try { document.execCommand('copy'); done(); } catch (e) { status.textContent = '주소를 직접 복사하세요.'; }
    }
  }

  button.addEventListener('click', function () {
    button.disabled = true;
    status.textContent = '공유 주소를 만드는 중…';
    fetch(box.dataset.shareUrl, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
      // 저장 결과 화면은 보고 있는 버전을, 그 밖의 화면은 지금 주소의 입력을 공유한다
      body: JSON.stringify(box.dataset.savedVersion ? { saved_version_id: Number(box.dataset.savedVersion) }
                                                    : { path: box.dataset.path, query: box.dataset.query }),
    }).then(function (r) {
      if (!r.ok) throw new Error(MESSAGES[r.status] || '공유 주소를 만들지 못했습니다.');
      return r.json();
    }).then(function (data) {
      // GA4 공유 횟수 — gtag는 공개 페이지에만 있다(plan-ga4-events.md)
      if (window.gtag) {
        var path = box.dataset.path || '';
        gtag('event', 'share', {
          method: 'link',
          content_type: box.dataset.savedVersion ? 'saved' : /\/compare$/.test(path) ? 'compare'
                      : /\/recipe\/\d+\/produce$/.test(path) ? 'recipe_produce' : 'produce',
        });
      }
      link.value = data.url;
      result.hidden = false;
      status.textContent = '';
      copy();
    }).catch(function (e) {
      status.textContent = e.message;
    }).finally(function () {
      button.disabled = false;
    });
  });
  box.querySelector('[data-share-copy]').addEventListener('click', copy);
})();
