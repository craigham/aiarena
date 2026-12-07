// Comparable win/loss signals derived from a replay timeline.
// Fight points are about one minute apart. Stats points are the economy snapshots.

const LOOPS_PER_SECOND = 22.4;
const LOOPS_PER_MINUTE = LOOPS_PER_SECOND * 60;
const CLOSE_TO_BASE = 30;
const SHARP_LOSS = 200;
const MILITARY = { offense: true, defense: true };

export function timelinePoints(timeline) {
  if (!timeline) return [];
  if (Array.isArray(timeline)) {
    if (timeline.length && Array.isArray(timeline[0])) return timeline[0];
    return timeline;
  }
  if (Array.isArray(timeline.list)) return timeline.list;
  return [];
}

export function explainResult(timeline, options = {}) {
  const points = timelinePoints(timeline);
  const fights = points.filter(point => point && point.type === "fight" && point.players);
  const stats = points.filter(point => point && point.type === "stats" && point.players);
  if (!fights.length && !stats.length) return null;

  const winner = options.winner === 1 || options.winner === 2 ? options.winner : 0;
  const names = {
    1: playerName(options, 1),
    2: playerName(options, 2),
  };

  const endWorkers = workersAt(stats, Infinity);
  const totalValue = totalValueAt(stats);
  const lostValue = [0, 0];
  const workersLost = [0, 0];
  const zones = [{ own: 0, enemy: 0, map: 0 }, { own: 0, enemy: 0, map: 0 }];
  const basesLost = [[], []];
  let sharpest = null;
  let largest = [null, null];
  const firstArmy = [null, null];
  const natural = [null, null];
  const firstUpgrade = [null, null];
  const minutes = [];

  for (const fight of fights) {
    const present = [military(side(fight, 1), false), military(side(fight, 2), false)];
    const alive = [military(side(fight, 1), true), military(side(fight, 2), true)];
    const loss = [lossOf(side(fight, 1)), lossOf(side(fight, 2))];
    const workerCount = workersAt(stats, minuteEnd(fight));

    for (const index of [0, 1]) {
      const pid = index + 1;
      const player = side(fight, pid);
      lostValue[index] += loss[index];
      workersLost[index] += diedOf(player, "worker");
      countZones(zones[index], player, side(fight, pid === 1 ? 2 : 1));
      collectBases(basesLost[index], fight, player);
      noteFirst(firstArmy, index, firstMilitary(player, fight.start));
      noteNatural(natural, index, player, fight.start);
      noteUpgrade(firstUpgrade, index, player, fight.start);
      if (!largest[index] || present[index].value > largest[index].snapshot.value) {
        largest[index] = { loop: fight.start, snapshot: present[index] };
      }
    }

    if (!sharpest || Math.max(loss[0], loss[1]) > Math.max(sharpest.loss[0], sharpest.loss[1])) {
      sharpest = {
        loop: fight.start,
        loss,
        detail: [diedText(side(fight, 1)), diedText(side(fight, 2))],
      };
    }

    minutes.push({
      clock: formatClock(fight.start),
      workers: workerCount,
      army: [present[0].value, present[1].value],
      loss,
    });
  }

  const endArmy = fights.length
    ? [military(side(fights[fights.length - 1], 1), true), military(side(fights[fights.length - 1], 2), true)]
    : [emptyMilitary(), emptyMilitary()];

  if (sharpest && Math.max(sharpest.loss[0], sharpest.loss[1]) < SHARP_LOSS) sharpest = null;

  const rows = [];
  pushRow(rows, "first-army", "First army", armyTime(firstArmy[0]), armyTime(firstArmy[1]));
  pushRow(rows, "natural", "Natural", natural[0] ? formatClock(natural[0]) : "—", natural[1] ? formatClock(natural[1]) : "—");
  if (firstUpgrade[0] || firstUpgrade[1]) {
    pushRow(rows, "first-upgrade", "First upgrade", upgradeText(firstUpgrade[0]), upgradeText(firstUpgrade[1]));
  }
  pushRow(rows, "workers-end", "Workers at end", formatCount(endWorkers[0]), formatCount(endWorkers[1]));
  pushRow(rows, "total-value", "Total value", formatCount(totalValue[0]), formatCount(totalValue[1]));
  pushRow(rows, "largest-army", "Largest army", snapshotText(largest[0]), snapshotText(largest[1]));
  pushRow(rows, "army-end", "Army at end", armyText(endArmy[0]), armyText(endArmy[1]));
  pushRow(rows, "lost-value", "Lost value", formatCount(lostValue[0]), formatCount(lostValue[1]));
  pushRow(rows, "workers-lost", "Workers lost", formatCount(workersLost[0]), formatCount(workersLost[1]));
  if (sharpest) {
    pushRow(
      rows,
      "sharpest-loss",
      "Sharpest loss",
      lossText(sharpest, 0),
      lossText(sharpest, 1),
    );
  }
  if (basesLost[0].length || basesLost[1].length) {
    pushRow(rows, "bases-lost", "Bases lost", baseText(basesLost[0]), baseText(basesLost[1]));
  }
  pushRow(rows, "loss-locations", "Where losses clustered", locationText(zones[0]), locationText(zones[1]));

  return {
    winner,
    headline: headline({ names, winner, sharpest, basesLost, endWorkers }),
    rows,
    minutes: selectMinutes(minutes),
  };
}

function headline({ names, winner, sharpest, basesLost, endWorkers }) {
  const sentences = [];
  const name = (pid) => names[pid];

  if (winner) sentences.push(name(winner) + " won.");

  if (sharpest) {
    const first = sharpest.loss[0] >= sharpest.loss[1] ? 0 : 1;
    const second = first === 0 ? 1 : 0;
    sentences.push(
      "The sharpest swing was at " + formatClock(sharpest.loop) +
      ", when " + name(first + 1) + " lost " + formatCount(sharpest.loss[first]) + detailSuffix(sharpest.detail[first]) +
      " and " + name(second + 1) + " lost " + formatCount(sharpest.loss[second]) + detailSuffix(sharpest.detail[second]) + "."
    );
  }

  const basePid = winner ? (winner === 1 ? 2 : 1) : 0;
  const baseLists = basePid ? [basesLost[basePid - 1]] : basesLost;
  const basePids = basePid ? [basePid] : [1, 2];
  for (let i = 0; i < baseLists.length; i++) {
    const list = baseLists[i];
    if (!list.length) continue;
    const who = name(basePids[i]);
    if (list.length === 1) {
      sentences.push(who + " lost a base at " + formatClock(list[0].loop) + " (" + list[0].name + ").");
    } else {
      const last = list[list.length - 1];
      sentences.push(who + " lost " + list.length + " bases, the last at " + formatClock(last.loop) + " (" + last.name + ").");
    }
  }

  if (known(endWorkers[0]) && known(endWorkers[1])) {
    const first = winner || 1;
    const second = first === 1 ? 2 : 1;
    sentences.push(
      "Workers finished " + name(first) + " " + formatCount(endWorkers[first - 1]) +
      ", " + name(second) + " " + formatCount(endWorkers[second - 1]) + "."
    );
  }

  if (!sentences.length) return "Timeline recorded no comparable fight or economy snapshot.";
  return sentences.join(" ");
}

function selectMinutes(minutes) {
  if (minutes.length <= 24) return minutes;
  const ranked = minutes.map((minute, index) => ({ minute, index, weight: minute.loss[0] + minute.loss[1] }));
  ranked.sort((a, b) => b.weight - a.weight);
  const keep = new Set([0, minutes.length - 1]);
  for (const entry of ranked) {
    if (keep.size >= 24) break;
    keep.add(entry.index);
  }
  return minutes.filter((_, index) => keep.has(index));
}

function side(fight, pid) {
  if (!fight || !fight.players) return null;
  return fight.players[pid] || fight.players[String(pid)] || null;
}

function military(player, aliveOnly) {
  const units = [];
  let value = 0;
  for (const [name, data] of Object.entries(player && player.units || {})) {
    if (!data || !MILITARY[data.type]) continue;
    const count = aliveOnly ? Math.max(0, (data.count || 0) - (data.died || 0)) : (data.count || 0);
    if (count <= 0) continue;
    const total = aliveOnly ? Math.max(0, (data.value || 0) - (data.loss || 0)) : (data.value || 0);
    value += total;
    units.push({ name, count, value: total });
  }
  units.sort((a, b) => b.value - a.value || b.count - a.count || a.name.localeCompare(b.name));
  return { value, units };
}

function emptyMilitary() {
  return { value: 0, units: [] };
}

function lossOf(player) {
  const loss = player && player.loss;
  return typeof loss === "number" && loss > 0 ? loss : 0;
}

function diedOf(player, kind) {
  let died = 0;
  for (const data of Object.values(player && player.units || {})) {
    if (data && data.type === kind && data.died > 0) died += data.died;
  }
  return died;
}

function diedText(player) {
  const parts = [];
  for (const [name, data] of Object.entries(player && player.units || {})) {
    if (!data || !(data.died > 0)) continue;
    parts.push({ name, died: data.died, loss: data.loss || 0 });
  }
  parts.sort((a, b) => b.loss - a.loss || b.died - a.died || a.name.localeCompare(b.name));
  if (!parts.length) return "";
  return parts.slice(0, 5).map(part => part.died + " " + part.name).join(", ");
}

function countZones(counts, player, enemy) {
  const ownBases = player && Array.isArray(player.bases) ? player.bases : [];
  const enemyBases = enemy && Array.isArray(enemy.bases) ? enemy.bases : [];
  const zones = player && Array.isArray(player.zones) ? player.zones : [];
  for (const zone of zones) {
    const own = closest(zone, ownBases);
    const other = closest(zone, enemyBases);
    if (own < other && own < CLOSE_TO_BASE) counts.own += 1;
    else if (other <= own && other < CLOSE_TO_BASE) counts.enemy += 1;
    else counts.map += 1;
  }
}

function closest(zone, bases) {
  if (!zone || typeof zone.x !== "number" || typeof zone.y !== "number" || !bases.length) return Infinity;
  let best = Infinity;
  for (const base of bases) {
    if (!base || typeof base.x !== "number" || typeof base.y !== "number") continue;
    const distance = Math.hypot(zone.x - base.x, zone.y - base.y);
    if (distance < best) best = distance;
  }
  return best;
}

function collectBases(list, fight, player) {
  for (const [name, data] of Object.entries(player && player.units || {})) {
    if (!data || data.type !== "base" || !(data.died > 0)) continue;
    list.push({ loop: fight.start, name, count: data.died });
  }
}

function firstMilitary(player, fallback) {
  let best = null;
  for (const [name, data] of Object.entries(player && player.units || {})) {
    if (!data || !MILITARY[data.type]) continue;
    if (!(data.count > 0) && !(data.born > 0)) continue;
    const loop = data.enter > 0 ? data.enter : fallback;
    if (!(loop > 0)) continue;
    if (!best || loop < best.loop) best = { loop, name };
  }
  return best;
}

function noteFirst(list, index, candidate) {
  if (!candidate) return;
  if (!list[index] || candidate.loop < list[index].loop) list[index] = candidate;
}

function noteNatural(list, index, player, loop) {
  if (list[index] || !player || !Array.isArray(player.bases) || player.bases.length < 2) return;
  list[index] = loop;
}

function noteUpgrade(list, index, player, loop) {
  if (list[index] || !player || !player.upgrades) return;
  const names = Object.keys(player.upgrades);
  if (!names.length) return;
  list[index] = { loop, name: names.join(", ") };
}

function minuteEnd(fight) {
  if (typeof fight.end === "number" && fight.end > fight.start) return fight.end - 1;
  return fight.start;
}

function workersAt(stats, loop) {
  let chosen = null;
  for (const point of stats) {
    if (typeof point.start === "number" && point.start <= loop) chosen = point;
  }
  return [
    resource(chosen, 1, "activeWorkers"),
    resource(chosen, 2, "activeWorkers"),
  ];
}

function totalValueAt(stats) {
  const point = stats.length ? stats[stats.length - 1] : null;
  return [resource(point, 1, "totalValue"), resource(point, 2, "totalValue")];
}

function resource(point, pid, key) {
  if (!point || !point.players) return null;
  const player = point.players[pid] || point.players[String(pid)];
  const value = player && player.resources ? player.resources[key] : null;
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

function playerName(options, pid) {
  const names = options && options.names;
  const given = names && names[pid];
  if (given) return String(given);
  return "Player " + pid;
}

function pushRow(rows, id, label, p1, p2) {
  rows.push({ id, label, p1, p2 });
}

function armyTime(entry) {
  if (!entry) return "—";
  return formatClock(entry.loop) + " " + entry.name;
}

function upgradeText(entry) {
  if (!entry) return "—";
  return formatClock(entry.loop) + " " + entry.name;
}

function snapshotText(entry) {
  if (!entry) return "—";
  return formatClock(entry.loop) + " · " + armyText(entry.snapshot);
}

function armyText(snapshot) {
  if (!snapshot || !snapshot.units.length) return "—";
  const names = snapshot.units.slice(0, 6).map(unit => unit.count + " " + unit.name).join(", ");
  return formatCount(snapshot.value) + " (" + names + ")";
}

function lossText(sharpest, index) {
  const detail = sharpest.detail[index];
  return formatClock(sharpest.loop) + " · " + formatCount(sharpest.loss[index]) + (detail ? " (" + detail + ")" : "");
}

function baseText(list) {
  if (!list.length) return "—";
  return list.map(base => formatClock(base.loop) + (base.count > 1 ? " " + base.count : "") + " " + base.name).join(", ");
}

function locationText(counts) {
  const parts = [];
  if (counts.own) parts.push(counts.own + " at own bases");
  if (counts.enemy) parts.push(counts.enemy + " at enemy bases");
  if (counts.map) parts.push(counts.map + " elsewhere");
  return parts.length ? parts.join(", ") : "—";
}

function detailSuffix(detail) {
  return detail ? " (" + detail + ")" : "";
}

function known(value) {
  return typeof value === "number" && Number.isFinite(value);
}

export function formatClock(loop) {
  if (!(loop >= 0)) return "—";
  const minutes = Math.floor(loop / LOOPS_PER_MINUTE);
  const seconds = Math.floor(loop / LOOPS_PER_SECOND) % 60;
  const mm = minutes >= 10 ? String(minutes) : "0" + minutes;
  const ss = seconds >= 10 ? String(seconds) : "0" + seconds;
  return mm + ":" + ss;
}

export function formatCount(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return Math.round(value).toLocaleString("en-US");
}
