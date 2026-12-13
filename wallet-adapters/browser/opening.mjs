import { dualKeys, verifyQuorum } from "./authority.mjs";
import { canonical, check, commitmentPattern, digest, fields, identityPattern, integer, matches,
  object, transcript } from "./wire.mjs";

export const profileSchema = "sovereign.browser-network.v1";
const commissioningDomain = "SOVEREIGN/commissioned-financial-chain/v1";
const openingDomain = "SOVEREIGN/browser-public-opening/v1";
const commit = /^[0-9a-f]{40}$/;
const sha = /^[0-9a-f]{64}$/;

function nativeKeys(policy, distinct) {
  fields(policy, ["version", "threshold", "keys"]);
  integer(policy.version, 1n);
  check(policy.threshold === 2n, "authority");
  dualKeys(policy.keys, distinct);
  return policy.keys;
}

export function verifyOpening(profile, pin, now) {
  fields(profile, ["schema", "network", "activation_policy", "commissioning", "opening"]);
  check(profile.schema === profileSchema && matches(pin, commitmentPattern) &&
    digest(profileSchema, profile) === pin, "pin");
  const { network, activation_policy: authority, commissioning, opening } = profile;
  const genesis = object(network.genesis);
  const chain = digest("genesis", genesis);
  check(chain === network.chain_id && genesis.launch_profile === "pq-only-valueless-v1" &&
    genesis.round_protocol === "standard-dual-pq-rounds-v2" && genesis.native_fees &&
    genesis.native_asset?.symbol === "SOV" && genesis.native_asset.decimals === 9n &&
    ["sovereign.founder-authority.v3", "sovereign.founder-authority.v4"].includes(genesis.founder_authority?.schema), "network");
  fields(authority, ["schema", "authorities", "founder", "monetary_terms"]);
  check(authority.schema === "cryptogenesis.financial-authority.v5" &&
    digest("financial-activation-authority", authority) === genesis.financial_authority, "authority");
  const founder = authority.founder;
  fields(founder, ["identity", "policy"]);
  const enrolled = genesis.founder_authority;
  check(founder.identity === enrolled.identity && matches(founder.identity, identityPattern) &&
    canonical(founder.policy) === canonical(enrolled.policy) &&
    canonical(authority.monetary_terms.allocation_accounts) === canonical(enrolled.allocation_accounts),
  "authority");
  const authorityKeys = new Set();
  const founderKeys = nativeKeys(founder.policy, authorityKeys);
  const roster = Object.create(null);
  const entries = Object.entries(object(authority.authorities));
  check([4, 7].includes(entries.length), "authority");
  for (const [name, policy] of entries) {
    check(matches(name, identityPattern) && name !== founder.identity && !Object.hasOwn(genesis.accounts, name) &&
      !Object.hasOwn(genesis.validators, name) && !Object.hasOwn(genesis.governors ?? {}, name), "authority");
    roster[name] = nativeKeys(policy, authorityKeys);
  }
  fields(commissioning, ["statement", "signatures"]);
  const commissioned = commissioning.statement;
  fields(commissioned, ["schema", "chain_id", "approval_id", "first_block", "observed_at"]);
  check(commissioned.schema === "sovereign.financial-commissioning.v1" && commissioned.chain_id === chain &&
    matches(commissioned.approval_id, commitmentPattern) && matches(commissioned.first_block, commitmentPattern),
  "network");
  integer(commissioned.observed_at, 1n, now);
  verifyQuorum(roster, commissioning.signatures, BigInt(Math.floor(2 * entries.length / 3) + 1),
    transcript(commissioningDomain, commissioned));

  fields(opening, ["statement", "signatures"]);
  const statement = opening.statement;
  fields(statement, ["schema", "source", "tree", "manifest_sha256", "chain_id", "network_profile",
    "commissioning", "founding_approval", "first_block"]);
  check(statement.schema === "sovereign.browser-public-opening.v1" && statement.chain_id === chain &&
    matches(statement.source, commit) && matches(statement.tree, commit) && matches(statement.manifest_sha256, sha) &&
    statement.network_profile === digest("wallet-network-profile-v1", network) &&
    statement.commissioning === digest("browser-commissioning-v1", commissioning) &&
    statement.founding_approval === commissioned.approval_id && statement.first_block === commissioned.first_block,
  "network");
  verifyQuorum({ [founder.identity]: founderKeys }, { [founder.identity]: opening.signatures }, 1n,
    transcript(openingDomain, statement));
  return { network, authorityKeys, firstBlock: commissioned.first_block, admittedAt: commissioned.observed_at };
}
