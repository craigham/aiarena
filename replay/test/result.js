import fs from "node:fs";
import test from "node:test";
import assert from "node:assert/strict";
import Replay from "../src/replay/replay.js";
import timeline from "../src/timeline/timeline.js";
import overview from "../src/timeline/overview.js";
import { explainResult } from "../src/timeline/result.js";

function row(result, id) {
  return result.rows.find(one => one.id === id);
}

test("an empty timeline has no comparison", () => {
  assert.equal(explainResult(null), null);
  assert.equal(explainResult([]), null);
  assert.equal(explainResult({ version: 1, list: [] }), null);
});

test("a wrapped timeline explains the swing, the base, and the workers", () => {
  const timeline = {
    version: 1,
    list: [
      stat(0, 12, 12, 1000, 1000),
      fight(0, { workers: 12 }, { workers: 12, army: { name: "Zealot", enter: 2000, count: 0 } }),
      stat(4032, 8, 24, 1500, 4000),
      fight(4032, {
        workers: 12,
        diedWorkers: 10,
        workerLoss: 500,
        loss: 500,
        army: { name: "Zealot", enter: 3000, count: 1, value: 100 },
      }, {
        workers: 24,
        army: { name: "Stalker", enter: 1800, count: 4, value: 700 },
        bases: 2,
      }),
      stat(5400, 2, 30, 1800, 7000),
      fight(5376, {
        workers: 2,
        baseDied: "Nexus",
        loss: 400,
      }, {
        workers: 30,
        army: { name: "Stalker", enter: 1800, count: 6, value: 1050 },
      }),
    ],
  };

  const result = explainResult(timeline, { winner: 2, names: { 1: "Alpha", 2: "Beta" } });

  assert.equal(result.winner, 2);
  assert.match(result.headline, /^Beta won\./);
  assert.match(result.headline, /03:00/);
  assert.match(result.headline, /Alpha lost 500 \(10 Probe\)/);
  assert.match(result.headline, /Beta lost 0/);
  assert.match(result.headline, /Alpha lost a base at 04:00 \(Nexus\)/);
  assert.match(result.headline, /Workers finished Beta 30, Alpha 2/);
  assert.equal(row(result, "first-army").p1, "02:13 Zealot");
  assert.equal(row(result, "first-army").p2, "01:20 Stalker");
  assert.equal(row(result, "natural").p2, "03:00");
  assert.equal(row(result, "workers-end").p1, "2");
  assert.equal(row(result, "workers-end").p2, "30");
  assert.equal(row(result, "lost-value").p1, "900");
  assert.equal(row(result, "lost-value").p2, "0");
  assert.equal(row(result, "workers-lost").p1, "10");
  assert.equal(row(result, "sharpest-loss").p1, "03:00 · 500 (10 Probe)");
  assert.equal(result.minutes[1].workers[0], 8);
  assert.equal(result.minutes[1].loss[0], 500);
  assert.equal(result.minutes[1].army[1], 700);
});

test("a tie does not name a winner", () => {
  const result = explainResult([
    stat(0, 20, 20, 2000, 2000),
    fight(0, { workers: 20 }, { workers: 20 }),
  ], { winner: 0, names: { 1: "Alpha", 2: "Beta" } });

  assert.equal(result.winner, 0);
  assert.equal(result.headline.includes("won"), false);
  assert.match(result.headline, /Workers finished Alpha 20, Beta 20/);
});

test("overview keeps the ratings and adds the comparison", () => {
  const replay = { events: [], units: new Map(), warnings: [] };
  const points = [
    stat(0, 12, 12, 1000, 1000),
    fight(0, { workers: 12, army: { name: "Marine", enter: 2500, count: 4, value: 200 } }, { workers: 12 }),
  ];
  const result = overview(replay, points);

  assert.ok(result.players[1].buildOrder);
  assert.equal(typeof result.players[1].militaryCapacity, "number");
  assert.match(result.result.headline, /Player 1/);
  assert.equal(row(result.result, "first-army").p1.includes("Marine"), true);
});

test("the sample replay shows the worker crash, the base losses, and the army gap", async () => {
  const replay = await Replay.load("./test/test.SC2Replay");
  const points = await timeline({ id: 1, replay: "./test/test.SC2Replay" });
  const result = explainResult(points, { winner: 2, names: { 1: "t-bone", 2: "Opponent" } });

  assert.equal(
    result.headline,
    "Opponent won. The sharpest swing was at 03:00, when t-bone lost 1,350 (16 Probe, 2 Stalker, 1 ShieldBattery, 1 Zealot) and Opponent lost 200 (2 Zealot). t-bone lost 2 bases, the last at 07:00 (Nexus). Workers finished Opponent 45, t-bone 0.",
  );
  assert.equal(row(result, "first-army").p1, "02:26 Zealot");
  assert.equal(row(result, "first-army").p2, "01:55 Zealot");
  assert.equal(row(result, "natural").p1, "01:00");
  assert.equal(row(result, "natural").p2, "02:00");
  assert.equal(row(result, "first-upgrade").p2, "06:00 WarpGate");
  assert.equal(row(result, "workers-end").p1, "0");
  assert.equal(row(result, "workers-end").p2, "45");
  assert.equal(row(result, "total-value").p1, "5,589");
  assert.equal(row(result, "total-value").p2, "11,156");
  assert.equal(row(result, "lost-value").p1, "4,775");
  assert.equal(row(result, "lost-value").p2, "600");
  assert.equal(row(result, "workers-lost").p1, "36");
  assert.equal(row(result, "workers-lost").p2, "6");
  assert.equal(row(result, "bases-lost").p1, "06:00 Nexus, 07:00 Nexus");
  assert.equal(row(result, "bases-lost").p2, "—");
  assert.equal(row(result, "loss-locations").p1, "9 at own bases");
  assert.equal(row(result, "loss-locations").p2, "1 at own bases, 2 at enemy bases");
  assert.equal(result.minutes[3].clock, "03:00");
  assert.deepEqual(result.minutes[3].workers, [13, 25]);
  assert.deepEqual(result.minutes[3].loss, [1350, 200]);
  assert.equal(result.minutes[3].army[0] < result.minutes[7].army[1], true);
  assert.ok(result.minutes[7].army[1] > result.minutes[7].army[0]);

  const stored = overview(replay, points);
  assert.equal(stored.players[1].buildOrder.length > 0, true);
  assert.match(stored.result.headline, /Player 1 lost 1,350/);
});

test("the api serves the same comparison as the replay job", () => {
  const replaySource = fs.readFileSync(new URL("../src/timeline/result.js", import.meta.url), "utf8");
  const apiSource = fs.readFileSync(new URL("../../api/src/result.js", import.meta.url), "utf8");
  assert.equal(apiSource, replaySource);
});

function stat(start, workers1, workers2, total1, total2) {
  return {
    type: "stats",
    start,
    players: {
      1: { resources: { activeWorkers: workers1, totalValue: total1 } },
      2: { resources: { activeWorkers: workers2, totalValue: total2 } },
    },
  };
}

function fight(start, one, two) {
  return {
    type: "fight",
    start,
    end: start + 1344,
    players: {
      1: player(one),
      2: player(two),
    },
  };
}

function player(spec) {
  const units = {};
  const workers = spec.workers || 0;
  if (workers || spec.diedWorkers) {
    units.Probe = {
      type: "worker",
      count: workers,
      died: spec.diedWorkers || 0,
      loss: spec.workerLoss || 0,
      value: workers * 50,
      enter: 1,
    };
  }
  if (spec.army) {
    units[spec.army.name] = {
      type: "offense",
      count: spec.army.count,
      died: 0,
      loss: 0,
      value: spec.army.value,
      enter: spec.army.enter,
    };
  }
  if (spec.baseDied) {
    units[spec.baseDied] = { type: "base", count: 1, died: 1, loss: 400, value: 400, enter: 1 };
  } else {
    units.Nexus = { type: "base", count: spec.bases || 1, died: 0, loss: 0, value: 400, enter: 1 };
  }
  const bases = [];
  const baseCount = spec.bases || 1;
  for (let i = 0; i < baseCount; i++) bases.push({ x: i * 40, y: 0 });
  return { units, bases, zones: [], loss: spec.loss || 0, upgrades: {} };
}
