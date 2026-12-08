# Shared native TEST monetary supply

The opt-in federation genesis binds each domain to an indexed leaf of one Merkle sum tree. The leaf commits to the domain’s genesis, its initial allocation, and its fixed validator roster. Each validator stores its own genesis and membership witness. A foreign receipt carries its domain witness, public roster, and native application certificate. Domain identity commits to the shared allocation root and the authenticated leaf.

| Native transition | Authorization | Effect |
|---|---|---|
| Reserve | Source account authorizes one or more indexed outputs | Atomically removes the total from the source’s circulating balance |
| Claim | Named destination account authorizes the claim with a certified source reservation | Credits the destination exactly once |
| Cancel | Named destination account authorizes cancellation with the same certified reservation | Records a durable, mutually exclusive cancellation decision |
| Settle | Source owner confirms a certified destination claim | Closes source tracking |
| Refund | Source owner presents a certified destination cancellation | Returns the exact reserved amount once |

A registered destination account may cancel a reservation addressed to an unallocated account. The signed output vector uses canonical bytes to fit the existing JSON depth limit when carried in successive native receipts. Every domain closes claims and cancellations with the same entitlement identifier, derived from the signed reservation and output index. Source closure uses a certified decision from the exact destination. If a destination loses quorum or becomes unavailable, the reservation stays locked until that destination can certify a decision.

Each domain enforces its own circulating balance as the sum of spendable accounts and native application escrow. It updates circulation through reserve, claim, and refund. The keyless auditor independently derives local circulation from the certified entitlement records. It requires matching source reservations for destination decisions, checks source closures against their required decisions, and reconciles a causal cut across the pinned domains.

The SDK and authenticated checkpoint reader validate each domain's local custody against its allocation and entitlement records. Global reconciliation uses a causally consistent set of verified domain histories.

```text
spendable balances + application escrow + unclaimed and unrefunded reservations
  = genesis supply committed by the registry
```

The fixed TEST profile uses four validators per committee and requires three dual-family signatures on an application certificate. Two quorums intersect in at least two validators. Safety assumes at most one Byzantine role per committee, honest validation and durable signing locks for the remaining roles, a trusted initial registry pin, and the native cryptographic assumptions. Domain transport can delay or duplicate delivery. Safety depends on validation of the certificates and durable terminal decisions. Liveness depends on the relevant committees recovering quorum and the proofs remaining available.

## Run and verify

Use Python 3.12, the pinned Wasmtime dependency and OpenSSL 3.5 or newer. Run from a clean source checkout. Use a fresh output directory on a disk with room for temporary peer stores and the public archive.

```sh
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/absolute/libcrypto.so.3
python -B -m qualification.native_federation_campaign run /absolute/fresh-output \
  --domains 3 --libcrypto "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO"
python -B -m qualification.native_federation_campaign replay /absolute/fresh-output \
  --pin '<independently retained public_pin>' --libcrypto "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO"
```

Use `--separate-reservations` for the matched single-output control. Use `--fixed-poll` to hold the 40 ms polling interval across the campaign. With adaptive polling enabled, active rounds keep that cadence. Idle workers poll at 160 ms by default. Use `--idle-poll-ms` to measure a different idle interval. The observer retries incomplete proof reads within the existing collection deadline and records the number of retries. The campaign runs real mTLS-connected native workers, pauses destination quorum, migrates and settles the TEST allocations, and runs funded Jobs on each committee. It exercises failed authorizations through native intake. The standalone replay opens only public histories and new keyless stores.

The campaign uses disposable fixtures on one host under one administrator. Cross-domain proofs travel through the campaign coordinator and are authenticated by the receiving ledger. The profile has fixed state routing and rosters. Certified topology handoff, independently administered live deployment, and paged entitlement retention require additional qualification.
