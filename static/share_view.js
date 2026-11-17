// 공유 페이지(/public/s/<token>)의 스냅샷을 읽기 전용으로 만든다 — 입력·선택·버튼을 끄고 재계산·빼기·비우기·검색은 숨긴다. 동선 지도 보기는 남긴다
(function () {
  var snap = document.querySelector('[data-share-snapshot]');
  if (!snap) return;
  var HIDE = '[data-recalc], [type="submit"], [data-compare-clear], [data-compare-remove], [data-produce-clear], ' +
             '[data-produce-remove], [data-route-reset], [data-input-hint], #compare-search, #produce-cart-search, ' +
             '[data-quest-clear], [data-quest-remove], #quest-cart-search';
  // 지도 모달과 그 여는 버튼은 보기 전용이라 그대로 쓴다
  var KEEP = '[data-bs-target="#route-map-modal"], #route-map-modal button';
  snap.querySelectorAll(HIDE).forEach(function (el) { el.hidden = true; el.classList.add('d-none'); });
  snap.querySelectorAll('input, select, textarea, button').forEach(function (el) {
    if (!el.matches(KEEP)) el.disabled = true;
  });
  snap.querySelectorAll('form').forEach(function (f) {
    f.addEventListener('submit', function (ev) { ev.preventDefault(); });
  });
})();
