// The build resolves these modules in wallet-adapters/browser.
// Check the fixed TEST-Y H1–15 signatures and linkage only. State transitions,
// execution outputs, balances and the mandate itself require native replay.
import { dualKeys, verifyQuorum } from "./authority.mjs";
import {
  canonical, check, commitmentPattern, digest, fields, matches, parseWire, shaHex, transcript, wireLimit,
} from "./wire.mjs";

const genesisHash = "49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8";
const tip15 = "3f3db8cdf1eff90b9788bb7a2880a58fd451f6bda16b250bf9f092113eacd35e5e105c547c2a3cbb253201eb532bb480:40a10af2bbfa35641dfbfae666c00ab01cb3228e49cf7f4f4dbb71074de9f48d240c68daaa49de609126d103fd4cb9a8";
const lastHeight = 15;
const witnessDomain = "SOVEREIGN/v888/isolated-test-checkpoint/1";
const mandateDomain = "SOVEREIGN/v888/isolated-test-mandate/1";
const txDomain = "CRYPTOGENESIS/transaction/v1";

function checkPolicy(policy, distinct) {
  fields(policy, ["keys", "threshold", "version"]);
  check(policy.version === 1n && policy.threshold === 2n, "policy");
  dualKeys(policy.keys, distinct);
  return policy.keys;
}

function roster(policies, names, distinct) {
  fields(policies, names);
  return Object.fromEntries(names.map(name => [name, checkPolicy(policies[name], distinct)]));
}

function verifyTransaction(tx, height, chain, parent, owners, holder, nextNonce) {
  fields(tx, ["body", "signatures", "proof", "approvals"]);
  fields(tx.approvals, []);
  const body = tx.body;
  fields(body, ["protocol", "chain_id", "kind", "actor", "nonce", "policy_version", "valid_until", "payload"]);
  check(body.protocol === 1n && body.chain_id === chain && body.valid_until === height, "transaction");
  if (height === 1n) {
    // profile.message(body, "holder", "founding-holder") is role-separated.
    fields(tx.proof, ["review", "consent"]);
    fields(tx.proof.review, []);
    fields(tx.proof.consent, []);
    fields(body.payload, ["action", "parent", "policy"]);
    check(body.actor === "governance" && body.kind === "test_mandate_action" &&
      body.nonce === 0n && body.policy_version === 0n && body.payload.parent === parent &&
      body.payload.action.kind === "record" && body.payload.policy === null, "mandate");
    const role = canonical(["holder", "founding-holder"]);
    const message = transcript(mandateDomain + "\0" + role + "\0" + txDomain, body);
    verifyQuorum({ holder }, { holder: tx.signatures }, 1n, message);
    return;
  }
  // There were no account rotations or membership changes through H15.
  fields(tx.proof, []);
  const actor = height === 2n ? "founder" : height <= 12n ? "builder" : "visitor";
  const kind = height >= 4n && height <= 12n ? "compute" : "transfer";
  check(body.actor === actor && body.kind === kind && body.policy_version === 1n &&
    body.nonce === nextNonce[actor], "owner");
  verifyQuorum(owners, { [actor]: tx.signatures }, 1n, transcript(txDomain, body));
  nextNonce[actor]++;
}

// The calling worker also pins the exact files by SHA-256 before invoking us.
globalThis.verifyHistory = async function verifyHistory(records) {
  check(records instanceof Map && records.size === 1 + 2 * lastHeight, "inventory");
  const decoder = new TextDecoder("utf-8", { fatal: true, ignoreBOM: true });
  function read(name) {
    const bytes = records.get(name);
    check(bytes instanceof Uint8Array && bytes.length <= wireLimit, "record");
    if (name === "genesis.json") check(shaHex(bytes) === genesisHash, "genesis");
    const text = decoder.decode(bytes);
    const value = parseWire(text);
    check(canonical(value) === text, "canonical");
    return value;
  }
  const g = read("genesis.json");
  const chain = digest("genesis", g);
  const active = g.evolution_registry.active;
  check(g.protocol === 1n && g.round_protocol === "standard-dual-pq-rounds-v2" &&
    active.consensus.implementation === "sustained-dual-pq-v2" && !Object.hasOwn(active, "cryptography") &&
    g.founder_authority.identity === "founding-holder", "profile");
  const distinct = new Set();
  const validators = roster(g.validators, ["node1", "node2", "node3", "node4"], distinct);
  const witnesses = roster(g.constitutional_test.witnesses, ["watch1", "watch2", "watch3"], distinct);
  const holder = checkPolicy(g.founder_authority.policy, distinct);
  const nextNonce = { founder: 0n, builder: 0n, visitor: 0n };
  const owners = Object.fromEntries(Object.keys(nextNonce).map(name =>
    [name, checkPolicy(g.accounts[name].policy, distinct)]));
  let tip = chain;
  let stateRoot;
  let validatorVotes = 0, witnessVotes = 0, ownerSignatures = 0, holderSignatures = 0;
  for (let i = 1; i <= lastHeight; i++) {
    const height = BigInt(i);
    const block = read("block-" + i);
    fields(block, ["body", "certificate"]);
    const { body, certificate } = block;
    fields(body, ["protocol", "chain_id", "height", "parent_hash", "epoch", "transactions", "state_root"]);
    check(body.protocol === 1n && body.chain_id === chain && body.height === height &&
      body.epoch === 0n && body.parent_hash === tip && matches(body.state_root, commitmentPattern), "link");
    check(Array.isArray(body.transactions) && body.transactions.length === 1, "transaction count");
    verifyTransaction(body.transactions[0], height, chain, tip, owners, holder, nextNonce);
    if (i === 1) holderSignatures++;
    else ownerSignatures++;
    check(Object.keys(certificate).length === 3, "certificate");
    verifyQuorum(validators, certificate, 3n, transcript("CRYPTOGENESIS/finality/v1", body));
    validatorVotes += Object.keys(certificate).length;
    tip = digest("block", body);
    stateRoot = body.state_root;
    const checkpoint = read("witness-" + i);
    fields(checkpoint, ["claim", "proof"]);
    const { claim, proof } = checkpoint;
    fields(claim, ["chain", "height", "tip", "state_root"]);
    check(claim.chain === chain && claim.height === height && claim.tip === tip &&
      claim.state_root === stateRoot, "checkpoint");
    check(Object.keys(proof).length === 2, "witness quorum");
    verifyQuorum(witnesses, proof, 2n, transcript(witnessDomain, claim));
    witnessVotes += Object.keys(proof).length;
  }
  check(tip === tip15, "terminal block");
  const signatures = 2 * (validatorVotes + witnessVotes + ownerSignatures + holderSignatures);
  return { height: lastHeight, validatorVotes, witnessVotes, ownerSignatures, holderSignatures,
    signatures, chain, tip, stateRoot };
};
