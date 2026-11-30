# Independent security review of SOVEREIGN

**Release decision.** This package supports review and valueless testnet exercises. A financial launch requires independent cryptographic, consensus and custody review, closure of release-blocking findings, and the network owner's authorization. No external auditor has signed this package.

## Establish the review object

Record the PR head independently. Fetch that exact object, record its full SHA and compare it with the release artifact's source commit, the CI workflow checkout and the source SBOM. Record CI run IDs and artifact digests. Download the public archives, checkpoints, source lock, image and qualification logs. Obtain witness-policy and checkpoint pins from an independent custodian for any external bootstrap claim. A pin packaged with a rehearsal is sufficient to reproduce that rehearsal's recorded values.

```sh
git fetch origin refs/pull/2/head
git checkout --detach FETCH_HEAD
git rev-parse HEAD
make bootstrap
make test
make adversarial
make catastrophe
make regeneration
make quantum-catastrophe
make consensus-qualification
make custody-qualification
```

Use new data directories for repeat runs and declare any skips. Retain the exact failing input, command, stage and public error record. Re-run the decisive test on the repair commit. Protect private key and backup material separately. Follow the [release procedures](REGENESIS.md), [witness instructions](HISTORY.md) and [candidate laboratory instructions](SOVEREIGN-PQ.md) for their input and platform dependencies.

## Evidence and decisions by discipline

| Independent reviewer | Evidence to inspect | Decision needed for production |
| --- | --- | --- |
| Applied and post-quantum cryptographer | NIST submission hashes and 100 KAT records per build, native cross-verification, family dependencies, candidate licensing, design and implementation lineage. Inspect fixed algorithm registries and genesis admission rules. | Establish whether any reserve has adequate independent assumptions, third-party implementation evidence, side-channel and resource analysis for the selected profiles. Demonstrate authenticated enrollment in the actual chain only after qualification. |
| Protocol and formal-methods reviewer | Replay both quantum archives and the earlier GENESIS and REGENESIS archives under original rules. Examine all policy versions, funding, recovery consumption, credentials and non-equivocation. Run the role matrix below. | Validate invariants for heterogeneous thresholds and joint faults, including interrupted migration. Distinguish authorized key rotation from validator-set replacement. State exactly which safety and liveness propositions hold. |
| Distributed-systems and infrastructure reviewer | Signed runner registrations and boot identifiers, individual native votes, replayed checkpoint receipts, 4/7 quorum runs, durable pending proposals, standby recovery and pinned SSH records. | Establish independent operational and failure domains, peer bootstrapping, native multi-family round progression and membership changes, genuine partitions, safe resumption and separately qualified transport. Witness hosted-runner administration and relay are shared dependencies. |
| Witness and custody specialists | Checkpoint renewal transcript, predecessor binding, enabled witness thresholds, clock and fork assumptions, offline restore, lost-device drills, rollback resistance, separation of signer roles, wallet and OCI receipts. | Validate independent witness custody and pin distribution, protected key storage and anti-rollback hardware where claimed. Perform off-site disaster exercises and role-specific governance approval with actual operators. Current ledger governance approvals and finality use the same validator credential policy. |
| Research and supply-chain reviewer | Verify upstream file and binary pins, observe cold and successor decisions, include first-mission cost, compare a conventional persistent memo, exercise dependency drift, inspect source input and output boundaries. Rebuild source, wheel and image. | Establish deterministic release provenance in independent build environments and containment of research services under separate OS identities. Confirm code and dependent changes invalidate retained approvals and that research data has no production signing path. |

An independent reviewer should record their authoring conflicts, software/tool versions, examined commit and scope, assumptions, severity and impact, evidence, corrective commit, retest result and disposition for each finding. The network owner records the final launch decision. A new commit or a change to external parameters can require a focused re-review.

## Reproduce role-specific bounds

```sh
python -m cryptogenesis.portfolio_dependencies \
  --archive runs/quantum-catastrophe/hash-based/ledger.jsonl \
  --height 1 --height 9 --height 11 --account alice \
  --output runs/portfolio-dependencies.json
python -m unittest tests.test_portfolio_dependencies -v
```

The analyzer replays the archive and reads enrolled account, optional recovery and individual validator policies at each selected height. Use `--expected-tip` from a separately trusted source for a pinned terminal commitment. The 19 scenarios distinguish captured credentials, unavailability, shared entropy, verifier integrity, co-located spending keys, partitions and Byzantine identities. Physical groupings are explicit assumptions. The report compares the enforced rule with two hypothetical rules under the same inputs. One counts both Shor-vulnerable classical families as one assumption group. The other requires both enrolled post-quantum families and preserves any higher threshold.

| Counterexample or limit | Consequence |
| --- | --- |
| A funded owner enrolls only Ed25519 and ML-DSA, or requires three of three. | Surviving ML-DSA and SLH-DSA across the network do not imply this owner has two trusted spend credentials or meets a three-signature policy. A prepared recovery policy can alter the outcome. |
| Both Shor-class and lattice signing capability are captured while RSA and ML-DSA participate in a two-of-three rule. | A signing threshold can be captured. After both classical families retire, the same capabilities yield one eligible PQ family and the honest side also has just one. The second event can cause a safe halt only under the surviving assumptions. |
| Two quorums have no necessarily honest intersection above the modeled Byzantine budget. | Failure of the quorum-intersection guarantee precedes adversary control of an entire certificate quorum. A partition can prevent progress even while intersection safety holds. |
| A shared entropy source exposes every enrolled key, or a common verifier ceases validating signatures correctly. | Algorithm diversity alone cannot preserve ownership. Independent implementation, generation and custody assumptions require evidence. |
| A client starts from a replacement archive and a corresponding replacement witness pin obtained through the same untrusted channel. | Internally correct replay and matching hashes provide no independent bootstrap provenance. An already trusted external pin or protected prior state is necessary. |
| A witness authority uses two of three identities. | Two qualifying sets may intersect only in a dishonest witness. Global non-equivocation requires an honest intersection, independently validated finality, or an explicitly stronger operational premise. The cross-runner ceremony uses unanimous approval by its three witnesses. |
| Publication artifacts, CI keys or the repository administrator share one administrative domain. | Independent guest processes and fresh keys demonstrate process and VM separation. Independent ownership, provider, geographic or disaster recovery claims require separate evidence. |

These matrices and tests describe bounded behavior. The reviewer must separately examine every proposed governance transition, proof of possession, previous anchor and admissible proposal. Availability numbers assume delivery and compatible locks. Genuine post-quantum redundancy restoration and autonomous Byzantine liveness remain explicit qualification gates.

The cryptographic candidate source and published program status are available from [NIST IR 8610](https://csrc.nist.gov/pubs/ir/8610/final) and [NIST's round-three submissions](https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures).
