export function formatCount(value) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return Math.round(value).toLocaleString("en-US");
}

export function formatPair(values, leftPid) {
  if (!Array.isArray(values)) return "—";
  const rightPid = leftPid === 1 ? 2 : 1;
  return formatCount(values[leftPid - 1]) + " – " + formatCount(values[rightPid - 1]);
}

export function formatArmyLead(values, leftPid) {
  if (!Array.isArray(values)) return { text: "—", tone: "even" };
  const rightPid = leftPid === 1 ? 2 : 1;
  const left = values[leftPid - 1];
  const right = values[rightPid - 1];
  if (typeof left !== "number" || typeof right !== "number") return { text: "—", tone: "even" };
  const delta = Math.round(left - right);
  if (delta === 0) return { text: "0", tone: "even" };
  return {
    text: (delta > 0 ? "+" : "−") + Math.abs(delta).toLocaleString("en-US"),
    tone: delta > 0 ? "ahead" : "behind",
  };
}
