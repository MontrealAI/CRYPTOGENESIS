# Independent security review of SOVEREIGN

**Release decision.** This package supports review and valueless testnet exercises. A financial launch requires independent cryptographic, consensus and custody review, closure of release-blocking findings, and the network owner's authorization. No external auditor has signed this package.

## Establish the review object

Obtain the exact release commit through a separately trusted source. Fetch the public tag and compare the resolved commit with that pin, the hosted workflow checkout, the release provenance and the source SBOM. Record CI run IDs and artifact digests. Download the public archives, checkpoints, source lock, image and qualification logs. Obtain witness-policy and checkpoint pins from an independent custodian for any external bootstrap claim. A pin packaged with a rehearsal is sufficient to reproduce that rehearsal's recorded values.

```sh
TAG=sovereign-testnet-v0.1.0-rc.1
git fetch origin "refs/tags/$TAG:refs/tags/$TAG"
test "$(git rev-list -n 1 "$TAG")" = "${EXPECTED_SOURCE:?supply the independently retained full commit}"
git checkout --detach "$EXPECTED_SOURCE"
make bootstrap
make test
make adversarial
make catastrophe
make regeneration
make quantum-catastrophe
make consensus-qualification
make custody-qualification
```

Use new data directories for repeat runs and declare any skips. Retain the exact failing input, command, stage and public error record. Re-run the decisive test on the repair commit. Protect private key and backup material separately. Follow the [SOVEREIGN release procedures](SOVEREIGN.md), [witness instructions](HISTORY.md) and [candidate laboratory instructions](SOVEREIGN-PQ.md) for their input and platform dependencies.

## Evidence and decisions by discipline

| Independent reviewer | Evidence to inspect | Decision needed for production |
| --- | --- | --- |
| Applied and post-quantum cryptographer | NIST submission hashes, 100 KAT records per FAEST/SDitH build and per SQIsign build, native cross-verification, family dependencies, candidate licensing, design and implementation lineage. Inspect fixed algorithm registries and genesis admission rules. | Establish whether any reserve has adequate independent assumptions, third-party implementation evidence, side-channel and resource analysis for the selected profiles. Demonstrate authenticated enrollment in the actual chain only after qualification. |
| Protocol and formal-methods reviewer | Replay both quantum archives and the earlier GENESIS and REGENESIS archives under original rules. Examine all policy versions, funding, recovery consumption, credentials and non-equivocation. Run the role matrix below. | Validate invariants for heterogeneous thresholds and joint faults, including interrupted migration. Verify the opted-in fixed-cardinality replacement and its incumbent-to-successor certificate boundary, entrant possession, retired signer exclusion, peer reinstallation and unchanged legacy histories. State exactly which safety and liveness propositions hold. |
| Distributed-systems and infrastructure reviewer | Signed runner registrations, reported x86-64/ARM64 guest identifiers, native votes, checkpoint receipts, 4/7 quorum runs, durable locks, standby recovery, actual CometBFT precommits, orderer cursor and independent native certificates. | Establish independent operational and failure domains, peer bootstrapping, native multi-family round progression and membership changes, genuine partitions, safe resumption and separately qualified transport. Hosted-runner administration and the artifact relay are shared dependencies. CometBFT rounds apply to its separately pinned finite stream; inspect the single-family orderer votes and classical peer authentication independently. |
| Witness and custody specialists | Checkpoint renewal transcript, predecessor binding, enabled witness thresholds, clock and fork assumptions, offline restore, lost-device drills, rollback resistance, role separation, the SoftHSM RSA token’s attributes, wallet and OCI receipts. | Validate independent witness custody and pin distribution. Require actual hardware-backed evidence on the claimed device and family, including generation, mechanism restriction, attestation, recovery and failover. Perform off-site disaster exercises and role-specific governance approval with actual operators. Current ledger governance approvals and finality use the same validator credential policy. |
| Research and supply-chain reviewer | Verify upstream file and binary pins, observe cold and successor decisions, include first-mission cost, compare a conventional persistent memo, exercise dependency drift, inspect source input and output boundaries. Rebuild source, wheel and image. | Establish deterministic release provenance in independent build environments and containment of research services under separate OS identities. Confirm code and dependency changes invalidate retained approvals and that research data has no production signing path. Independently reproduce the Linux validator executable and compare the OCI archive bytes, package inventory, SBOM and runtime checks. |

An independent reviewer should record their authoring conflicts, software/tool versions, examined commit and scope, assumptions, severity and impact, evidence, corrective commit, retest result and disposition for each finding. The network owner records the final launch decision. A new commit or a change to external parameters can require a focused re-review.

## Examine the new release evidence

* **Membership.** Reproduce both PQ-only seat replacements with `python -m cryptogenesis.membership_qualification --directory runs/audit-membership`. Check the old-set certificate at the transition and the new-set certificate on the very next block. Run the live process tests, interrupt the joining host, restart the retiring host without its keys, and confirm that balances and the incoming identity agree with independently pinned archive replay. [Protocol](VALIDATOR-REPLACEMENT.md) · [Node procedure](VALIDATOR-MEMBERSHIP.md)
* **Sequencing.** Inspect the pinned CometBFT binary provenance and rebuild both network sizes. Match the independently pinned admission manifest to proof bytes, examine the nonzero round after proposer loss, test replay from a fresh relay, and compare the orderer cursor with the native archive. Quorum intersection assumptions apply separately to the two networks. [CometBFT qualification](SOVEREIGN-COMET-ORDERER.md)
* **Custody.** Run `python -m unittest tests.test_pkcs11 -v` against the disposable SoftHSM provider. Verify that the RSA token contribution needs the remaining enrolled family. Check whether deployed policy actually separates governance and validator custody and restricts requests through the underlying token interface. [Token evidence](PKCS11-CUSTODY.md)
* **Candidate cryptography.** Regenerate submitted FAEST, SDitH and SQIsign vectors. SQIsign's portable-64, portable-32-radix and Broadwell paths share higher-level code. Compare exact encodings, changed and truncated inputs, interoperability, signing variability, resource limits, licenses and independent expert findings. [FAEST and SDitH](SOVEREIGN-PQ.md) · [SQIsign](SOVEREIGN-SQISIGN.md)
* **Common-cloud and original archive checks.** Compare the four- and seven-validator cohort artifacts with the recorded revision and their separately retained public pins. Verify distinct guest reports, withheld-voter installation and the witnessed terminal state. Run `python -m cryptogenesis.historical_compat` against the checked-in original archives. A cloud VM's boot ID does not establish physical location, provider diversity or independent administration. [Release gate register](SOVEREIGN-GATES.md)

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

Review the dual use of each incumbent validator policy for domain-separated governance approvals and consensus votes. Production custody needs independently administered authorities and a qualified role-specific rotation procedure. [Custody boundary](SOVEREIGN-CUSTODY.md)

These matrices and tests describe bounded behavior. The reviewer must separately examine every proposed governance transition, proof of possession, previous anchor and admissible proposal. Availability numbers assume delivery and compatible locks. Genuine post-quantum redundancy restoration and autonomous Byzantine liveness remain explicit qualification gates.

The cryptographic candidate source and published program status are available from [NIST IR 8610](https://csrc.nist.gov/pubs/ir/8610/final) and [NIST's round-three submissions](https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures).

## Interrupted qualification evidence

At revision `9ad82e521587a929396c5ad4148b1e81ad06aa1c`, the hosted relay advertised a vote artifact before all consumers could download its bytes. The proposal workflow stopped when the expected vote was absent. A coordinator regression tried to load its endpoint manifest before rejecting a witness checkpoint from a different genesis. The fixture intentionally omits endpoints so an accidental network dependency is observable. These observations remain part of the release history. Final qualification requires the complete ceremony and the original recovery test to pass at the candidate revision. [Cross-host run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46524103286) · [Recovery test run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46524103463)

The candidate at `c1850eb9d1e681433aaff736d14007ca9a8caf78` passed its complete unit suite and both hosted cohorts. Its standalone SSH qualification command then timed out starting validator workers. Python’s spawn method imported the command module in the worker, which started a second test runner. The revised entry point runs the suite only in its main process. The dedicated test job preserves both full discovery and strict SSH qualification logs in `cryptogenesis-test-evidence`. [Standalone failure log](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46525851998/job/142226559391)
