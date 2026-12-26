import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { ml_dsa65 } from "@noble/post-quantum/ml-dsa.js";
import { slh_dsa_sha2_128f } from "@noble/post-quantum/slh-dsa.js";
import { hexToBytes } from "@noble/hashes/utils.js";
import { verifyProfile } from "./checkpoint.mjs";
import { deriveKeys, initialAccount, publicKeys, signMessage, verifySignature } from "./keys.mjs";
import { releaseManifest, verifyRelease } from "./release.mjs";
import { verifySettlement } from "./settlement.mjs";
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

test("SOV profile admits only the exact constitutional opening and proves witnessed settlement", () => {
  const keys = (name) => deriveKeys(words, name, chain);
  const policy = (key) => ({ version: 1n, threshold: 2n, keys: publicKeys(key) });
  const approvals = (signers, domain, statement) => Object.fromEntries(
    Object.entries(signers).map(([name, key]) => [name, signMessage(key, transcript(domain, statement))]),
  );
  const founder = keys("founder");
  const authorities = Object.fromEntries(["a", "b", "c", "d"].map((name) => [name, keys(name)]));
  const signing = { a: authorities.a, b: authorities.b, c: authorities.c };
  const witnesses = { one: keys("witness one"), two: keys("witness two") };
  const allocation = { founder: "personal" };
  const activation = { schema: "cryptogenesis.financial-authority.v5",
    authorities: Object.fromEntries(Object.entries(authorities).map(([name, key]) => [name, policy(key)])),
    founder: { identity: "founder", policy: policy(founder) }, monetary_terms: { allocation_accounts: allocation } };
  const genesis = { round_protocol: "standard-dual-pq-rounds-v2", launch_profile: "pq-only-valueless-v1",
    native_asset: { symbol: "SOV", decimals: 9n }, native_fees: { transfer: 1n }, accounts: {}, validators: {},
    financial_authority: digest("financial-activation-authority", activation),
    founder_authority: { schema: "sovereign.founder-authority.v3", ...activation.founder, allocation_accounts: allocation } };
  const chainId = digest("genesis", genesis);
  const witnessPolicy = { schema: "cryptogenesis.checkpoint-policy.v1", chain_id: chainId, version: 1n,
    witness_threshold: 2n, minimum_height: 1n, maximum_age_seconds: 20n,
    witnesses: Object.fromEntries(Object.entries(witnesses).map(([name, key]) => [name, {
      keys: publicKeys(key), threshold: 2n,
    }])) };
  const network = { schema: "cryptogenesis.wallet.network.v1", chain_id: chainId, genesis, minimum_height: 1n,
    witness_policy: witnessPolicy, witness_pin: digest("checkpoint-witness-policy", witnessPolicy) };
  const item = { body: { amount: 19n } };
  const block = { chain_id: chainId, height: 1n, parent_hash: chainId, state_root: digest("state", {}),
    transactions: [item] };
  const first = digest("block", block);
  const commissioning = { schema: "sovereign.financial-commissioning.v1", chain_id: chainId,
    approval_id: digest("approval", {}), first_block: first, observed_at: 100n };
  const certified = { statement: commissioning,
    signatures: approvals(signing, "SOVEREIGN/commissioned-financial-chain/v1", commissioning) };
  const opening = { schema: "sovereign.browser-public-opening.v1", source: "a".repeat(40), tree: "b".repeat(40),
    manifest_sha256: "c".repeat(64), chain_id: chainId, network_profile: digest("wallet-network-profile-v1", network),
    commissioning: digest("browser-commissioning-v1", certified), founding_approval: commissioning.approval_id,
    first_block: first };
  const profile = { schema: "sovereign.browser-network.v1", network, activation_policy: activation,
    commissioning: certified, opening: { statement: opening,
      signatures: signMessage(founder, transcript("SOVEREIGN/browser-public-opening/v1", opening)) } };
  const pin = digest(profile.schema, profile);
  const admitted = verifyProfile(profile, pin, 102n);
  assert.equal(admitted.symbol, "SOV");
  assert.throws(() => verifyProfile(network, opening.network_profile, 102n));
  const modified = structuredClone(profile);
  modified.opening.statement.manifest_sha256 = "d".repeat(64);
  assert.throws(() => verifyProfile(modified, digest(modified.schema, modified), 102n));
  const statement = { schema: "cryptogenesis.checkpoint-statement.v1", chain_id: chainId,
    policy_digest: network.witness_pin, policy_version: 1n, height: 1n, block_id: first, state_root: block.state_root,
    issued_at: 101n, valid_until: 120n };
  const id = shaHex(encode(canonical(item)));
  const packet = { schema: "cryptogenesis.wallet.browser-settlement.v1", id, blocks: [block],
    checkpoint: { schema: "cryptogenesis.checkpoint-bundle.v1", statement,
      approvals: approvals(witnesses, "CRYPTOGENESIS/checkpoint/v1", statement) } };
  assert.equal(verifySettlement(admitted, packet, id, 102n).block, first);
  assert.throws(() => verifySettlement(admitted, packet, id, 120n));
  assert.throws(() => verifySettlement(admitted, { ...packet, blocks: [{ ...block, transactions: [] }] }, id, 102n));
});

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

test("TEST submission scope binds chain, sender and native nonce across competing envelopes", async () => {
  const { slot, dispatchRecord } = await import("./dispatch.mjs");
  const body = { chain_id: "genesis-a", actor: "payer", nonce: 0n, valid_until: 23n };
  const key = slot(body);
  assert.equal(key, slot({ ...body, payload: { amount: 1n }, valid_until: 30n }));
  for (const change of [{ chain_id: "genesis-b" }, { actor: "other" }, { nonce: 1n }]) {
    assert.notEqual(key, slot({ ...body, ...change }));
  }
  // Node has no browser IndexedDB. Refuse instead of quietly bypassing the journal.
  await assert.rejects(dispatchRecord(body, undefined, "1".repeat(64)), /journal/);
});

test("TEST submission replacement requires unused nonce after expiry and an unexpired new envelope", async () => {
  const { replaceable } = await import("./dispatch.mjs");
  const old = { id: "a".repeat(64), expiry: 23n };
  const body = { chain_id: "genesis", actor: "payer", nonce: 0n, valid_until: 30n };
  const proof = (height, nonce) => ({ statement: { height, chain_id: "genesis" }, accounts: { payer: { nonce } } });
  assert.equal(replaceable(old, body, undefined), false);
  assert.equal(replaceable(old, body, proof(22n, 0n)), false);
  assert.equal(replaceable(old, body, proof(23n, 1n)), false);
  assert.equal(replaceable(old, body, proof(30n, 0n)), false);
  assert.equal(replaceable(old, body, proof(23n, 0n)), true);
  assert.equal(replaceable(old, { ...body, chain_id: "other" }, proof(23n, 0n)), false);
  assert.throws(() => replaceable(null, body, proof(24n, 0n)), /journal/);
  assert.throws(() => replaceable({ ...old, id: "" }, body, proof(24n, 0n)), /journal/);
});

test("TEST journal holds controls through commit and leaves the next UI action available", async () => {
  const { DispatchGuard } = await import("./dispatch.mjs");
  const guard = new DispatchGuard();
  const controls = [{ disabled: false }, { disabled: true }];
  let complete;
  const commit = new Promise((resolve) => { complete = resolve; });
  let sent = 0;
  const attempt = guard.reserve(controls, () => commit).then(() => { sent++; });
  assert.equal(guard.pending, true);
  assert.deepEqual(controls.map((c) => c.disabled), [true, true]);
  await assert.rejects(guard.reserve(controls, () => { sent++; }), /journal/);
  assert.equal(sent, 0);
  complete();
  await attempt;
  assert.equal(sent, 1);
  assert.equal(guard.pending, false);
  assert.deepEqual(controls.map((c) => c.disabled), [false, true]);
  await assert.rejects(guard.reserve(controls, () => { throw Error("journal"); }), /journal/);
  assert.equal(guard.pending, false);
  assert.equal(controls[0].disabled, false);
});

test("TEST replacement rechecks freshness and the current session checkpoint", async () => {
  const { replacementProof } = await import("./dispatch.mjs");
  const hash = "a".repeat(96) + ":" + "b".repeat(96);
  const network = { chain: "chain", pin: hash, minimum: 1n, policy: { version: 1n, maximum_age_seconds: 10n } };
  const statement = { schema: "cryptogenesis.checkpoint-statement.v1", chain_id: network.chain,
    policy_digest: hash, policy_version: 1n, height: 23n, block_id: hash, state_root: hash,
    issued_at: 100n, valid_until: 110n };
  const proof = { statement, accounts: { payer: { nonce: 0n } } };
  assert.equal(replacementProof(network, proof, statement, 109n), proof);
  assert.equal(replacementProof(network, proof, statement, 110n), undefined);
  assert.equal(replacementProof(network, proof, statement, 99n), undefined);
  assert.equal(replacementProof(network, proof, { ...statement, height: 24n }, 109n), undefined);
  assert.equal(replacementProof({ ...network, chain: "other" }, proof, statement, 109n), undefined);
});
