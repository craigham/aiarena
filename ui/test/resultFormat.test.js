import test from "node:test";
import assert from "node:assert/strict";
import { formatArmyLead, formatPair } from "../src/match/resultFormat.js";

test("pairs follow the player on the left", () => {
  assert.equal(formatPair([13, 25], 1), "13 – 25");
  assert.equal(formatPair([13, 25], 2), "25 – 13");
  assert.equal(formatPair([1350, 200], 1), "1,350 – 200");
});

test("army lead is the left player minus the right player", () => {
  assert.deepEqual(formatArmyLead([650, 500], 1), { text: "+150", tone: "ahead" });
  assert.deepEqual(formatArmyLead([650, 500], 2), { text: "−150", tone: "behind" });
  assert.deepEqual(formatArmyLead([100, 100], 1), { text: "0", tone: "even" });
  assert.deepEqual(formatArmyLead([null, 10], 1), { text: "—", tone: "even" });
});
