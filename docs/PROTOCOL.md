# CRYPTOGENESIS v1 protocol

This is an experimental permissioned ledger and a cryptographic migration
reference implementation. The protocol and tests demonstrate specific behavior
under the assumptions below. They do not establish production security or
resilience against arbitrary future intelligence.

## 1. Trust anchor and scope

Each node begins with exactly the same trusted genesis document. Genesis names
the protocol version, initial account allocations and public authorization
policies, and four validator identities with their public policies. Its
commitment is the chain identifier and the height-zero parent reference.

Genesis has this shape:

```json
{
  "protocol": 1,
  "name": "CRYPTOGENESIS research",
  "accounts": {
    "alice": {"balance": 1000, "policy": {"version": 1, "threshold": 2, "keys": {}}}
  },
  "validators": {}
}
```

The empty key and validator maps above are schematic placeholders, not a valid
genesis. A valid genesis contains at least two distinct supported families per
policy and exactly four validators. Public key reuse across genesis identities
is rejected. Initial allocations are the entire supply: registration creates a
zero-balance account and transfers conserve total supply. There is no mining,
minting, staking, fee market, smart-contract virtual machine, or bridge.

Account and validator identifiers are case-sensitive ASCII names of at most 64
characters. They are local ledger identifiers, not claims about legal identity,
external wallets, or ownership on another chain. `governance` is reserved.

## 2. Cryptographic suites and policies

The fixed v1 registry contains these suites:

| Algorithm identifier | OpenSSL implementation | Family counted for authorization |
|---|---|---|
| `ed25519` | ED25519 | `elliptic-curve` |
| `ml-dsa-65` | ML-DSA-65 | `lattice` |
| `slh-dsa-sha2-128f` | SLH-DSA-SHA2-128f | `hash-based` |

The application delegates primitives to OpenSSL. The public-key encoding is
canonical base64 DER SubjectPublicKeyInfo. The backend verifies the algorithm
OID, key length, DER structure and public-key validity before use. A different
algorithm label cannot turn one key into two families.

An authorization policy contains `version`, `threshold`, and a map of algorithm
identifiers to public keys. The default is two of three distinct families. Every
policy requires at least two families; a policy cannot count multiple parameter
sets or keys from one family as independent defenses. Supplied invalid active
signatures reject the envelope; missing signatures count as zero.

Signatures from a globally retired family count as zero. Retirement never
reduces the threshold automatically. New policies cannot contain retired
families, and a rotation cannot lower its existing threshold. All new keys must
prove possession, even when the ordinary transaction threshold is lower than
the total number of keys.

Changing this registry requires a reviewed software/protocol change. An AI
proposal or external JSON document cannot install executable cryptography.
Adding another key from a broken family does not restore family diversity.

## 3. Canonical wire encoding and commitments

All protocol objects use a constrained JSON profile:

- UTF-8 input, ASCII strings, exact field sets, sorted object keys on encoding,
  and no insignificant whitespace in signed transcripts.
- Duplicate object keys, floating point, non-finite numbers, unsupported types,
  and integers outside `[-(2^63-1), 2^63-1]` are rejected. Semantic numeric fields
  have stricter nonnegative or positive bounds and do not accept booleans.
- A maximum of 2 MiB per encoded object, nesting depth 24, 20,000 structure items,
  and 262,144 characters per string. Blocks contain at most 64 transactions and
  the ledger at most 1,024 accounts; the byte limit can bind earlier.
- An unsigned block reserves 192 KiB of that envelope budget for its finality
  certificate, so honest validators do not lock a proposal too large to certify.

This profile is deliberately smaller than general JSON and is not RFC 8785.
Other implementations must reproduce it exactly.

A commitment is SHA-384 and SHA3-384 over the same domain-framed canonical
object, serialized as `sha384_hex:sha3_384_hex`. Both components must match.
Genesis, block, and state commitments use distinct domain tags. Retaining two
hash functions reduces reliance on one chosen primitive, but does not prove
independence or protection against arbitrary hash failures.

Signatures cover the complete canonical body, prefixed by one of these
non-interchangeable byte domains:

- `CRYPTOGENESIS/transaction/v1` followed by a zero byte.
- `CRYPTOGENESIS/possession/v1` followed by a zero byte.
- `CRYPTOGENESIS/finality/v1` followed by a zero byte.

The OpenSSL adapter additionally supplies the fixed `CRYPTOGENESIS-v1` context
to the two post-quantum signature implementations. Transaction signatures
cannot be reused as possession proofs or finality votes.

## 4. Transactions and ownership transitions

Every transaction body contains exactly:

```text
protocol, chain_id, kind, actor, nonce, policy_version, valid_until, payload
```

Its envelope always contains `body`, `signatures`, `proof`, and `approvals`.
Unused signature maps must be empty. The chain identifier prevents cross-genesis
replay. The next account nonce, current policy version, transaction kind,
complete payload and expiry height are authenticated together. Expiry is a
ledger height, not a potentially inconsistent wall clock.

| Kind | Payload | Authorization and effects |
|---|---|---|
| `transfer` | `to`, positive integer `amount` | Current owner threshold; moves existing units and increments nonce. |
| `register` | `policy` | All new keys sign the transaction; creates an unused identifier with zero balance, policy version 1 and next nonce 1. |
| `rotate` | `policy` | Current owner threshold plus possession proofs from every new key. Increments the policy version and nonce, and clears prepared recovery. |
| `set_recovery` | `policy` | Current owner threshold and possession proofs from distinct recovery keys. Keeps the spending version and increments the nonce. |
| `recover` | `policy` | The prepared threshold and possession proofs from replacement keys. Advances the spending version and nonce and consumes prepared recovery. |
| `clear_recovery` | Empty | Current owner threshold. Clears prepared recovery and increments the nonce. |
| `retire_family` | `family` | Governance quorum; disables counting that family globally and increments governance nonce and epoch. |
| `rotate_validator` | `validator`, `policy` | Governance quorum plus possession proofs from every new validator key; increments its policy version and the governance nonce and epoch. |

Rotation binds the complete proposed key set into both old-owner authorization
and new-key possession proofs. Substituting an attacker's recovery keys invalidates
those signatures. Keys already registered to another identity cannot be reused
by registration or rotation.

Governance transactions use the actor `governance`, the next governance nonce,
and the current governance epoch in `policy_version`. Three distinct current
validators must independently meet their own family thresholds when approving
the transaction. New local genesis configurations select `retirement_rule: survivors-v1`. For these chains, governance approvals for retirement must satisfy the previous validator key policies using the prospective surviving families. A retirement leaving fewer than two registered families is rejected. Governance authority covers family retirement and validator rotation. An owner's policy remains under the account's applicable authorization.

## 5. Blocks and certificates

A block body contains exactly:

```text
protocol, chain_id, height, parent_hash, epoch, transactions, state_root
```

The block must extend the local head by exactly one height. `epoch` identifies
the state before execution. Transactions execute sequentially against a copy of
the current state; every authorization, field, balance and nonce check must
pass. The proposed state commitment must equal the recomputed result. Any
failure rejects the entire block without advancing state, height or parent.

A certified block has `body` and `certificate`, where the certificate maps
validator identifiers to their per-algorithm signatures over the finality
transcript. At least three of the four distinct validators are required. The
**Pre-block validator identities and keys** validate the certificate. Under `survivors-v1`, the certificate for a retirement block also excludes every family retired by that block. Legacy genesis configurations verify historical certificates under the pre-block retirement set. The resulting policies govern subsequent blocks and subsequent transaction execution within the block. Older software requires an upgrade before it can verify extended genesis configurations or recovery transactions.

Two three-of-four signer sets intersect in at least two validators. Under an
assumption of at most one Byzantine validator, and provided an honest validator
durably refuses a second conflicting vote at a given height, two conflicting
certificates cannot both acquire an honest intersection vote. The node layer
must enforce the durable no-double-vote rule; the in-memory ledger alone does
not keep a voting journal.

This is a certified state machine with coordinated proposals. It does not
implement leader replacement or a full Byzantine consensus protocol. An
equivocating or failed proposer can prevent progress even when safety checks
continue to hold. Database rollback, cloned signer state, or restoration of a
stale signing journal can invalidate the honest-vote assumption.

## 6. What survival and restoration mean here

In a two-of-three policy, a single family forgery oracle cannot authorize an
attacker's transaction. Two unaffected signatures still authorize an owner.
However, two compromised families defeat the original threshold; tests retain
this as an expected failure control.

After the first compromised family is retired by authenticated governance, its
signatures no longer count. The two surviving families are both required.
Owners can rotate to fresh keys in those two remaining families, proving
possession and retiring obsolete account key material.

This restores the requirement to forge **two currently counted families** to
steal. It does not invent a third independent family. The tradeoff is explicit:
the remaining two-of-two policy has no tolerance for losing either usable key.
With `survivors-v1`, a second retirement is rejected because only one family would remain. Under an older genesis profile, the same change can halt authorization once the threshold becomes unavailable.

A custom three-of-three policy is an even stricter availability choice: it
cannot authorize after any one of its families is retired. Retiring a family
does not grant an exception to that owner's or validator's chosen threshold.

## 7. Threat model and limits

The first experiment assumes a correctly pinned genesis, uncompromised
surviving keys and implementations, sound hash commitments, and the stated
validator fault bound. The signature-family oracle models the ability to forge
signatures in that family. It does not model an arbitrary break of the hash
functions, a memory corruption exploit, or a compromised operating system.

The implementation does not recover ownership once an attacker can satisfy the
active policy. It does not migrate existing Bitcoin or Ethereum assets, supply
independent cryptographic review, guarantee liveness during partitions, or
defend against an unbounded adversary. All generated local development keys
share a host and are therefore not independently protected custody domains.

The evidence consists of executable tests and reproducible experiments.
Passing them is evidence for those cases, not a formal proof of cryptographic
security or a production audit. The AI research path must remain outside the
authority to sign transactions, approve governance or modify a running node.

### Bootstrap and historical authority

Retirement protects authorization at the current trusted state. It cannot make
old signatures unforgeable after their underlying families are broken later.
If enough historically accepted families eventually fail, an attacker may be
able to construct an alternate history that appears valid to a fresh verifier
starting only from genesis, even though the live network migrated in time.

An independently trusted recent checkpoint or already trusted durable head is
therefore necessary to reject such long-range histories. A checkpoint copied
from the same untrusted archive provides no independent trust. An expected
chain identifier pins genesis, while an expected recent block commitment also
pins the selected history. Existing nodes must retain their monotonic state
and voting journal; restored or cloned old signer state is unsafe.

## Primary references

- [NIST FIPS 204: ML-DSA](https://csrc.nist.gov/pubs/fips/204/final)
- [NIST FIPS 205: SLH-DSA](https://csrc.nist.gov/pubs/fips/205/final)
- [OpenSSL 3.5 pkeyutl](https://docs.openssl.org/3.5/man1/openssl-pkeyutl/)
- [OpenSSL ML-DSA signatures](https://docs.openssl.org/3.5/man7/EVP_SIGNATURE-ML-DSA/)
- [OpenSSL SLH-DSA keys](https://docs.openssl.org/3.5/man7/EVP_PKEY-SLH-DSA/)
