// 선박 빌드 전용함 스킬 — 선박 크기·추진 방식 때문에 달 수 없는 스킬을 가리는 규칙
(function (root) {
  // 제한이 있는 스킬만 {이름(띄어쓰기 없이): [크기들, 추진 방식]}. 여기 없는 스킬은 제한 없음
  // 정제 데이터에는 전용함 가능 여부만 있어 일본 위키의 표로 정했다(출처는 context-notes-ship-exclusive-skill.md)
  const LIMITS = {
    "직격저지": [["소형", "중형"], null],
    "파괴공작": [["소형", "중형"], null],
    "부관실": [["중형", "대형"], null],
    "선박관리실": [["대형"], null],
    "급가속": [["소형", "중형"], "범선"],
    "작렬탄": [["중형", "대형"], "범선"],
    "사령탑": [["대형"], "범선"],
    "중량포격": [null, "범선"],
    "장갑열화탄": [null, "범선"],
    "특수연막탄": [null, "범선"],
    "강화충각": [null, "갤리"],
    "노젓기보조": [null, "갤리"],
    "선제공격": [null, "갤리"],
  };

  // 달 수 없으면 '소형·중형 범선만' 같은 이유, 달 수 있으면 "". '대형1' 같은 크기 이름은 숫자를 떼고 본다.
  // 크기나 추진 방식을 모르는 선박은 그 조건으로 막지 않는다
  function blockedBy(skill, size, drive) {
    const [sizes, only] = LIMITS[String(skill).replace(/\s/g, "")] || [null, null];
    const s = String(size || "").replace(/\d+$/, "");
    if (!(sizes && s && !sizes.includes(s)) && !(only && drive && drive !== only)) return "";
    return [sizes && sizes.join("·"), only].filter(Boolean).join(" ") + "만";
  }

  root.shipExclusiveSkill = {blockedBy};
  if (typeof module !== "undefined") module.exports = root.shipExclusiveSkill;
})(typeof window !== "undefined" ? window : globalThis);
