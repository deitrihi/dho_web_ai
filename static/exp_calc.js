// 레벨업 계산(/exp-calc) — 보고 경험치로 오르는 레벨, 버려지는 경험치, 3레벨이 오르는 전투보고 척수를 구한다(context-notes-exp-calc.md)
const EXP_MAX_UP = 3;  // 한 번에 오르는 레벨. 그러고 남는 경험치는 버려진다
const EXP_MAX_SHIPS = 200;

// 전투보고 경험치 — 보고할 때의 총 척수가 든 구간에 따라 1척당 값에 곱하는 수가 바뀐다
function battleExp(perShip, ships) {
  const factor = ships <= 50 ? ships
    : ships <= 100 ? ships * 1.5 + 0.5
    : ships <= 150 ? ships * 2
    : ships < EXP_MAX_SHIPS ? ships * 2.5 - 0.5
    : ships * 3 - 1;
  return Math.floor(perShip * factor);
}

// 보정한 경험치. 펜던트는 게임 표시대로 이벤트에 더한다(3배 이벤트 +200%, 해신 +50% → +250%, 곧 3.5배). 1e-6은 1.3 같은 배율의 부동소수점 오차로 1이 깎이지 않게 한다
const bonusExp = (exp, b) => Math.floor(exp * (b.event + b.tarot + b.pendant - 1) * b.mentor + 1e-6);

// table: 현재 레벨 → 다음 레벨까지 필요한 경험치 배열. 지금부터 1, 2, 3레벨 오르는 데 필요한 경험치
function needs(table, level, current) {
  const out = [];
  let sum = -current;
  for (const need of table.slice(level, level + EXP_MAX_UP)) out.push(sum += need);
  return out;
}

function levelUp(table, level, current, gain) {
  const need = needs(table, level, current), up = need.filter((n) => gain >= n).length;
  const full = up === need.length;  // 3레벨이 올랐거나 만렙
  return {
    level: level + up,
    up,
    current: full ? 0 : up ? gain - need[up - 1] : current + gain,
    lost: full ? gain - (need[up - 1] || 0) : 0,
  };
}

// 이 경험치를 버리지 않고 다 받는 가장 낮은 레벨(그 레벨이 막 됐을 때 기준). 없으면 null
function noLossLevel(table, gain) {
  for (let lv = 0; lv < table.length; lv++) if (levelUp(table, lv, 0, gain).lost === 0) return lv;
  return null;
}

// 경험치가 need 이상이 되는 가장 적은 척수. 200척으로도 모자라면 null
function shipsFor(perShip, bonus, need) {
  for (let n = 1; n <= EXP_MAX_SHIPS; n++) if (bonusExp(battleExp(perShip, n), bonus) >= need) return n;
  return null;
}

// 목표 레벨까지의 보고 계획. report(need)는 이번에 쓸 만큼의 경험치 need를 받아 보고 하나 {gain, ships}를 정한다(퀘스트는 늘 같다)
// groups: 이어지는 같은 보고를 묶은 것. 경험치가 없는 보고면 null
function plan(table, level, current, target, report) {
  const groups = [];
  let reports = 0, lost = 0;
  while (level < target) {
    const need = needs(table, level, current), r = report(need[Math.min(EXP_MAX_UP, target - level) - 1]), from = level;
    if (!(r.gain > 0)) return null;
    // 다음 레벨까지 여러 번 걸리면 레벨이 오르기 직전까지 한꺼번에 센다
    const times = Math.max(1, Math.ceil(need[0] / r.gain) - 1);
    if (need[0] > r.gain) current += times * r.gain;
    else {
      const up = levelUp(table, level, current, r.gain);
      ({level, current} = up);
      lost += up.lost;
    }
    reports += times;
    const last = groups.at(-1);
    if (last && last.ships === r.ships) { last.count += times; last.to = level; }
    else groups.push({ships: r.ships, count: times, from, to: level});
  }
  return {level, reports, lost, groups};
}

// 전투보고 계획 — 매번 3레벨(또는 목표)을 딱 채우는 가장 적은 척수, 모자라면 200척
const battlePlan = (table, level, current, target, perShip, bonus) => plan(table, level, current, target, (need) => {
  const ships = shipsFor(perShip, bonus, need) || EXP_MAX_SHIPS;
  return {ships, gain: bonusExp(battleExp(perShip, ships), bonus)};
});

if (typeof module !== "undefined") module.exports = {battleExp, bonusExp, needs, levelUp, noLossLevel, shipsFor, plan, battlePlan};

if (typeof document !== "undefined") (function () {
  const form = document.querySelector("[data-exp-calc]");
  if (!form) return;
  const {table, bonus, seas} = JSON.parse(document.getElementById("exp-config").textContent);
  const out = document.querySelector("[data-exp-result]"), f = form.elements;
  const num = (n) => n.toLocaleString("ko-KR");
  const read = (el) => { const s = el.value.replace(/[,\s]/g, ""); return /^\d+$/.test(s) ? Number(s) : s ? NaN : 0; };
  const li = (label, value) => `<tr><th scope="row" class="fw-normal text-body-secondary">${label}</th><td class="text-end">${value}</td></tr>`;

  function render() {
    const battle = f.kind.value === "battle", rows = table[f.who.value];
    form.querySelectorAll("[data-kind]").forEach((el) => { el.hidden = el.dataset.kind !== f.kind.value; });
    const level = read(f.level), current = read(f.current), ships = read(f.ships), reward = read(f.reward);
    const error = !(level < rows.length) ? `레벨은 0~${rows.length - 1} 사이로 적어 주세요.`
      : !(current < rows[level]) ? `${level}레벨의 현재 경험치는 ${num(rows[level] - 1)} 이하로 적어 주세요.`
      : battle && !(ships <= EXP_MAX_SHIPS) ? `척수는 ${EXP_MAX_SHIPS} 이하로 적어 주세요.`
      : !battle && isNaN(reward) ? "보고 경험치는 숫자로 적어 주세요." : "";
    if (error) { out.innerHTML = `<p class="text-danger mb-0">${error}</p>`; return; }

    const b = {event: bonus["이벤트"][f.event.value], tarot: bonus["세계 타롯"][f.tarot.value],
               pendant: bonus["펜던트"][f.pendant.value], mentor: bonus["멘토"][f.mentor.value]};
    const per = seas[f.sea.value], gain = bonusExp(battle ? battleExp(per, ships) : reward, b);
    const r = levelUp(rows, level, current, gain), need = needs(rows, level, current);
    let html = `<p class="h5">${r.up ? `${level} → ${r.level}레벨 (${r.up}레벨 상승)` : "레벨이 오르지 않습니다"}</p>
      <table class="table table-sm mb-3"><tbody>${li("받는 경험치", num(gain))}${li("보고 후 현재 경험치", num(r.current))}
      ${li("버려지는 경험치", r.lost ? `<strong class="text-danger">${num(r.lost)}</strong>` : "0")}</tbody></table>`;
    html += `<h2 class="h6">${battle ? "몇 척에 보고하면 되나" : "필요한 경험치"}</h2>
      <table class="table table-sm mb-2"><tbody>${need.map((n, i) => {
        const s = battle ? shipsFor(per, b, n) : null;
        return li(`${i + 1}레벨 상승 (${level + i + 1}레벨)`, num(n) + (battle ? ` · <strong>${s ? `${s}척` : "200척으로 부족"}</strong>` : ""));
      }).join("")}</tbody></table>`;
    if (!battle && r.lost) {
      const lv = noLossLevel(rows, gain);
      html += `<p class="small mb-0">${lv === null ? "어느 레벨에서 보고해도 일부가 버려집니다." : `${lv}레벨부터 보고하면 버려지는 경험치가 없습니다.`}</p>`;
    }
    out.innerHTML = html + planHtml(rows, level, current, battle, per, b, gain);
  }

  function planHtml(rows, level, current, battle, per, b, gain) {
    if (!f.target.value.trim()) return "";
    const target = read(f.target), title = '<h2 class="h6 mt-3">목표 레벨까지</h2>';
    if (!(target > level && target <= rows.length)) return `${title}<p class="text-danger mb-0">목표 레벨은 ${level + 1}~${rows.length} 사이로 적어 주세요.</p>`;
    const p = battle ? battlePlan(rows, level, current, target, per, b) : plan(rows, level, current, target, () => ({gain}));
    if (!p) return `${title}<p class="mb-0">받는 경험치가 없어 계산할 수 없습니다.</p>`;
    const lost = p.lost ? ` 버려지는 경험치는 모두 ${num(p.lost)}입니다.` : "";
    if (!battle) return `${title}<p class="mb-0">이 퀘스트를 <strong>${num(p.reports)}번</strong> 보고하면 ${p.level}레벨이 됩니다.${lost}</p>`;
    let n = 0;
    const ships = p.groups.reduce((sum, g) => sum + g.ships * g.count, 0);
    return `${title}<p class="mb-2"><strong>${num(p.reports)}번</strong> 보고, 모두 ${num(ships)}척입니다.${lost}</p>
      <table class="table table-sm mb-0"><thead><tr><th scope="col">순서</th><th scope="col" class="text-end">보고할 척수</th><th scope="col" class="text-end">레벨</th></tr></thead><tbody>${p.groups.map((g) => {
        const first = n + 1;
        n += g.count;
        return `<tr><td>${num(first)}${g.count > 1 ? `~${num(n)}` : ""}번째</td><td class="text-end"><strong>${g.ships}척</strong>${g.count > 1 ? `씩 ${num(g.count)}번` : ""}</td><td class="text-end">${g.from === g.to ? g.from : `${g.from} → ${g.to}`}</td></tr>`;
      }).join("")}</tbody></table>`;
  }
  form.addEventListener("input", render);
  form.addEventListener("submit", (e) => e.preventDefault());
  render();
})();
