// 선박 빌드 강화 비용 — 회차별 특수조선 강화 허가증 장수(선박 크기별로 회차마다 늘고 10장에서 멈춤)와 두캇
(function (root) {
  // 회차마다 늘어나는 장수: 소형 1, 중형 2, 대형 3 (사용자 2026-12-16). '소형2' 같은 크기 이름은 숫자를 떼고 본다
  const STEP = {"소형": 1, "중형": 2, "대형": 3};
  const MAX_PERMITS = 10;
  // 두캇은 지금은 모두 0으로 기록한다(사용자 2026-12-16)
  const DUCATS_PER_ROUND = 0;

  // n번째 강화(1부터)에 드는 허가증 장수. 대형은 1강 3장, 2강 6장, 3강 9장, 4강부터 10장
  function permits(size, n) {
    const step = STEP[String(size || "").replace(/\d+$/, "")] || 0;
    return Math.min(MAX_PERMITS, step * n);
  }

  // 회차 번호 목록의 합 {permits, ducats}
  function cost(size, rounds) {
    return rounds.reduce((sum, n) => ({permits: sum.permits + permits(size, n), ducats: sum.ducats + DUCATS_PER_ROUND}),
                         {permits: 0, ducats: 0});
  }

  root.shipEnhCost = {permits, cost};
  if (typeof module !== "undefined") module.exports = root.shipEnhCost;
})(typeof window !== "undefined" ? window : globalThis);
