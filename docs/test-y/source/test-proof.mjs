// Exercise the released classic script without browser networking or a DOM.
// To use a separately unpacked archive, pass its directory as the first argument.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { runInNewContext } from "node:vm";

const here = fileURLToPath(new URL(".", import.meta.url));
const ledger = process.argv[2] ?? join(here, "../ledger");
const records = new Map();
for (const name of ["genesis.json", ...Array.from({ length: 15 }, (_, i) =>
  ["block-" + (i + 1), "witness-" + (i + 1)]).flat()]) {
  records.set(name, new Uint8Array(readFileSync(join(ledger, name))));
}
const scope = { atob, btoa, Map, TextDecoder, TextEncoder, Uint8Array };
runInNewContext(readFileSync(join(here, "../proof.js"), "utf8"), scope, { filename: "proof.js" });
const { verifyHistory } = scope;
const result = await verifyHistory(records);
const { chain, tip, stateRoot, ...counts } = result;
assert.deepEqual(counts, { height: 15, validatorVotes: 45, witnessVotes: 30, ownerSignatures: 14,
  holderSignatures: 1, signatures: 180 });
const text = name => new TextDecoder().decode(records.get(name));
const claim = JSON.parse(text("witness-15")).claim;
assert.deepEqual({ chain, height: 15, tip, state_root: stateRoot }, claim);

async function reject(name, changedText, reason) {
  const copy = new Map(records);
  if (changedText === null) copy.delete(name);
  else {
    assert.notEqual(changedText, text(name));
    copy.set(name, new TextEncoder().encode(changedText));
  }
  await assert.rejects(verifyHistory(copy), reason);
}
await reject("witness-15", null, /inventory/);
await reject("genesis.json", text("genesis.json") + "\n", /genesis/);
await reject("block-1", text("block-1") + "\n", /canonical/);
await reject("block-1", text("block-2"), /link/);
await reject("witness-1", text("witness-2"), /checkpoint/);
const first = JSON.parse(text("block-1"));
delete first.certificate.node3;
await reject("block-1", JSON.stringify(first), /certificate/);
const checkpoint = JSON.parse(text("witness-1"));
delete checkpoint.proof.watch2;
await reject("witness-1", JSON.stringify(checkpoint), /witness quorum/);

// Substitute valid signatures belonging to a different message or identity.
// Keep the original wire bytes for every other field, including large integers.
const block = n => JSON.parse(text("block-" + n));
const owner = n => block(n).body.transactions[0].signatures;
const votes = block(1).certificate;
const witnesses = JSON.parse(text("witness-1")).proof;
for (const suite of ["ml-dsa-65", "slh-dsa-sha2-128f"]) {
  await reject("block-1", text("block-1").replace(owner(1)[suite], owner(2)[suite]), /signature/);
  await reject("block-1", text("block-1").replace(votes.node1[suite], votes.node2[suite]), /signature/);
  await reject("witness-1", text("witness-1").replace(witnesses.watch1[suite], witnesses.watch2[suite]), /signature/);
  await reject("block-15", text("block-15").replace(owner(15)[suite], owner(14)[suite]), /signature/);
}
console.log("PASS", counts, "H15 checkpoint and 15 rejection cases");
