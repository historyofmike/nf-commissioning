/**
 * NF Commissioning Tool — functional-test.js
 *
 * Hook: "Functional Test"
 * Run mode: On-demand only (triggered from the dashboard).
 *
 * For each analog output / setpoint point this hook:
 *  1. Records the current (baseline) value
 *  2. Writes a test value (baseline ± offset)
 *  3. Waits for the system to respond
 *  4. Reads back the value and compares to what was written
 *  5. Restores the original value
 *  6. Logs pass/fail to globalVariables.functionalTestResults
 */

const NormalSdk = require("@normalframework/applications-sdk");

const TEST_OFFSET     = 2.0;   // degrees or % to bump the setpoint
const WAIT_MS         = 5000;  // ms to wait for the system to respond
const TOLERANCE       = 0.5;   // acceptable read-back error

module.exports = async ({ points, sdk, globalVariables, args }) => {

  // Allow targeting a single point by name via args, or test all AO/setpoints
  const targetName = args && args.pointName ? args.pointName.toLowerCase() : null;

  const testPoints = points.filter((p) => {
    const name = (p.attrs.name || "").toLowerCase();
    const isWritable =
      name.includes("setpoint") ||
      name.includes("valve") ||
      name.includes("damper") ||
      name.includes("fanspeed");
    return isWritable && (!targetName || name.includes(targetName));
  });

  sdk.logEvent(`[Functional Test] Starting — ${testPoints.length} points to test`);

  const results = [];

  for (const point of testPoints) {
    const name = point.attrs.name || point.uuid;
    const baseline = point.latestValue?.value;

    if (baseline === undefined || baseline === null) {
      results.push({ name, status: "SKIP", note: "No baseline value available" });
      sdk.logEvent(`[Functional Test] SKIP ${name} — no baseline`);
      continue;
    }

    const testValue = typeof baseline === "number"
      ? parseFloat((baseline + TEST_OFFSET).toFixed(2))
      : baseline;

    sdk.logEvent(`[Functional Test] Testing ${name}: writing ${testValue} (baseline: ${baseline})`);

    let writeOk = false;
    let readBack = null;
    let note = "";

    try {
      // Write the test value
      await sdk.http.post(`/api/v2/point/write`, {
        point_uuid: point.uuid,
        value: testValue,
        priority: 15,  // BACnet priority 15 — operator override
      });
      writeOk = true;

      // Wait for system response
      await sdk.sleep(WAIT_MS);

      // Read back the current value
      const resp = await sdk.http.get(`/api/v2/point/${point.uuid}/latest`);
      readBack = resp.data?.value;

      const delta = Math.abs((readBack ?? 0) - testValue);
      if (delta <= TOLERANCE) {
        note = `Write confirmed: wrote ${testValue}, read back ${readBack}`;
        results.push({ name, status: "PASS", baseline, testValue, readBack, note });
        sdk.logEvent(`[Functional Test] PASS ${name} — ${note}`);
      } else {
        note = `Mismatch: wrote ${testValue}, read back ${readBack} (delta ${delta.toFixed(2)})`;
        results.push({ name, status: "FAIL", baseline, testValue, readBack, note });
        sdk.logEvent(`[Functional Test] FAIL ${name} — ${note}`);
      }
    } catch (err) {
      note = `Error during test: ${err.message}`;
      results.push({ name, status: "ERROR", baseline, testValue, readBack, note });
      sdk.logEvent(`[Functional Test] ERROR ${name} — ${note}`);
    } finally {
      // Always restore the original value
      if (writeOk) {
        try {
          await sdk.http.post(`/api/v2/point/write`, {
            point_uuid: point.uuid,
            value: baseline,
            priority: 15,
          });
          sdk.logEvent(`[Functional Test] Restored ${name} to ${baseline}`);
        } catch (restoreErr) {
          sdk.logEvent(`[Functional Test] WARNING: failed to restore ${name}: ${restoreErr.message}`);
        }
      }
    }
  }

  // Summary
  const summary = {
    total: results.length,
    pass:  results.filter((r) => r.status === "PASS").length,
    fail:  results.filter((r) => r.status === "FAIL").length,
    error: results.filter((r) => r.status === "ERROR").length,
    skip:  results.filter((r) => r.status === "SKIP").length,
    runAt: new Date().toISOString(),
  };

  globalVariables.functionalTestResults = results;
  globalVariables.functionalTestSummary = summary;

  sdk.logEvent(
    `[Functional Test] Complete — PASS: ${summary.pass}  FAIL: ${summary.fail}  ERROR: ${summary.error}  SKIP: ${summary.skip}`
  );
};
