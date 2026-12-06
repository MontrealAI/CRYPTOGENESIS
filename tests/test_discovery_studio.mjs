import assert from "node:assert/strict";
import { test } from "node:test";
import { forecast } from "../qualification/discovery_transcendence/studio/reserve.mjs";

test("reserve forecasts match the engine near the integer and coverage boundaries", () => {
  assert.equal(forecast("900000000000000000", [
    "0 87000000000000000",
    "0 111000000000000000",
    "22000000000000000 139000000000000000",
    "0 850000000000000000",
    "900000000000000000 87000000000000000",
  ].join("\n")).funded, 3);
  const exact = forecast("9223372036854775807", "0 9223372036854775807\n0 0");
  assert.equal(exact.funded, 2);
  assert.equal(exact.rows[0].available, 9223372036854775807n);
  assert.equal(exact.rows[1].available, 0n);
  assert.equal(forecast("0", "0 1\n9 1").funded, 0);
});

test("invalid, oversized and overflowing inputs fail closed", () => {
  assert.throws(() => forecast("9223372036854775807", "1 0"), /OVERFLOW/);
  assert.throws(() => forecast("0", "0 9223372036854775808"), /OVERFLOW/);
  assert.throws(() => forecast("0", "1.5 0"), /FORMAT/);
  assert.throws(() => forecast("0", Array(65).fill("0 0").join("\n")), /LENGTH/);
});
