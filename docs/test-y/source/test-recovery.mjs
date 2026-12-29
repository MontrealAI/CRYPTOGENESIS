// Run against the generated public worker, history ZIP and public index.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { runInNewContext } from "node:vm";
import { webcrypto } from "node:crypto";

const folder = process.argv[2];
const read = name => readFileSync(join(folder, name), "utf8");
const net = JSON.parse(read("network.json"));
const archive = readFileSync(join(folder, "TEST-Y-H15.zip"));
async function verify(bytes) {
  const messages = [];
  const context = {
    crypto: webcrypto, self: {}, Map, TextEncoder, TextDecoder, Uint8Array, atob, btoa,
    postMessage: value => messages.push(value),
    importScripts(name) {
      assert.equal(name, "proof.js");
      runInNewContext(read(name), context, { filename: name });
    },
  };
  context.self = context;
  runInNewContext(read("check.js"), context, { filename: "check.js" });
  await context.onmessage({ data: new Blob([bytes]) });
  return JSON.parse(JSON.stringify(messages));
}

const rows = net.receipts.filter(row => row.kind === "transfer")
  .map(({ height, id, actor, to, amount, fee }) => ({ height, id, actor, to, amount, fee }));
assert.equal(rows.length, 5);
assert.equal(rows[2].id, "352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0");
assert.deepEqual(await verify(archive), ["sealed", { status: "verified", transfers: rows }]);
const changed = Buffer.from(archive);
changed[changed.length - 1] ^= 1;
assert.deepEqual(await verify(changed), ["rejected"]);
assert.deepEqual(await verify(archive.subarray(0, -1)), ["rejected"]);
console.log("Verified all five transfer IDs and amounts. No rows on two bad archives.");
