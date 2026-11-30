# CRYPTOGENESIS Ω — GENESIS protocol and threat model

**English** · [Français](PROTOCOL.fr.md)

GENESIS is an independent, valueless testnet with a fixed validator set and a fixed proposer. Its experiment asks whether owners and validators can keep their authority when an adversary can sign as any identity in one modeled signature family. It isolates that capability from wider failure of implementations and cryptographic primitives.

## Cryptographic policy

| Algorithm ID | Signature family | Standard |
| --- | --- | --- |
| `ed25519` | Edwards elliptic curve | [RFC 8032](https://www.rfc-editor.org/rfc/rfc8032) |
| `ml-dsa-44` | Module lattice | [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) |
| `slh-dsa-sha2-128s` | Stateless hash based | [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final) |

Separate key pairs are generated for each family and each role. OpenSSL supplies the signature primitives. Ed25519 public-key validation also uses libsodium for canonical point and subgroup checks. The testnet uses ML-DSA-44 and SLH-DSA-SHA2-128s to exercise both families at the smallest standardized signature size for each family. The SHA2 profile avoids sharing ML-DSA's SHAKE dependency, while it shares a SHA-256 dependency with the chain's digest. Parameter selection for production would also require security-level and deployment review. [OpenSSL ML-DSA](https://docs.openssl.org/3.5/man7/EVP_SIGNATURE-ML-DSA/) · [OpenSSL SLH-DSA](https://docs.openssl.org/3.5/man7/EVP_SIGNATURE-SLH-DSA/) · [libsodium point validation](https://doc.libsodium.org/advanced/point-arithmetic#point-validation) · [NIST algorithm prerequisites](https://csrc.nist.gov/Projects/cryptographic-algorithm-validation-program/prerequisites)

Signatures are verified against their declared algorithm, registered key, signing domain and canonical message. The GENESIS JSON profile uses UTF-8, Unicode code-point ordering for object keys and signed integers in the interoperable range ±(2^53 − 1). It rejects duplicate keys and floating-point inputs. It applies no Unicode normalization. Each signed domain prefixes canonical bytes with `CRYPTOGENESIS\0v1\0`, the ASCII domain and a final NUL separator. Canonical JSON hashes use SHA-256. Public keys and signatures use canonical base64, with DER SubjectPublicKeyInfo public keys. Cross-language implementations must reproduce the exact encoded bytes and pass shared vectors.

## Ownership and retirement

Genesis sets the network identifier, validator keys, council keys, initial accounts and total supply. Transactions bind their kind, network identifier, canonical genesis hash and policy epoch. Account operations bind the account and current nonce. Public credentials cannot be reused across registered identities or simultaneously occupy normal and recovery slots. The local testnet generator also gives each genesis a fresh network identifier.

The transaction envelope has `body` and `signatures`. Credential updates also have a `proof` field. The authorization domain is `ledger-authorization/v1`. The proof-of-possession domain is `ledger-credential-possession/v1`. Every body includes `kind`, `network`, `genesis_hash` and `epoch`. Account changes add `account` and `nonce`, with no nonce in `create`. `transfer` adds `to` and `amount`. `create`, `rotate`, `set_recovery` and `recover` add `keys`. `retire` adds `algorithm` and the council's `nonce`.

| Operation | Required authorization | Effect |
| --- | --- | --- |
| `create` | All active families in the enrolled public key set | Creates an account at zero balance. The ID derives from the initial public credentials. Genesis can also assign accounts directly. |
| `transfer` | Two distinct active families for the sender | Moves a positive amount to an existing account and increments the sender nonce. |
| `rotate` | Two active owner families and proof from every active replacement key | Replaces owner credentials while preserving the account ID and balance. |
| `set_recovery` | Two active owner families and proof from every active recovery key | Enrolls a separate recovery key set. |
| `recover` | Two active families in the prepared recovery set and proof from every active replacement key | Replaces ownership credentials, consumes the recovery set and keeps the account ID and balance. |
| `clear_recovery` | Two active owner families | Revokes the prepared recovery set. |
| `retire` | Both surviving council families and the next policy nonce | Retires one family, increases the policy epoch and keeps the authorization threshold at two. |

The account nonce advances with each successful non-creation account operation. Retirement has a separate council nonce. Transfer is the only operation that moves balances. All balances stay nonnegative, and their sum remains the genesis issuance. The test faucet transfers from its genesis allocation.

A retirement block's proposal and votes must use both prospective survivors. Once that block is finalized, subsequent operations and consensus messages use the new epoch. Historical blocks are still checked against the rules for their own heights. Accounts can keep their identifiers and recover or rotate with the surviving keys. If neither the owner slot nor the prepared recovery slot has both surviving keys available, the affected account cannot migrate. No administrator recovery path is provided.

At genesis, two of three families are sufficient. After one retirement, two of two are required. Degraded operation can continue while both survivors remain available. The network cannot retire another family and keep this threshold without qualified replacement support. The current protocol keeps retired families disabled. It has no procedure for admitting an independent fourth family or reconstituting the original redundancy.

## Finality and synchronization

Validators start from trusted genesis, with equal weight and the lexicographically first validator ID as fixed proposer. The implementation permits 4–16 static validators and requires `floor(2n/3) + 1` votes. The shipped four-validator testnet requires three. Each block carries `chain` (canonical genesis hash), `network`, `height`, `parent` (prior block hash), `epoch`, `transaction` and `state_root` (hash of the complete resulting state). The `consensus-proposal/v1` and `consensus-vote/v1` domains bind `chain`, `network`, `height`, `epoch`, `validator` and `block` (the hash of that block). A certificate contains `block`, `proposal` and `votes`, with the exact quorum of validator IDs as vote keys. Honest validators verify the proposal and replay the transaction before signing. A validator persists its selected block for the height before signing and can retry the same selection. A node accepts a block only after verifying the proposer authentication, transaction and quorum certificate under the applicable policy.

For four identities, any two sets of three share at least two members. With at most one Byzantine identity, a common honest member would have to vote for both blocks for conflicting certificates to exist at the same height. Its durable lock excludes that event. Taking the earliest divergent height extends this argument to conflicting histories from the same genesis. At that height each honest participant applies the same previous state and policy. This is a mathematical argument about the stated model. It depends on the implementation enforcing the checks, on unforgeability of the applicable signature threshold, on the hash commitments, and on the preservation of the honest signer's lock state.

The fixed proposer must be online and cooperating. A partition can proceed only where the proposer and enough eligible voters can communicate and share the certified parent. Loss of the proposer, loss of quorum, or incompatible outstanding locks can halt progress. No view change clears locks or transfers proposer authority. A local timeout therefore cannot authorize a conflicting vote, reset, or rollback. Restart a validator with its original durable database and never copy one validator's signing identity onto another database. Storage rollback, key cloning, and concurrent independent signing processes invalidate the non-equivocation assumption.

During catch-up, full-state replay verifies a chain of certificates from the node's accepted starting state. On restart the node checks the persisted identity and genesis digest, replays stored certificates from genesis and checks the pending vote lock against the latest state. A successful replay does not detect storage rollback to an earlier, internally valid state. Keep the original genesis authentic and protect known-good history independently. Replay is meaningful while historical certificate and hash assumptions hold. If sufficient historical credentials later become forgeable, replay from genesis alone may accept an alternative valid-looking history. Production bootstrap requires an independently authenticated recent checkpoint and explicit trust rules for new or long-offline nodes. The testnet does not provide that checkpoint protocol or a light client.

The testnet runs separate validator processes over configured loopback HTTP endpoints. Operators submit signed transactions via `POST /submit` on the fixed proposer. `GET /status` returns the local finalized state, and `GET /blocks?after=N` returns up to eight certificates after height `N`. A transaction's canonical encoding is limited to 64 KiB and a node's HTTP request body to 256 KiB. Transport has no TLS or peer discovery in this local profile. Finality and replay authenticate protocol messages and do not depend on trusting an RPC status response.

## Scope of the survival claim

At most one signature family is forgeable at a time in the modeled period. The adversary lacks valid signatures from the intact families for the exact unauthorized message. Within that model, a one-family capability cannot authorize a transfer, ownership or recovery change, policy change, proposal or vote by itself. The network fault budget separately permits at most one Byzantine validator identity for the safety argument. One corrupted host, signer, or dependency can violate multiple assumptions at once. The local testnet stores its unencrypted demo credentials and databases on the same machine and uses private temporary files during signing. File permissions restrict access under the same OS trust boundary. This setup does not demonstrate operationally independent custody or infrastructure fault domains.

| Failure or condition | Boundary |
| --- | --- |
| One modeled family compromised | A single-family credential cannot satisfy the two-family rule. Retirement and legitimate migration require available survivors. |
| Two active families compromised | Signature thresholds no longer protect the affected identities. |
| One active key unavailable after retirement | Authorization for the affected slot is unavailable. Recovery requires its own available pair. |
| Two or more Byzantine validator identities | The four-validator quorum-intersection safety argument no longer applies. |
| Shared implementation, random generator, host, or custody failure | A common failure may invalidate several families or identities at once. |
| Systemic SHA-256 failure | The fault can also affect ledger and consensus commitments. Retiring SLH-DSA does not migrate the chain's digest. |
| Historical credential exposure | Full replay has no independent checkpoint to disambiguate valid-looking alternative histories. |

The experiment represents a one-family capability using test-only credentials on isolated instances. It checks authorization and policy behavior with real signing and verification. It does not perform cryptanalysis or establish an arbitrary-adversary guarantee. It supports a distinct-family signature policy with shared OpenSSL, OS randomness, software and host dependencies. Assess those dependencies separately from the mathematical differences between the algorithms. `make verify` authenticates the public finalized histories. Re-run `make catastrophe` to reproduce the rejection and follower catch-up observations. [NIST algorithm prerequisites](https://csrc.nist.gov/Projects/cryptographic-algorithm-validation-program/prerequisites)

## Comparison with a mature consensus engine

CometBFT provides a mature round-based replication baseline. An ABCI application can enforce diverse transaction credentials, while the underlying native consensus signatures retain their own verification rules. A deliberate integration could use a hybrid vote extension, as ABCI can reject precommits with invalid extensions, but it would still need to establish the joint security of proposals, prevotes, commits, catch-up and light-client verification. A native integration should carry the same authorization policy through these paths and demonstrate migration and recovery under the combined fault model. The GENESIS testnet directly exercises multi-family authorization in its limited proposal and finality path. It gives up leader failover, dynamic validator membership and mature networking to keep that path small and reviewable. [CometBFT ABCI methods](https://docs.cosmos.network/cometbft/latest/spec/abci/Methods) · [CometBFT light-client verification](https://docs.cosmos.network/cometbft/latest/spec/light-client/verification)
