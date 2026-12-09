import { publicKeys, initialAccount, signByFamily, signMessage } from "./keys.mjs";
import { freshCheckpoint } from "./checkpoint.mjs";
import { accountPattern, canonical, check, digest, encode, fields, integer, matches, maxInteger,
  shaHex, transcript } from "./wire.mjs";

export function findAccount(checkpoint, keys) {
  const expected = canonical(publicKeys(keys));
  const matches = Object.entries(checkpoint.accounts).filter(([, record]) => canonical(record.policy.keys) === expected);
  check(matches.length < 2, "account_ambiguous");
  return matches[0]?.[0] ?? null;
}

export function receivingCard(chain, keys) {
  const account = initialAccount(chain, keys);
  const card = { schema: "cryptogenesis.wallet.receive.v1", chain_id: chain, account,
    policy: { version: 1n, threshold: 2n, keys: publicKeys(keys) } };
  return { ...card, fingerprint: digest("wallet-receive-card", card) };
}

export function address(chain, account) {
  return "sovereign:v1:" + chain + ":" + account;
}

export function amountFromText(value, decimals) {
  check(typeof value === "string" && /^[0-9]{1,19}(?:\.[0-9]{1,18})?$/.test(value), "amount");
  const [whole, fraction = ""] = value.split(".");
  check(fraction.length <= decimals, "amount");
  const amount = BigInt(whole + fraction.padEnd(decimals, "0"));
  check(amount > 0n && amount <= maxInteger, "amount");
  return amount;
}

export function formatAmount(atoms, decimals) {
  if (decimals === 0) return atoms.toString();
  const str = atoms.toString().padStart(decimals + 1, "0");
  const fraction = str.slice(-decimals).replace(/0+$/, "");
  return str.slice(0, -decimals) + (fraction ? "." + fraction : "");
}

export function reviewTransfer(network, checkpoint, keys, destination, amount, now) {
  freshCheckpoint(network, checkpoint.statement, now);
  const account = findAccount(checkpoint, keys);
  check(account !== null, "account");
  const prefix = "sovereign:v1:" + network.chain + ":";
  const recipient = destination.startsWith(prefix) ? destination.slice(prefix.length) : destination;
  check(matches(recipient, accountPattern) && !/^0[xX][0-9a-fA-F]{40}$/.test(recipient) &&
    Object.hasOwn(checkpoint.accounts, recipient) && recipient !== account, "recipient");
  const genesis = network.genesis;
  check(account !== "governance" && account !== genesis.contribution_pool?.account &&
    account !== genesis.omega_reserve?.account, "account");
  if (network.symbol === "SOV") {
    const founder = genesis.founder_authority;
    check(!Object.keys(founder.reserve_mandates).some((role) =>
      founder.allocation_accounts[role] === account), "account");
  }
  integer(amount, 1n);
  const fee = genesis.native_fees ? integer(genesis.native_fees.transfer) : 0n;
  check(amount + fee <= checkpoint.accounts[account].balance, "funds");
  const body = {
    protocol: 1n, chain_id: network.chain, kind: "transfer", actor: account,
    nonce: checkpoint.accounts[account].nonce, policy_version: checkpoint.accounts[account].policy.version,
    valid_until: integer(checkpoint.statement.height + 20n, 1n),
    payload: { to: recipient, amount, ...(genesis.native_fees ? { fee } : {}) },
  };
  return { body, fee };
}

export function authorizeTransfer(network, checkpoint, keys, review, now) {
  const { body } = reviewTransfer(network, checkpoint, keys, review.body.payload.to, review.body.payload.amount, now);
  check(canonical(review.body) === canonical(body), "freshness");
  const envelope = { body, signatures: signMessage(keys, transcript("CRYPTOGENESIS/transaction/v1", body)),
    proof: {}, approvals: {} };
  return { envelope, id: shaHex(encode(canonical(envelope))) };
}

export function reviewRegistration(network, checkpoint, keys, request, now) {
  freshCheckpoint(network, checkpoint.statement, now);
  fields(request, ["schema", "anchor", "transaction"]);
  const statement = checkpoint.statement;
  check(request.schema === "cryptogenesis.offline-transaction.v1" &&
    canonical(request.anchor) === canonical({ chain_id: network.chain, tip: statement.block_id, height: statement.height }), "proof");
  const body = request.transaction;
  fields(body, ["protocol", "chain_id", "kind", "actor", "nonce", "policy_version", "valid_until", "payload"]);
  const card = receivingCard(network.chain, keys);
  check(findAccount(checkpoint, keys) === null && !Object.hasOwn(checkpoint.accounts, card.account), "account");
  const sponsor = checkpoint.accounts[body.actor];
  const fees = network.genesis.native_fees;
  if (network.symbol === "SOV") {
    check(!Object.values(network.genesis.founder_authority.allocation_accounts).includes(body.actor), "account");
  }
  check(matches(body.actor, accountPattern) && body.actor !== card.account && sponsor &&
    body.protocol === 1n && body.kind === "sponsor_account" && body.chain_id === network.chain &&
    body.nonce === sponsor.nonce && body.policy_version === sponsor.policy.version && fees, "account");
  integer(body.valid_until, statement.height + 1n, statement.height + 100000n);
  fields(body.payload, ["account", "amount", "fee", "policy"]);
  check(body.payload.account === card.account && canonical(body.payload.policy) === canonical(card.policy) &&
    body.payload.fee === integer(fees.registration) &&
    integer(body.payload.amount) + body.payload.fee <= sponsor.balance, "account");
  return { id: digest("offline-transaction-request", request), body };
}

export function authorizeRegistration(network, checkpoint, keys, request, approved, now) {
  const { id, body } = reviewRegistration(network, checkpoint, keys, request, now);
  check(id === approved, "freshness");
  const signatures = signMessage(keys, transcript("CRYPTOGENESIS/possession/v1", body));
  return Object.entries(signatures).map(([algorithm, signature]) => {
    const record = { request_id: id, purpose: "proof", algorithm, signature };
    const receipt = signByFamily(algorithm, keys[algorithm], transcript("CRYPTOGENESIS/offline-receipt/v1", record));
    return { schema: "cryptogenesis.offline-fragment.v1", ...record, receipt };
  });
}
