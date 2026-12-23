import MpqFile from "../replay/src/replay/mpq/MpqFile.js";

const LOOPS_PER_SECOND = 22.4;

function loopsToSeconds(loop) {
  return loop / LOOPS_PER_SECOND;
}

function unitTag(index, recycle) {
  return (index << 18) | recycle;
}

function typeName(value) {
  if (!value) return "";
  if (typeof value === "string") return value;
  if (Buffer.isBuffer(value)) return value.toString("utf8");
  return String(value);
}

function isSieged(type) {
  return type === "SiegeTankSieged";
}

async function dumpReplay(path) {
  const mpq = await MpqFile.load(path);
  const decoder = mpq.read("replay.tracker.events");

  let loop = 0;
  const units = new Map();
  const indexToTag = new Map();
  const positions = [];
  const deaths = [];
  const siegeSamples = [];
  const lastSiegeSampleAt = new Map();

  function remember(tag, fields) {
    const current = units.get(tag) || { tag, type: "", owner: 0, x: 0, y: 0, alive: true };
    units.set(tag, { ...current, ...fields });
    return units.get(tag);
  }

  function recordSiege(unit, time) {
    if (!unit || (unit.owner !== 1 && unit.owner !== 2)) return;
    if (!isSieged(unit.type)) return;
    const previous = lastSiegeSampleAt.get(unit.tag);
    if (previous !== undefined && time - previous < 0.5) return;
    lastSiegeSampleAt.set(unit.tag, time);
    siegeSamples.push({
      tag: unit.tag,
      time: Number(time.toFixed(2)),
      x: unit.x,
      y: unit.y,
      sieged: true,
      owner: unit.owner,
      type: unit.type,
    });
  }

  while (decoder.seek((a, b) => (a === 0x03) && ((b === 0x00) || (b === 0x02)), 2)) {
    decoder.skip(2);
    loop += decoder.read();
    const type = decoder.read();
    const data = decoder.read();
    const time = loopsToSeconds(loop);

    if (type === 1 || type === 6) {
      const index = data["0"];
      const recycle = data["1"];
      const tag = unitTag(index, recycle);
      indexToTag.set(index, tag);
      const unit = remember(tag, {
        type: typeName(data["2"]),
        owner: data["3"],
        x: data["5"],
        y: data["6"],
        alive: true,
      });
      recordSiege(unit, time);
      continue;
    }

    if (type === 2) {
      const tag = unitTag(data["0"], data["1"]);
      const unit = units.get(tag);
      const x = data["3"];
      const y = data["4"];
      if (unit) {
        unit.x = x;
        unit.y = y;
        unit.alive = false;
        deaths.push({
          tag,
          time: Number(time.toFixed(2)),
          x,
          y,
          type: unit.type,
          owner: unit.owner,
        });
      }
      continue;
    }

    if (type === 4) {
      const tag = unitTag(data["0"], data["1"]);
      const unit = remember(tag, { type: typeName(data["2"]) });
      recordSiege(unit, time);
      continue;
    }

    if (type === 8) {
      let index = data["0"] || 0;
      const items = data["1"] || [];
      for (let i = 0; i + 2 < items.length; i += 3) {
        index += items[i];
        const x = items[i + 1] / 4;
        const y = items[i + 2] / 4;
        const tag = indexToTag.get(index);
        if (tag === undefined) continue;
        const unit = remember(tag, { x, y });
        positions.push({
          tag,
          time: Number(time.toFixed(2)),
          loop,
          x,
          y,
          type: unit.type,
          owner: unit.owner,
        });
        recordSiege(unit, time);
      }
    }
  }

  return {
    positions,
    deaths,
    siege_samples: siegeSamples,
  };
}

const replayPath = process.argv[2];
if (!replayPath) {
  console.error("Usage: node dump_replay.mjs MATCH.SC2Replay");
  process.exit(2);
}

const payload = await dumpReplay(replayPath);
process.stdout.write(JSON.stringify(payload));
