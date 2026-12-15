// 선박 빌드 돛 계산 — 세로돛·가로돛을 주돛·부돛으로 나눠 재질 배율을 각각 내림해 더한다(인게임 방식)
(function (root) {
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

  // 선박 s의 성능 k(세로돛·가로돛)가 기본 재질 from%에서 s[k]일 때, 재질 to%에서의 값 [최소, 최대].
  // 정제 데이터의 주돛·부돛(s["주세로돛"]·s["부세로돛"] 등, 너도밤나무 100% 기준)이 있으면 그 값으로 정확히 계산한다.
  // 없으면(다시 적재하기 전) 나누는 방법에 따라 1 차이가 날 수 있어 범위로 준다. 5의 배수 후보가 없으면 예전처럼 반올림한다
  function sailRange(s, k, from, to) {
    const d = s[k];
    if (d == null) return null;
    from = from || 100;
    to = to || from;
    if (from === to) return [d, d];
    const main = s["주" + k];
    if (main != null) {
      const v = show([main, s["부" + k] || 0], to);
      return [v, v];
    }
    const values = candidates(d, from).map((p) => show(p, to));
    if (!values.length) {
      const v = Math.round(d * 100 / from * to / 100);
      return [v, v];
    }
    return [Math.min(...values), Math.max(...values)];
  }

  root.shipSail = {sailRange};
  if (typeof module !== "undefined") module.exports = root.shipSail;
})(typeof window !== "undefined" ? window : globalThis);
