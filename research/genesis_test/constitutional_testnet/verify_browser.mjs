// Real browser verification modules, executed with Node against ephemeral native TEST proofs.
// No listener, network, private key, browser storage, signing, or financial activation.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseWire } from "../../../wallet-adapters/browser/wire.mjs";
import { verifyProfile, verifyCheckpoint } from "../../../wallet-adapters/browser/checkpoint.mjs";
import { verifySettlement } from "../../../wallet-adapters/browser/settlement.mjs";
import { amountFromText, formatAmount } from "../../../wallet-adapters/browser/wallet.mjs";

assert.equal(process.argv.length, 4, "two disposable native fixture files required");
const packets = process.argv.slice(2).map(path => parseWire(readFileSync(path, "utf8")));
const specs = [
  { decimals: 9, founder: 52_200_000_000_000_000n, amount: "0.000000001", supply: "1000000000" },
  { decimals: 0, founder: 10_000n, amount: "1", supply: "10000" },
];
let refusals = 0;
const refuse = fn => { assert.throws(fn); refusals++; };
const networks = packets.map((p, i) => {
  const spec = specs[i];
  const network = verifyProfile(p.profile, p.profile_pin, p.now);
  assert.equal(network.symbol, "TEST");
  assert.equal(network.decimals, spec.decimals);
  assert.ok(!Object.hasOwn(network.genesis, "financial_authority"));
  assert.equal(formatAmount(Object.values(network.genesis.accounts)
    .reduce((total, account) => total + account.balance, 0n), network.decimals), spec.supply);
  assert.equal(amountFromText(spec.amount, network.decimals), 1n);
  const checkpoint = verifyCheckpoint(network, p.checkpoint, p.now);
  assert.equal(checkpoint.accounts.founder.balance, spec.founder - 10n);
  assert.equal(checkpoint.accounts.ecosystem.balance, network.genesis.accounts.ecosystem.balance + 1n);
  const receipt = verifySettlement(network, p.settlement, p.expected_id, p.now);
  assert.equal(receipt.height, 1n);
  assert.equal(receipt.statement.block_id, p.expected_tip);
  assert.equal(receipt.statement.height, network.genesis.constitutional_test ? 7n : 1n);
  if (receipt.statement.height === 1n) assert.equal(receipt.block, p.expected_tip);
  refuse(() => verifyCheckpoint(network, p.checkpoint, p.now + 60n));
  refuse(() => verifySettlement(network, p.settlement, p.expected_id, p.now + 60n));
  const altered = structuredClone(p.settlement);
  altered.blocks[0].transactions = [];
  refuse(() => verifySettlement(network, altered, p.expected_id, p.now));
  refuse(() => verifySettlement(network, p.settlement, "0".repeat(64), p.now));
  const alteredCheckpoint = structuredClone(p.checkpoint);
  alteredCheckpoint.checkpoint.statement.state_root = "0".repeat(96) + ":" + "0".repeat(96);
  refuse(() => verifyCheckpoint(network, alteredCheckpoint, p.now));
  refuse(() => amountFromText(spec.decimals === 9 ? "0.0000000001" : "1.1", network.decimals));
  return network;
});
assert.notEqual(networks[0].chain, networks[1].chain);
for (let i = 0; i < 2; i++) {
  const wrong = packets[1-i], network = networks[i];
  refuse(() => verifyProfile(wrong.profile, packets[i].profile_pin, wrong.now));
  refuse(() => verifyCheckpoint(network, wrong.checkpoint, wrong.now));
  refuse(() => verifySettlement(network, wrong.settlement, wrong.expected_id, wrong.now));
}
console.log(JSON.stringify({
  scope: "actual browser verification modules under Node; native disposable proofs only",
  native_profiles: 2, witnessed_balance_checks: 4, verified_receipts: 2,
  precise_asset_display: "2/2 PASS", invalid_or_cross_network_inputs_refused: refusals,
  browser_ui: "NOT TESTED", public_deployment: false, financial_activation: false
}));
