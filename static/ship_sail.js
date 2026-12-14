// 선박 빌드 돛 계산 — 세로돛·가로돛을 주돛·부돛으로 나눠 재질 배율을 각각 내림해 더한다(인게임 방식)
(function (root) {
  // 주돛·부돛을 알 수 있는 선박의 너도밤나무(100%) 기준 [주, 부].
  // 대만 공식 상품 공지(2018~2019, 인벤 Meninblack 글이 인용)의 값을 한국 선박에 맞춘 것
  const PARTS = {
    "특수 용선C3": {"세로돛": [170, 45], "가로돛": [195, 120]},
    "특수 나폴리탄 갤리스": {"세로돛": [125, 120], "가로돛": [110, 0]},
    "특수 용선C2": {"세로돛": [130, 0], "가로돛": [150, 110]},
    "로얄 나폴리탄 갤리스": {"세로돛": [130, 125], "가로돛": [115, 0]},
    "개량 개조 오스만 갤리온": {"세로돛": [165, 105], "가로돛": [200, 190]},
    "개량 어드벤처·갤리": {"세로돛": [145, 115], "가로돛": [120, 90]},
  };
  const show = (parts, pct) => parts.reduce((sum, x) => sum + Math.floor(x * pct / 100), 0);

  // 기본 재질(배율 from%)에서 보이는 값 d가 나오는 [주, 부] 후보. 100% 재질 선박 대부분이 5의 배수라 둘 다 5의 배수로 가정
  function candidates(d, from) {
    const out = [];
    const lo = Math.floor(d * 100 / from) - 5, hi = Math.ceil((d + 2) * 100 / from) + 5;
    for (let s = Math.max(0, lo - lo % 5); s <= hi; s += 5) {
      for (let a = 0; a * 2 <= s; a += 5) {
        if (show([s - a, a], from) === d) out.push([s - a, a]);
      }
    }
    return out;
  }

  // 선박 name의 성능 k(세로돛·가로돛)가 기본 재질 from%에서 d일 때, 재질 to%에서의 값 [최소, 최대].
  // 주돛·부돛을 모르면 나누는 방법에 따라 1 차이가 날 수 있어 범위로 준다. 5의 배수 후보가 없으면 예전처럼 반올림한다
  function sailRange(name, k, d, from, to) {
    if (d == null) return null;
    from = from || 100;
    to = to || from;
    const known = PARTS[name] && PARTS[name][k];
    if (known) return [show(known, to), show(known, to)];
    if (from === to) return [d, d];
    const values = candidates(d, from).map((p) => show(p, to));
    if (!values.length) {
      const v = Math.round(d * 100 / from * to / 100);
      return [v, v];
    }
    return [Math.min(...values), Math.max(...values)];
  }

  root.shipSail = {sailRange, PARTS};
  if (typeof module !== "undefined") module.exports = root.shipSail;
})(typeof window !== "undefined" ? window : globalThis);
