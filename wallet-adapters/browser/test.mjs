import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { ml_dsa65 } from "@noble/post-quantum/ml-dsa.js";
import { slh_dsa_sha2_128f } from "@noble/post-quantum/slh-dsa.js";
import { hexToBytes } from "@noble/hashes/utils.js";
import { deriveKeys, initialAccount, publicKeys, signMessage, verifySignature } from "./keys.mjs";
import { releaseManifest, verifyRelease } from "./release.mjs";
import { canonical, digest, encode, parseWire, shaHex, transcript } from "./wire.mjs";
import { amountFromText, authorizeRegistration, findAccount, receivingCard, reviewRegistration } from "./wallet.mjs";

const formatCases = [
  '{"balance":9223372036854775807,"z":-9223372036854775807}',
  String.raw`{"control":"\u0001","delete":"\u007f"}`,
  '{"0":0,"10":10,"2":2}',
];

test("protocol JSON keeps native integers and rejects ambiguous wire values", () => {
  for (const value of formatCases) assert.equal(canonical(parseWire(value)), value);
  for (const value of ['{"a":1,"a":2}', '{"a":100e0}', '{"a":1.0}', '{"a":9223372036854775808}',
    '{"a":"é"}', '[1,]', '{"a":1,}', '{"a":1}false']) {
    assert.throws(() => parseWire(value));
  }
  assert.equal(amountFromText("9223372036.854775807", 9), 9223372036854775807n);
  assert.throws(() => amountFromText("9223372036.854775808", 9));
});

test("native post-quantum provider matches the 35 enrolled NIST public-key vectors", () => {
  const vectors = JSON.parse(readFileSync(new URL("../../qualification/sovereign_key_recovery/acvp-keygen.json", import.meta.url)));
  const backends = { "ml-dsa-65": ml_dsa65, "slh-dsa-sha2-128f": slh_dsa_sha2_128f };
  assert.deepEqual(vectors.groups.map((group) => group.cases.length), [25, 10]);
  for (const group of vectors.groups) {
    for (const item of group.cases) {
      const pair = backends[group.suite].keygen(hexToBytes(item.seed));
      assert.equal(shaHex(pair.publicKey), item.public_sha256);
      pair.secretKey.fill(0);
    }
  }
});

const chain = "a".repeat(96) + ":" + "b".repeat(96);
const words = "abandon ".repeat(23) + "art";

test("wallet derivation binds the exact optional secret and protocol signature context", () => {
  const keys = deriveKeys(words, "TEST", chain);
  const expected = "c94b820ad33f27ff03eb65374d996c9fb763266dceabe6605f3b13ec67278ed9";
  assert.equal(initialAccount(chain, keys), expected);
  assert.notEqual(initialAccount(chain, deriveKeys(words, "TEST ", chain)), expected);
  assert.throws(() => deriveKeys(words.replace(/art$/, "wrong"), "TEST", chain));
  const message = encode("SOVEREIGN browser interoperability");
  for (const [name, signature] of Object.entries(signMessage(keys, message))) {
    const key = publicKeys(keys)[name];
    assert(verifySignature(name, key, signature, message));
    assert.equal(verifySignature(name, key, signature, encode("changed")), false);
  }
});

test("account proofs distinguish enrollment from an existing or ambiguous wallet", () => {
  const keys = deriveKeys(words, "TEST", chain);
  const card = receivingCard(chain, keys);
  const senderPolicy = { ...card.policy, keys: publicKeys(deriveKeys(words, "TEST sponsor", chain)) };
  const sponsor = { policy: senderPolicy, nonce: 0n, balance: 100n };
  const network = { chain, pin: chain, minimum: 0n, policy: { version: 1n, maximum_age_seconds: 10n },
    genesis: { native_fees: { registration: 3n } } };
  const statement = { schema: "cryptogenesis.checkpoint-statement.v1", chain_id: chain,
    policy_digest: chain, policy_version: 1n, height: 1n, block_id: chain, state_root: chain,
    issued_at: 5n, valid_until: 15n };
  const request = { schema: "cryptogenesis.offline-transaction.v1",
    anchor: { chain_id: chain, tip: chain, height: 1n },
    transaction: { protocol: 1n, chain_id: chain, kind: "sponsor_account", actor: "sponsor",
      nonce: 0n, policy_version: 1n, valid_until: 2n,
      payload: { account: card.account, amount: 10n, fee: 3n, policy: card.policy } } };
  const onlySponsor = { statement, accounts: { sponsor } };
  assert.equal(findAccount(onlySponsor, keys), null);
  const review = reviewRegistration(network, onlySponsor, keys, request, 6n);
  assert.equal(review.body.payload.account, card.account);

  const record = { policy: card.policy, nonce: 0n, balance: 0n };
  const unique = { statement, accounts: { sponsor, received: record } };
  assert.equal(findAccount(unique, keys), "received");
  assert.throws(() => reviewRegistration(network, unique, keys, request, 6n), { message: "account" });

  const rotated = { statement, accounts: { sponsor, [card.account]: { ...sponsor, policy: {
    ...senderPolicy, version: 2n,
  } } } };
  assert.equal(findAccount(rotated, keys), null);
  assert.throws(() => reviewRegistration(network, rotated, keys, request, 6n), { message: "account" });

  const ambiguous = { statement, accounts: { sponsor, first: record, second: record } };
  assert.throws(() => findAccount(ambiguous, keys), { message: "account_ambiguous" });
  assert.throws(() => reviewRegistration(network, ambiguous, keys, request, 6n), { message: "account_ambiguous" });
  assert.throws(() => authorizeRegistration(network, ambiguous, keys, request, review.id, 6n),
    { message: "account_ambiguous" });
});

test("release authorities bind exact file bytes, source, target, freshness and rollback floor", async () => {
  const keys = Object.fromEntries([1, 2, 3].map((index) => [
    "witness-" + index, deriveKeys(words, "public test release", chain, index),
  ]));
  const signers = Object.fromEntries(Object.entries(keys).map(([name, pair]) => [name, publicKeys(pair)]));
  const policy = { schema: "cryptogenesis.wallet.release-policy.v1", minimum_sequence: 1n, signers, threshold: 3n };
  const pin = digest("wallet-release-policy-v1", policy);
  const bytes = encode("Reproducible wallet file for disposable qualification");
  const commit = "f".repeat(40);
  const filename = "SOVEREIGN-WALLET-" + commit.slice(0, 12) + "-browser.html";
  const file = new File([bytes], filename);
  const manifest = { schema: "cryptogenesis.wallet.release.v1", sequence: 1n, commit, filename,
    size: BigInt(bytes.length), issued_at: 10n, expires_at: 100n, sha256: shaHex(bytes) };
  const message = transcript("CRYPTOGENESIS/wallet-release/v1", manifest);
  const signatures = Object.fromEntries(Object.entries(keys).map(([name, pair]) => [name, signMessage(pair, message)]));
  const approval = { manifest, signatures };
  const result = await verifyRelease(policy, pin, approval, file, "web-browser", 11n);
  assert.equal(result.release, commit);
  assert.equal(result.receipt.sequence, 1n);
  assert.throws(() => releaseManifest(policy, pin, approval, filename, "linux-amd64", 11n), /target/);
  assert.throws(() => releaseManifest(policy, pin, approval, filename, "web-browser", 100n), /freshness/);
  assert.throws(() => releaseManifest(policy, pin, approval, filename, "web-browser", 11n,
    { ...result.receipt, sequence: 2n }), /rollback/);
  assert.throws(() => releaseManifest(policy, chain, approval, filename, "web-browser", 11n), /pin/);
  assert.throws(() => releaseManifest(policy, pin, { manifest, signatures: {} },
    filename, "web-browser", 11n), /quorum/);
  const changed = bytes.slice();
  changed[0] ^= 1;
  await assert.rejects(verifyRelease(policy, pin, approval, new File([changed], filename), "web-browser", 11n), /bytes/);
});
