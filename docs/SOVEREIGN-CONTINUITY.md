# SOVEREIGN CONTINUITY ∞ · Authority and economic qualification

The founding and runtime authority checks have different inputs and different validity times.

| Event | Required authority |
| --- | --- |
| Adopt and authorize | The separately enrolled founder signs constitutional adoption and financial activation. The enrolled founding quorum binds the exact package, chain, scope and validity window. |
| Certify and observe founding | The enrolled native validator quorum certifies the first transition. The independent founding witnesses bind its certificate to the original approval while the approval is timely. Retain both the certificate and its independent timing evidence. |
| Restart | Verify the retained founding package at its authenticated historical time. Verify the current checkpoint, roster, authorized release, current credential and exclusive signer journal separately. |
| Govern a change | Certify it under the current authority. Fence the prior signer or obsolete release and verify the successor from a current checkpoint. |
| Lose authority | Preserve certified data and halt the affected authority. Resume only after current quorum, custody and checkpoint evidence can be established. |

After a verified founding, the intended GENESIS CONTROL Ω mode is observation and any legitimately retained functions under the adopted constitution.

The bilingual offline founding review offers two public signing requests once the enrolled authority review verifies. Review the exact terms in the offline application and keep each decision separate in the protected signing procedure. Each file contains the applicable domain-separated transcript, the verified review commitment, and the genesis-pinned authority policy commitment. The financial gate still requires fresh verification of both returned founder signature bundles and the enrolled quorum.

## Prepare the commissioning receipt

Run `python -m qualification.commissioning_handoff prepare --help` for the public inputs. Bring the independently pinned chain identity, source and topology, the four founding files, the complete version-two approval, and the first certified native seal. The command verifies those inputs against the current UTC time and writes the exact public commissioning statement and its Base64-encoded signing transcript.

Each enrolled authority independently inspects the same founding inputs and observes the first certificate during the approval window. Its protected signer signs the decoded transcript with the required enrolled algorithms. Each authority returns one JSON fragment containing `authority` and `signatures`. The signatures map uses the native algorithm names and encoded detached signatures. Keep signing keys in their existing custody systems.

Run `python -m qualification.commissioning_handoff assemble --help` with the same public founding inputs, the retained `--request`, and a `--fragment` argument for each distinct authority. The command reproduces the transcript, verifies the enrolled quorum, and writes the receipt expected by the operator's `--commissioning-receipt` option. A verified receipt can be assembled from retained attestations after expiry. Its signatures must attest the original observation during the valid approval window.

The operator independently verifies the current witnessed checkpoint, retained certified history, exclusive custody and current roster before resuming. The receipt alone gives no authority to start a peer.

## Executable bounded specification

### Observe a commissioned founding

Capture an independent opening witness bundle for the first native certificate while the founding approval remains valid. The verifier binds its signed timestamp, chain, height, block and state root to the exact first certificate and checks that the current checkpoint comes after that opening observation. Both policy pins must come from authenticated independent channels. Each witness quorum relies on its own reviewed clock and custody procedure. After expiry, the original signatures are verified at the witnessed historical time while the current checkpoint is verified at the current time. The SOV peer requires `--opening-checkpoint`, `--opening-witness-policy` and `--opening-witness-pin` on continuing startup.

To update GENESIS CONTROL Ω, regenerate the offline review with `--admission`, `--observation`, `--opening-witness-pin` and `--current-witness-pin`. Use `--minimum-observation-height` with your independently retained checkpoint floor. The observation directory contains `commissioning-receipt.json`, `opening-witness-policy.json`, `opening-checkpoint.json`, `current-witness-policy.json`, `current-checkpoint.json` and the native `seals/` from genesis. A valid package automatically produces bilingual read-only observation pages with the certified checkpoint. The founder signing downloads remain available in the verified pre-founding review.

### Verify a governed successor

Run `python -m qualification.operational_succession --help` to verify a governor-approved release and topology offline. Use the same financial admission and public observation directories as GENESIS CONTROL. Provide the genesis file and its independently retained chain ID, the opening and current witness policy pins, and the retained predecessor and successor commitments. Pass the governor-signed successor JSON, the exact proposed release manifest and topology, and your previously retained observation anchor through `--previous-checkpoint` when one is available.

The command checks the currently certified governor keys after rotations. The proposed topology must cover the certified current validator roster and include an observer leaf. On success, standard output contains one `sovereign.operational-successor-readback.v1` JSON receipt. The readback is review evidence. The native peer continues to use the existing active-deployment trust path pending qualification of successor transport, witness policy and hardware fencing.

### Validator arithmetic from one to one trillion

Run `python -m qualification.validator_bounds` for closed-form equal-weight quorum, minimum intersection and directed full-mesh exchange counts. The flat bound is one directed exchange per peer pair per phase. It excludes protocol retransmissions and supplies no performance measurement. The current native genesis uses four or seven validators. The expandable valueless profile is bounded at thirteen. A deployable architecture for a larger eligible population needs reviewed committee eligibility, selection and reconfiguration rules, independently verified fault domains and authenticated history continuity.

Run from the exact repository source with its supported Python.

```sh
python -m qualification.founding_authority_model
```

The checker explores two proposals for the first certificate, four clock states, both founder and founding-witness availability states, a changing consensus quorum, two successive roster identities and two release versions. It checks every resulting transition and records executable reachability traces. Clock value 2 is the exclusive founding approval expiry. A crash or expiry preserves the pending native certificate and any witnessed founding. The model tests combined loss of the founder and founding witnesses after valid completion.

The model assumes exact signatures and certified inputs are authenticated before their abstract events. It assumes a durable single-lineage signer fence, current independently anchored checkpoints, and distinct roles with enough honest participation to obtain the stated quorums. The clock models an authenticated witness order. A local wall-clock value alone cannot establish a founding observation. The finite clock, two epochs, and one aggregate example payment bound this check. Operational liveness in production still depends on the admitted network and fault assumptions.

| Model operation | Implementation boundary to qualify |
| --- | --- |
| Approve | `cryptogenesis.financial_gate.verify` checks the genesis-pinned v2 role policy, separate decisions, immutable package and approval expiry. |
| Certify and witness | Replay the first native certificate and bind the authenticated timing and founding quorum to its exact approval. Exercise a crash between certification and observation and refuse a conflicting or late first transition. |
| Restart | Use the native startup path, installed native history reader and checkpoint witness verification. Exercise retired identities, obsolete releases, stale retained state, expiry and missing signer journals on the installed peer. |
| Replace or promote | Verify actual governed roster and release transitions, then exercise startup and custody under their successor evidence. |
| Fail over | Observe independent hosts with lower-than-quorum halt, durable recovery, scheduled backups and current membership. |

The executable model covers the described abstraction. The production startup path, witness timing, physical fencing and distribution/release succession need separate integration and independent tests. Key lifecycle phases and release metadata freshness can be assessed against the NIST key-management guidance and TUF specification. [NIST key management](https://csrc.nist.gov/projects/key-management) · [TUF specification](https://theupdateframework.github.io/specification/latest/)

The [dependency and authority graph](sovereign-continuity-dependencies.json) records which roles control each function, dependencies between them, failure behavior, replacement authority and the evidence to collect. Actual enrolled operators and independently authenticated replacement receipts belong in the founding acceptance registry.

## Security budget stress scenarios

```sh
python -m qualification.security_budget scenario.json
python -m unittest -v tests.test_security_budget
```

Use schema `sovereign.security-budget.v1`, a name in `scenario`, the starting security reserve in `opening_reserve_atoms`, and ordered `intervals`. Include `evidence_refs` identifying the fee reconciliation, operating cost and reserve authorization assumptions. The evaluator retains those references for reviewer verification. It never requests signing material.

Each interval has an `interval` identifier and `operators`. Each operator supplies `operator`, `fee_credit_atoms`, `routine_cost_atoms`, `recovery_cost_atoms` and `reserve_limit_atoms`. Amounts are nonnegative decimal strings in SOV atoms. Fee credits are the amount actually directed to that operator in the scenario, after allocation and rounding. Costs and authorized disbursement limits come from the admitted deployment or explicitly defined stress inputs. No market appreciation or automatic transfer of one operator's fee surplus is assumed.

The result reports the shortfall even when fees are concentrated at a different operator, maximum permitted draw, minimum remaining uncovered cost and reserve depletion. Where the reserve cannot cover every claim, the per-operator range shows possible support at maximum draw without selecting an allocation order. The reserve is a declining balance across intervals. Apply the same calculation to low demand, high demand, concentrated fees, cost shocks and combined failures using reviewed data. The disposable tests validate the arithmetic and identify shortfall. They supply no production cost, fee or reserve-authorization evidence.

## Transfer keyless TEST verification between operators

The [governed operational task interface](SOVEREIGN-OPERATIONAL-TASKS.md) retains signed assignment, heartbeat and completion across process and journal recovery. Enrolled workers verify an exact native TEST checkpoint in an alternate-peer proof archive. The task journal and worker keys are separate from validator state and signing custody. The interface is a follow-on TEST capability.

## Replace coordination and discovery origins

The [quorum-certified control journal](SOVEREIGN-OPERATIONAL-CONTROL.md) carries a scoped TEST obligation, its assignments and discovered service locations across coordinator epochs. A separately enrolled observer can recover through another verified route while retaining its original topology and native checkpoint pins.
