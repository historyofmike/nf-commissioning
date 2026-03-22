/**
 * NF Commissioning Tool — check.js
 *
 * Hook: "Point Verification"
 * Run mode: On-demand (triggered from the dashboard) or on a schedule.
 *
 * For each bound point this hook:
 *  1. Checks the value is not stale (updated within the last 5 minutes)
 *  2. Checks the value is within the expected engineering range
 *  3. Flags stuck values (same value for 3+ consecutive runs)
 *  4. Writes results to globalVariables so the dashboard and report can read them
 */

const NormalSdk = require("@normalframework/applications-sdk");

// ─── Expected ranges per point name pattern ──────────────────────────────────
// Format: [min, max] in the point's native units.
// Matched against point name (case-insensitive substring).
const RANGE_RULES = [
  { match: "zonetemp",             min: 60,   max: 85,   label: "Zone Temp (°F)" },
  { match: "supplyairtemp",        min: 40,   max: 65,   label: "Supply Air Temp (°F)" },
  { match: "returnairtemp",        min: 60,   max: 80,   label: "Return Air Temp (°F)" },
  { match: "outdoorairtemp",       min: -20,  max: 110,  label: "Outdoor Air Temp (°F)" },
  { match: "chilledwatersupply",   min: 38,   max: 50,   label: "CHW Supply Temp (°F)" },
  { match: "chilledwaterreturn",   min: 50,   max: 65,   label: "CHW Return Temp (°F)" },
  { match: "ductpressure",         min: 0,    max: 3.0,  label: "Duct Pressure (in. w.c.)" },
  { match: "co2",                  min: 350,  max: 1100, label: "CO₂ (ppm)" },
  { match: "humidity",             min: 20,   max: 80,   label: "Humidity (%RH)" },
  { match: "fanspeed",             min: 0,    max: 100,  label: "Fan Speed (%)" },
  { match: "valve",                min: 0,    max: 100,  label: "Valve Position (%)" },
  { match: "damper",               min: 0,    max: 100,  label: "Damper Position (%)" },
  { match: "setpoint",             min: 55,   max: 80,   label: "Setpoint (°F)" },
];

const STALE_THRESHOLD_MS = 5 * 60 * 1000; // 5 minutes

// ─── Helpers ─────────────────────────────────────────────────────────────────

function getRangeRule(pointName) {
  const lower = (pointName || "").toLowerCase();
  return RANGE_RULES.find((r) => lower.includes(r.match)) || null;
}

function checkPoint(point, prevResults) {
  const name = point.attrs.name || point.uuid;
  const latest = point.latestValue;
  const result = {
    uuid: point.uuid,
    name,
    value: null,
    units: point.attrs.units || "",
    timestamp: null,
    status: "PASS",   // PASS | WARN | FAIL
    issues: [],
  };

  // ── No data at all ────────────────────────────────────────────────────────
  if (!latest || latest.value === undefined || latest.value === null) {
    result.status = "FAIL";
    result.issues.push("No data received");
    return result;
  }

  result.value = latest.value;
  result.timestamp = latest.ts;

  // ── Staleness check ───────────────────────────────────────────────────────
  const ageMs = Date.now() - new Date(latest.ts).getTime();
  if (ageMs > STALE_THRESHOLD_MS) {
    result.status = "WARN";
    result.issues.push(`Stale: last update ${Math.round(ageMs / 60000)} min ago`);
  }

  // ── Range check (analog points only) ────────────────────────────────────
  if (typeof result.value === "number") {
    const rule = getRangeRule(name);
    if (rule) {
      if (result.value < rule.min || result.value > rule.max) {
        result.status = "FAIL";
        result.issues.push(
          `Out of range: ${result.value.toFixed(2)} not in [${rule.min}, ${rule.max}]`
        );
      }
    }
  }

  // ── Stuck value check (compare to previous run) ───────────────────────────
  if (prevResults) {
    const prev = prevResults.find((r) => r.uuid === point.uuid);
    if (prev && prev.value !== null && prev.value === result.value) {
      const stuckCount = (prev.stuckCount || 1) + 1;
      result.stuckCount = stuckCount;
      if (stuckCount >= 3) {
        if (result.status === "PASS") result.status = "WARN";
        result.issues.push(`Stuck value: ${result.value} unchanged for ${stuckCount} checks`);
      }
    } else {
      result.stuckCount = 0;
    }
  }

  if (result.issues.length === 0) result.issues.push("OK");
  return result;
}

// ─── Hook entry point ─────────────────────────────────────────────────────────

module.exports = async ({ points, sdk, globalVariables }) => {
  sdk.logEvent(`[Commissioning] Starting point verification — ${points.length} points`);

  // Load previous results for stuck-value detection
  const prevResults = globalVariables.commResults || [];

  const results = [];
  for (const point of points) {
    results.push(checkPoint(point, prevResults));
  }

  // Summary counts
  const summary = {
    total: results.length,
    pass:  results.filter((r) => r.status === "PASS").length,
    warn:  results.filter((r) => r.status === "WARN").length,
    fail:  results.filter((r) => r.status === "FAIL").length,
    runAt: new Date().toISOString(),
  };

  // Persist results for the dashboard and report generator
  globalVariables.commResults  = results;
  globalVariables.commSummary  = summary;
  globalVariables.commHistory  = [
    ...(globalVariables.commHistory || []).slice(-19), // keep last 20 runs
    { ...summary },
  ];

  sdk.logEvent(
    `[Commissioning] Done — PASS: ${summary.pass}  WARN: ${summary.warn}  FAIL: ${summary.fail}`
  );

  // Surface failures as events so they appear in the NF event log
  results
    .filter((r) => r.status === "FAIL")
    .forEach((r) => sdk.logEvent(`[FAIL] ${r.name}: ${r.issues.join("; ")}`));

  results
    .filter((r) => r.status === "WARN")
    .forEach((r) => sdk.logEvent(`[WARN] ${r.name}: ${r.issues.join("; ")}`));
};
