import { dualKeys, validateRoster, verifyQuorum } from "./authority.mjs";
import { accountPattern, check, commitmentPattern, digest, encode, fields, integer, matches,
  maxInteger, object, parseWire, shaHex, transcript } from "./wire.mjs";

function checkNoRolesOverlap(witnessKeys, entries) {
  for (const role of Object.values(object(entries))) {
    const keys = role.keys ?? role.policy?.keys;
    check(!Object.values(object(keys)).some((key) => witnessKeys.has(key)), "authority");
    if (role.recovery) {
      check(!Object.values(object(role.recovery.keys)).some((key) => witnessKeys.has(key)), "authority");
    }
  }
}

export function verifyProfile(profile, pin) {
  fields(profile, ["schema", "chain_id", "genesis", "witness_policy", "witness_pin", "minimum_height"]);
  check(profile.schema === "cryptogenesis.wallet.network.v1" && matches(pin, commitmentPattern) &&
    digest("wallet-network-profile-v1", profile) === pin, "pin");
  const genesis = object(profile.genesis);
  const chain = digest("genesis", genesis);
  check(chain === profile.chain_id && genesis.round_protocol === "standard-dual-pq-rounds-v2" &&
    genesis.launch_profile === "pq-only-valueless-v1" && !Object.hasOwn(genesis, "financial_authority"), "network");
  const asset = genesis.native_asset;
  if (asset) {
    fields(asset, ["symbol", "decimals"]);
    check(asset.symbol === "TEST", "network");
    integer(asset.decimals, 0n, 18n);
  }
  const policy = profile.witness_policy;
  fields(policy, ["schema", "chain_id", "version", "witness_threshold", "witnesses",
    "minimum_height", "maximum_age_seconds"]);
  check(policy.schema === "cryptogenesis.checkpoint-policy.v1" && policy.chain_id === chain &&
    digest("checkpoint-witness-policy", policy) === profile.witness_pin, "pin");
  const names = validateRoster(policy.witnesses, policy.witness_threshold, 2, 8, false);
  const roster = Object.create(null);
  const witnessKeys = new Set();
  for (const name of names) {
    const witness = policy.witnesses[name];
    fields(witness, ["threshold", "keys"]);
    check(witness.threshold === 2n, "authority");
    dualKeys(witness.keys, witnessKeys);
    roster[name] = witness.keys;
  }
  integer(policy.version, 1n);
  integer(policy.maximum_age_seconds, 1n);
  integer(profile.minimum_height, integer(policy.minimum_height, 1n));
  checkNoRolesOverlap(witnessKeys, genesis.accounts);
  checkNoRolesOverlap(witnessKeys, genesis.validators);
  checkNoRolesOverlap(witnessKeys, genesis.governors ?? {});
  return { chain, genesis, policy, roster, witnessKeys, pin: profile.witness_pin,
    minimum: profile.minimum_height, decimals: Number(asset?.decimals ?? 0n) };
}

export function verifyBundledNetwork(element) {
  return verifyProfile(parseWire(element.textContent), element.dataset.pin);
}

export function freshCheckpoint(network, statement, now) {
  fields(statement, ["schema", "chain_id", "policy_digest", "policy_version", "height",
    "block_id", "state_root", "issued_at", "valid_until"]);
  check(statement.schema === "cryptogenesis.checkpoint-statement.v1" &&
    statement.chain_id === network.chain && statement.policy_digest === network.pin &&
    statement.policy_version === network.policy.version && matches(statement.block_id, commitmentPattern) &&
    matches(statement.state_root, commitmentPattern), "network");
  integer(statement.height, network.minimum);
  const issued = integer(statement.issued_at);
  const valid = integer(statement.valid_until, issued + 1n);
  check(now >= issued && now < valid && valid - issued <= network.policy.maximum_age_seconds, "freshness");
}

function recordInRows(rows, length, account, prefix) {
  check(Array.isArray(rows) && rows.length === length, "proof");
  let previous = "";
  let record;
  for (const entry of rows) {
    check(Array.isArray(entry) && entry.length === 2 && matches(entry[0], accountPattern) &&
      entry[0] > previous, "proof");
    if (prefix !== undefined) check(shaHex(encode(entry[0])).startsWith(prefix), "proof");
    object(entry[1]);
    if (entry[0] === account) record = entry[1];
    previous = entry[0];
  }
  return record;
}

function recordInTree(nodes, root, account) {
  check(Array.isArray(nodes) && nodes.length >= 1 && nodes.length <= 65, "proof");
  const path = shaHex(encode(account));
  for (let depth = 0; depth < nodes.length; depth++) {
    const node = object(nodes[depth]);
    check(digest("ledger-native-account-node-v1", node) === root, "proof");
    if (Object.hasOwn(node, "rows")) {
      fields(node, ["rows"]);
      check(Array.isArray(node.rows) && node.rows.length > 0 && node.rows.length <= 16 &&
        depth === nodes.length - 1, "proof");
      return recordInRows(node.rows, node.rows.length, account, path.slice(0, depth));
    }
    fields(node, ["children"]);
    check(depth < 64 && Array.isArray(node.children) && node.children.length >= 1 &&
      node.children.length <= 16, "proof");
    let previous = -1n;
    root = undefined;
    for (const child of node.children) {
      check(Array.isArray(child) && child.length === 2 && matches(child[1], commitmentPattern), "proof");
      previous = integer(child[0], previous + 1n, 15n);
      if (previous === BigInt(parseInt(path[depth], 16))) root = child[1];
    }
    check(root !== undefined, "proof");
  }
  throw new Error("proof");
}

function verifyAccount(network, statement, proof) {
  fields(proof, ["schema", "chain_id", "height", "tip", "state_root", "account", "record"]);
  const account = proof.account;
  check(proof.schema === "cryptogenesis.native-balance.v1" && proof.chain_id === network.chain &&
    proof.height === statement.height && proof.tip === statement.block_id &&
    proof.state_root === statement.state_root && matches(account, accountPattern), "proof");
  const value = object(proof.record);
  const tree = Object.hasOwn(value, "nodes");
  fields(value, ["schema", "section", "key", "manifest", ...(tree ? ["nodes"] : ["position", "page"])]);
  check(value.schema === "cryptogenesis.native-account-page.v1" && value.section === "accounts" &&
    value.key === account && digest("ledger-paged-state", value.manifest) === statement.state_root, "proof");
  const manifest = value.manifest;
  check(Array.isArray(manifest.pages) && Array.isArray(manifest.metadata.retired_families) &&
    manifest.metadata.retired_families.every((family) => family === "elliptic-curve"), "proof");
  const count = integer(manifest.count, 1n);
  checkNoRolesOverlap(network.witnessKeys, manifest.metadata.validators);
  checkNoRolesOverlap(network.witnessKeys, manifest.metadata.governors ?? {});
  let record;
  if (tree) {
    check(matches(manifest.account_tree, commitmentPattern), "proof");
    record = recordInTree(value.nodes, manifest.account_tree, account);
  } else {
    check(!Object.hasOwn(manifest, "account_tree"), "proof");
    integer(count, 1n, 32768n);
    const start = integer(value.position, 0n, (count - 1n) / 16n) * 16n;
    const length = Number(count - start < 16n ? count - start : 16n);
    check(digest("ledger-account-page", value.page) === manifest.pages[Number(value.position)], "proof");
    record = recordInRows(value.page, length, account);
  }
  check(record !== undefined, "proof");
  fields(record.policy, ["version", "threshold", "keys"]);
  check(record.policy.threshold === 2n, "account");
  dualKeys(record.policy.keys);
  checkNoRolesOverlap(network.witnessKeys, { [account]: record });
  integer(record.policy.version, 1n, maxInteger - 1n);
  integer(record.balance);
  integer(record.nonce, 0n, maxInteger - 1n);
  return record;
}

export function verifyCheckpoint(network, packet, now, previous) {
  fields(packet, ["schema", "checkpoint", "accounts"]);
  check(packet.schema === "cryptogenesis.wallet.browser-checkpoint.v1" && Array.isArray(packet.accounts) &&
    packet.accounts.length >= 1 && packet.accounts.length <= 12, "proof");
  const bundle = packet.checkpoint;
  fields(bundle, ["schema", "statement", "approvals"]);
  check(bundle.schema === "cryptogenesis.checkpoint-bundle.v1", "network");
  const statement = bundle.statement;
  freshCheckpoint(network, statement, now);
  if (previous) {
    check(statement.height >= previous.height && statement.issued_at >= previous.issued_at &&
      (statement.height !== previous.height || (statement.block_id === previous.block_id &&
        statement.state_root === previous.state_root)), "rollback");
  }
  verifyQuorum(network.roster, bundle.approvals, network.policy.witness_threshold,
    transcript("CRYPTOGENESIS/checkpoint/v1", statement));
  const accounts = Object.create(null);
  for (const proof of packet.accounts) {
    const record = verifyAccount(network, statement, proof);
    check(!Object.hasOwn(accounts, proof.account), "proof");
    accounts[proof.account] = record;
  }
  return { statement, accounts };
}
