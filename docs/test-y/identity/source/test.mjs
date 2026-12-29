// Run using Node 24. Only newly generated TEST identities are exercised.
// No file inputs other than the published script. No credential or backup logs.
import assert from "node:assert/strict";
import { webcrypto } from "node:crypto";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const script = readFileSync(new URL("../identity.js", import.meta.url), "utf8");
const genesis = "49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8";
const chain = "8099f288fd93ee4bf1c273f10d392b4bd15a78f035855d11383dfc39577a4ecad8dee0939150c525df9725e4cc4843af:f4b32d24b46f7a3ac572b2a1d83bbc140e3a2e2138f78d31b92459bb43ec5d2223d8417df37783cf2cbaf604d7871b9a";
const expectedHeader = new TextEncoder().encode("SOVEREIGN/TEST-Y/identity-backup/v1\0" + genesis + "\0" + chain + "\0");

function instance(protocol = "file:", hostname = "", crypto = webcrypto) {
  const scope = { location: { protocol, hostname }, crypto, Uint8Array, ArrayBuffer,
    TextEncoder, TextDecoder, btoa, atob };
  runInNewContext(script, scope, { filename: "identity.js" });
  return scope.testIdentity;
}

async function run() {
  const api = instance();
  assert.deepEqual(Object.keys(api).sort(), ["accepts", "chain", "create", "genesis", "recover", "size"]);
  assert.ok(Object.isFrozen(api));
  assert.equal(api.genesis, genesis);
  assert.equal(api.chain, chain);
  assert.equal(api.size, 371);
  for (const invalid of [undefined, null, 1, {}, [], "", "a".repeat(60), "abc123 ".repeat(4) + "a",
    "abcdefghijklmn0", " " + "abcdefghijklmnopqrstuvwxyz", "abcdefghijklmnopqrstuvwxyz ",
    "a".repeat(250) + "1234567", "abcdefghijklmnop\nqrst", "abcdefgh\u200bijklmnop",
    "abcdefghijklmnop\ud800", "abcdefghijklmnop\u2028qrst"]) {
    assert.equal(api.accepts(invalid), false);
    await assert.rejects(api.create(invalid), /passphrase/);
  }
  assert.equal(api.accepts("abcdefgh" + "💧".repeat(248)), true);
  const phrase = "été-" + webcrypto.randomUUID();
  assert.equal(api.accepts(phrase), true);

  const first = await api.create(phrase);
  assert.deepEqual(Object.keys(first).sort(), ["account", "backup", "fingerprint"]);
  assert.match(first.account, /^[0-9a-f]{64}$/);
  assert.match(first.fingerprint, /^[0-9a-f]{96}:[0-9a-f]{96}$/);
  assert.ok(first.backup instanceof Uint8Array && first.backup.byteLength === api.size);
  assert.ok(first.backup.subarray(0, expectedHeader.length).every((b, i) => b === expectedHeader[i]));
  const second = await api.create(phrase);
  assert.notEqual(second.account, first.account);
  assert.notEqual(second.fingerprint, first.fingerprint);
  const start = expectedHeader.length;
  for (const [at, length] of [[start, 16], [start + 16, 12]]) {
    assert.ok(first.backup.subarray(at, at + length).some((b, i) => b !== second.backup[at + i]));
  }

  const fresh = instance("file:", "localhost");
  const copy = first.backup.slice();
  const recovered = await fresh.recover(copy, phrase.normalize("NFD"));
  assert.deepEqual(Object.keys(recovered).sort(), ["account", "fingerprint"]);
  assert.ok(first.account === recovered.account && first.fingerprint === recovered.fingerprint);
  assert.ok(copy.every((b, i) => b === first.backup[i]));
  assert.equal((await fresh.recover(second.backup, phrase)).account, second.account);

  for (const other of [instance("https:", "localhost"), instance("file:", "remote.example"),
    instance("file:", "", null)]) {
    await assert.rejects(other.create(phrase), /environment/);
    await assert.rejects(other.recover(copy, phrase), /environment/);
  }
  await assert.rejects(fresh.recover(copy, webcrypto.randomUUID()), /backup/);
  for (const invalid of [null, [], copy.buffer, copy.slice(1), new Uint8Array(api.size + 1)]) {
    await assert.rejects(fresh.recover(invalid, phrase), /backup/);
  }
  // Domain, version, Genesis, chain, salt, IV, ciphertext and authentication tag.
  for (const at of [0, start - chain.length - genesis.length - 4, start - chain.length - 3,
    start - 2, start, start + 16, start + 28, api.size - 1]) {
    const changed = copy.slice();
    changed[at] ^= 1;
    await assert.rejects(fresh.recover(changed, phrase), /backup/);
  }
  console.log("PASS — fresh TEST-Y identities, encrypted recovery in a fresh context, local-only checks and invalid input rejection");
}

run().catch(() => {
  console.error("FAIL — identity conformance");
  process.exitCode = 1;
});
