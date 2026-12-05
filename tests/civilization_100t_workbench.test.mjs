import assert from "node:assert/strict";
import test from "node:test";
import { WORKBENCH_DEFAULTS, WorkloadInputError, evaluateWorkload, run } from "../qualification/civilization_100t_workbench/model.mjs";

function evaluate(changes = {}) {
  return evaluateWorkload({ ...WORKBENCH_DEFAULTS, ...changes });
}

test("the default workbench reproduces the frozen 100T stress scenario", () => {
  const baseline = run().scenarios.find(row => row.population === 100000000000000n
    && row.mode === "stress" && row.distanceAU === 1n && row.crossBasisPoints === 100n);
  const report = evaluate();
  assert.equal(report.evidenceLevel, "PASS_MODEL_ONLY");
  assert.deepEqual(report.modeled.totals, baseline.totals);
  assert.equal(report.offered, report.completed + report.pending + report.refused);
  assert.equal(report.admitted, report.completed + report.pending);
});

test("a second day makes the sustained outbound deficit visible in refusals", () => {
  const settings = { capacity: "1000000", mode: "steady" };
  const day = evaluate(settings);
  const twoDays = evaluate({ ...settings, horizonMinutes: "2880" });
  assert.equal(day.wireOverload, true);
  assert.equal(day.modeled.totals.remoteRefused, 0n);
  assert.ok(twoDays.modeled.totals.remoteRefused > 0n);
  assert.equal(twoDays.offered, twoDays.completed + twoDays.pending + twoDays.refused);
});

test("the workbench reports refusal under declared per-individual overload", () => {
  const report = evaluate({ population: "1", machinePct: "100", rate: "1000", capacity: "10",
    crossBP: "0", mode: "steady", horizonMinutes: "1" });
  assert.equal(report.modeled.domains, 1n);
  assert.equal(report.offered, 60000n);
  assert.equal(report.completed, 600n);
  assert.equal(report.refused, 59400n);
  assert.equal(report.declaredServiceComplete, false);
});

test("logical address and propagation arithmetic remain exact beyond machine integers", () => {
  const report = evaluate({ population: "100000000000000000000", distance: "90071992547409930000", mode: "steady" });
  assert.equal(report.parameters.population, 100000000000000000000n);
  assert.ok(report.roundTripMinutes > BigInt(Number.MAX_SAFE_INTEGER));
  assert.equal(report.modeled.totals.remoteDone, 0n);
  assert.ok(report.modeled.totals.localDone > 0n);
});

test("kilometres, zero links and a partial burst retain exact units and totals", () => {
  const report = evaluate({ distance: "300", distanceUnit: "km", linkBits: "0", horizonMinutes: "127" });
  assert.equal(report.parameters.distanceMetres, 300000n);
  assert.equal(report.roundTripMinutes, 1n);
  assert.equal(report.linkLaunchesPerMinutePerDomain, 0n);
  assert.equal(report.offered, report.modeled.baseOfferedPerMinute * 141n);
  assert.equal(report.modeled.totals.remoteDone, 0n);
});

test("local input limits reject ambiguous integers, unknown units and oversized runs", () => {
  for (const [field, value] of [["population", "1e14"], ["population", "1".repeat(129)], ["horizonMinutes", "10081"],
    ["capacity", "0"], ["machinePct", "101"], ["distanceUnit", "ly"], ["mode", "unknown"]]) {
    assert.throws(() => evaluate({ [field]: value }), error => error instanceof WorkloadInputError && error.field === field);
  }
});
