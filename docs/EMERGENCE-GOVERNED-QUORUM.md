# Governed timeout and phase bounds

This independent check assesses the valueless governed live peer on the implementation at `94ff2ec31a16cc9af5d733616aac167d6a5d1f5b`. The results concern the necessary honest-intersection condition and the wire bounds of locally generated evidence. They leave a complete cross-round and operational qualification open.

## Authorization and locks

The certified parent binds chain identity, height, parent commitment, epoch and the roster commitment. The roster commitment covers validator policies, retired families and admitted reserves. Proposal and phase signatures bind the candidate commitment to that anchor. Phase and native application approvals require the candidate's exact two-family route and the parent roster. A changed parent or parent roster produces a different signed anchor. A separate domain separates phase signatures from timeout and leader packets. [Round messages](../qualification/distributed_peer.py) · [Route and roster derivation](../qualification/unified_rules.py)

Timeouts are parent- and round-specific pacemaker messages. A governed peer accepts any prepared pair eligible at that parent for each timeout signer. A timeout certificate counts distinct roster seats after route choice. It can therefore contain two seats on one route and one on another in a four-validator network, or three plus two in a seven-validator network. Finality still requires a quorum for the selected candidate's exact phase route. [Seal verifier](../qualification/chained_peer.py)

| Check | Four validators, quorum three | Seven validators, quorum five |
| --- | ---: | ---: |
| Minimum same-parent quorum intersection | 2 | 3 |
| Maximum route-union capture with a guaranteed honest intersection | 1 | 2 |
| Capture assignments where both individual routes pass but the union fails | 12 of 256 | 630 of 16,384 |
| Minimum adjacent-roster quorum overlap after one seat replacement | 1 | 2 |
| Conservative maximum local durable seal | 1,321,411 bytes | 1,918,059 bytes |

For routes A and B, every intersecting seat can be effectively dishonest if its credentials can be impersonated on either route. The bound is therefore `|captured_A ∪ captured_B| < 2q − n`. A timeout-only quorum can be fabricated in the abstract model if the union across all eligible timeout routes reaches `q`. These conditions count effective seat capture and require both components of an exact route. A common family failure alone supplies no second component.

SQLite gives each validator one phase vote per round, with a journal bound to the certified parent and identity. A monotonic round position and the latest durable precommit lock constrain later votes. Precommit requires a matching current-round prevote proof. A conflicting later prevote needs a preceding proof at least as recent as the lock. A cross-round proof must establish that the earliest conflicting prevote quorum cannot also satisfy those rules under the declared effective seat budget. The model assumes one durable signer per identity, retained journal state, correct independent proof validation, and unbroken domain commitments. Production anti-rollback and independent keys are separate evidence. [Durable signer](../qualification/round_transcript.py)

A seat change is certified by the pre-block roster and activates the fresh identity and possession policy at the child parent. The old and new quorum intersection can fall to the tolerated fault count. The certified transition and authenticated parent enforce continuity across the replacement. Mixed ordinary and governed peers share the parent anchor. Their local admission and timeout eligibility differ, so a homogeneous governed cohort is the scope of the live migration result. [Ledger transitions](../cryptogenesis/ledger.py) · [Live peer](../qualification/live_admission.py)

## Evidence and restart

The wire calculation uses the two largest enrolled signature encodings and the full 192 KiB migration-intent allowance. It includes the duplicated selected body, optional prior prevote, both current phase proofs, the native certificate and each earlier timeout quorum. Locally emitted quorums contain exactly `q` signatures. The seven-seat structural upper bound allowing all roster signatures in the four proof slots is 2,156,426 bytes. Receivers enforce the 2 MiB canonical wire limit. The bound characterizes the local producer and does not guarantee that every composition of additional signatures fits.

Prior timeout proofs are part of the evidence required to publish a later certified seal. Restart liveness needs the validated timeout packets alongside the saved round position. A legacy journal containing only the round is usable when the prior evidence can be reacquired. The finite checker does not model network delivery, round exhaustion, phase lock recovery under partitions, or disk rollback.

```sh
python -m qualification.governed_quorum_bound --output runs/governed-quorum-bound.json
```

The [checked record](../evidence/emergence-governed-quorum-bound.json) enumerates the signer-overlap cases and records the wire calculations, including the bound for relaying retained timeout packets over the existing message endpoint.
