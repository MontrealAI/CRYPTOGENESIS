# PROOF OF FRONTIER CAPTURE Ω

[Français](PROOF-OF-FRONTIER-CAPTURE-FR.md)

**WHAT FRONTIER WILL YOU CAPTURE TODAY?**

Start with an outcome that would help someone. Identify what has changed, the best available alternative, and an observation that would let another party decide whether you succeeded. A sponsor can commit funds against one such outcome before work begins. SOVEREIGN Ω records the agreed terms, signed decisions and settlement. FRONTIER Ω helps discover the opportunity and retain what works.

## Choose a role

| Role | First action | Evidence to retain |
| --- | --- | --- |
| Participant or research team | Choose an opportunity with a measurable result. Record your contribution, collaborators, requested rights and exact evidence requirements. | Opportunity revision, prospective criteria, source and implementation digests, full results and failures. |
| Sponsor | Enroll distinct worker, reviewer and arbiter accounts. Fix the outcome, baseline, amount, rights, deadline and acceptable evidence before funding. | Signed funding transaction, checkpoint, Job identifier, agreements and review budget. |
| Reviewer | Confirm your account, qualifications, conflicts, evidentiary access and the exact scope assigned to you. Replay the result or document why the evidence falls short. | Accepted and adverse controls, tools and input digests, reasoned signed verdict and measured review costs. |
| Asset owner | Check the authority and agreements for registration, operation, disclosure and licensing. | Native asset proof, verified ownership and operation records, applicable legal agreements and licence terms. |
| Verifier or operator | Obtain reviewed source and a trusted checkpoint independently of the supplied evidence archive. Replay the authenticated history and compare the pinned result. | Verified software, separate chain and checkpoint pins, replay receipts, failures and relevant cost or recovery records. |

An opportunity can be valuable before anyone offers compensation. An entitlement arises from the exact authorized and funded obligation. Expect distinct evidence for accepting an output, releasing escrow, establishing lawful rights and demonstrating external value.

## Commit to a measurable result

| Reward | What it recognizes | Evidence to agree prospectively |
| --- | --- | --- |
| **FC-D** · Discovery | An actionable opportunity with a beneficiary and credible enabling conditions. | An observed change, meaningful outcome, alternatives, prerequisites and uncertainties. |
| **FC-I** · Invention | A working intervention that meets declared technical criteria. | Reproducible results, a capable baseline, resource use, adverse results and applicable rights. |
| **FC-C** · Capture | Realization of the specified productive outcome. | Independently checked results or delivery, a measured benefit and the evidence required for the declared value category. |
| **FC-S** · Successor | Improvement attributable to a retained capability on later tasks. | A prospective comparison with and without retention, matched resources and information, held-out inputs and complete relevant costs. |

Set the quantity, test population, input access, exclusions and exact acceptance rule before observing the result. A sponsor can include replication, a useful negative result or a superior conventional method in the criteria. Measure whether the work adds useful capacity or evidence. Record compute and review costs as inputs to that decision.

## Fund, review and settle

The v1 laboratory profile uses the existing native Job as the authoritative escrow and payout record. Each reward is one fixed, positive amount of test units for one Job, under an enrolled sponsor, worker, reviewer and arbiter. Commissioning binds the agreement through the Job’s acceptance specification. An agreement revision that maps to the same native entitlement competes for that same Job ID. Successful settlement clears the existing reserve for that Job exactly once. Distinct funded obligations may buy different rights to the same underlying artifact when their agreements allow it.

| Phase | Action and authority | Result |
| --- | --- | --- |
| Discovery, proposal and qualification | Participants and sponsors inspect the question and freeze the prospective agreement. | Off-chain records can carry revisions, alternatives, uncertainties and adverse findings. |
| Commission | Sponsor signs the exact Job ID, terms, participants, amount and deadline. | Native liquid balance funds escrow and the Job opens. |
| Submit | Worker signs the evidence commitment against the commissioned specification. | Job enters `submitted`. Keep the evidence opening available to authorized reviewers. |
| Review | Named reviewer signs a reasoned approval or rejection against the exact committed evidence. | Job enters `approved` or `rejected`. |
| Dispute | Sponsor or worker commits one challenge before expiry, from a permitted phase. | Job enters `disputed`. The named arbiter can issue a fresh evidence-bound verdict. |
| Accept | Sponsor accepts the valid approval and exact specification, evidence and verdict. | Job enters `accepted`. Escrow remains locked until resolution. |
| Settle | An authorized worker or sponsor resolves an accepted Job. | The certified native receipt pays the worker once and escrow reaches zero. |
| Cancel or refund | Worker can cancel an open Job. Worker or sponsor can refund an eligible unresolved Job after expiry. | The sponsor recovers the remaining escrow. The original obligation and its resolution stay recorded. |
| Retain | An authorized holder associates the verified output with its operating rights, interface and predecessor. | Later work can cite the retained capability and supply independently measured successor evidence. |

Use certified block height for native deadlines. Review and acceptance can occur through the expiry height. A challenge must precede it and an expiry refund requires a later height. Accepted work may settle after expiry. Missing or late evidence, signature failure and interrupted operation leave an inspectable state. On retry, replay the latest trusted head and confirm the Job phase. Prepare a new unsigned intent against that head if the transition remains eligible. Inspect the chain ID, selected actor, recipient, amount, native fee, evidence and deadline in the wallet before signing. Keep keys in their original custody.

For this fixed-reward profile the original funded principal is entirely in exactly one of three buckets. It remains locked while unresolved, becomes the worker’s settled payout, or returns to the sponsor on refund. Native fees are charged under their own authorization. Separate review costs, third-party expenses and larger collaborative budgets require their own explicit funding. The native reserve, sponsored contribution pool and Prague procurement rounds retain their enrolled authorization and identity rules. Global exclusivity across funding domains requires additional enforcement and qualification. [Native authored workflows](../sovereign_compute/NATIVE-GUIDE.md) · [Prague procurement](COMMISSION-POOL.md)

## Developer interface and wire format

The bundled JSON Schema uses the root for settled payments, `#refund` for sponsor refunds, and `#outcome` for applications that accept either receipt. Resolve the fragment against `urn:montrealai:sovereign:frontier-capture-certificate:v1` using the bundled schema. After wire validation, call `verify` with the independently selected checkpoint and source, then inspect its `status` before recording a payment or refund.

Use `sovereign_compute.frontier_capture` with a verified native ledger. The `native-jobs-v1` route uses domain-separated SHA-384 and SHA3-384 commitments over the repository’s bounded canonical JSON. Wire identifiers use bounded ASCII and protocol integers. Publish explanatory text in separate files and commit their exact bytes or a reproducible representation. [Codec](../cryptogenesis/codec.py) · [SDK](../sovereign_compute/frontier_capture.py) · [JSON Schema](../qualification/frontier_capture_certificate.schema.json)

| Document | Fields and meaning |
| --- | --- |
| Opportunity identity | `opportunity_id(namespace, name, origin)` binds one stable identity to its original provenance. `revision_id(opportunity, previous, material)` links each new material commitment to its predecessor. Use `null` for the first predecessor. |
| Verification policy | `policy_id` covers schema `sovereign.frontier-capture-policy.v1`, sorted distinct `classes`, `criterion`, `baseline`, `method`, `trust`, `disputes`, and `limits` containing `evidence_bytes` and `verification_cpu_ms`. These fields commit the adopted evidence policy. The evaluating party must enforce the declared measurement and review limits. |
| Rights and disclosure | `rights_id` covers schema `sovereign.frontier-capture-rights.v1`, `mode` (`public` or `controlled`), `attribution`, `licence`, `operations`, `ownership`, `revenue`, and optional `asset` by setting its value to `null` or a commitment. |
| Agreement | Schema `sovereign.frontier-capture-agreement.v1` with `route`, `chain_id`, `source` (exact lowercase 40-hex revision), `opportunity`, `revision`, `policy`, `rights`, `reward_class`, `milestone`, `sponsor`, `worker`, `reviewer`, `arbiter`, `amount`, `expires`, and up to 16 sorted distinct `dependencies`. |
| Evidence | Schema `sovereign.frontier-capture-evidence.v1` with dual commitments in `agreement`, `artifact`, `inputs`, `outputs`, `measurements`, `costs`, `adverse`, `attribution`, and `availability`. Set `retention` to a commitment when applicable. FC-S requires it. Generate the separate salt with `new_salt()` and derive `evidence_id(agreement, evidence, salt)`. |
| Review verdict | Schema `sovereign.frontier-capture-verdict.v1` with `agreement`, `evidence`, `policy` and the reasoned `review` commitment, plus the named native `reviewer` and Boolean `approve`. The arbiter uses the reviewer field when resolving a challenge. |
| Settled certificate | Schema `sovereign.frontier-capture-certificate.v1` with `agreement`, `evidence`, `salt`, `verdict`, `transactions`, `challenge` and the authenticated native Job `proof`. Transaction references identify certified `height` and a lowercase 64-hex `transaction` envelope ID. The undisputed path uses `commission`, `submit`, `review`, `accept` and `settle`. A challenge requires `dispute` before the final review and includes `earlier_review` if certification followed an earlier review. |
| Refund certificate | Schema `sovereign.frontier-capture-refund-certificate.v1` with `agreement`, `proof` and two `transactions` references. `commission` names the funded Job and `resolution` names its expiry refund or worker cancellation. The proof authenticates the returned principal and any prior evidence and verdict commitments. The packet omits the evidence opening and salt. |

`agreement_id` commits all terms. `entitlement_id` binds chain, opportunity, four-class reward type, milestone and sponsor. `job_id` derives the native 64-hex Job ID from the entitlement. Preserve the same milestone identifier when revising the same obligation. Check that the intended Job ID is available before funding. Another native account may try to commission that predictable ID first. A conflicting raw Job can block this route, and its terms or signer will fail certificate verification. A second independently authorized obligation can use different agreed rights and its own durable identity.

`prepare(...)` checks the selected phase and simulates the existing `sovereign.native-compute-proposal.v1` transition. Give the resulting unsigned proposal to the intended native signer. Use `certificate(...)` to assemble a settled packet and `verify(history, trusted_head, trusted_source, packet)` to recompute the evidence, verdict, settled record, ordered signed operations and accounting. The trusted head contains `chain_id`, `height`, `block_id` and `state_root`. The verifier reads the certified prefix to that head. Each finished packet carries the salt and evidence opening, so distribute the packet under the agreement’s disclosure terms. Prefer retaining a public commitment when the full packet is restricted.

The CLI expects a directory with `genesis.json` and `seals/`. A phase that uses an evidence opening takes `--evidence` and `--salt-file`, which contains one JSON string. Review and acceptance also take `--verdict`. A dispute takes `--challenge` with the committed challenge digest. The result of `prepare` is ready for account and fee inspection in the wallet. The result of `verify` separates the funded principal from signed native fees and identifies the fee payer. To confirm the full policy and rights documents, pass both files and compare against their agreed commitments.

```sh
python -m sovereign_compute.frontier_capture prepare "$HISTORY" "$AGREEMENT" commission \
  --head "$TRUSTED_HEAD" > unsigned-proposal.json
python -m sovereign_compute.frontier_capture verify "$HISTORY" "$CERTIFICATE" \
  --head "$TRUSTED_HEAD" --source "$REVIEWED_SHA" --policy "$POLICY" --rights "$RIGHTS"
```

To certify a refund, supply a JSON object with `commission` and `resolution` references. Each reference contains the signed transaction ID and its block height. Use the original agreement's reviewed source revision, including for a refund in a historical release. The verifier reports the sponsor's returned principal and the fees for those two transactions. Costs of intervening submission and review belong to the full campaign accounting. The refund reason describes the native resolution. The verdict commitment can be opened under the original review policy if the scientific result also needs verification.

```sh
python -m sovereign_compute.frontier_capture certify-refund "$HISTORY" "$AGREEMENT" "$REFERENCES" \
  --head "$TRUSTED_HEAD" --source "$REVIEWED_SHA" > refund-certificate.json
python -m sovereign_compute.frontier_capture verify "$HISTORY" refund-certificate.json \
  --head "$TRUSTED_HEAD" --source "$REVIEWED_SHA"
```

## Sponsor-bound Jobs on an enrolled testnet

A prospective sponsor can select `native-jobs-sponsor-bound-v1` in the agreement on a strict valueless network whose genesis enrolled `"sponsor_bound_jobs": "sponsor-bound-jobs-v1"` in `native_compute`. Keep the existing `prepare`, wallet-signing and `verify` commands. The sponsor reviews the exact principal, native fee, worker, reviewers and funded agreement before signing. The returned Job ID begins with `@fc.`. The native ledger derives that ID from the signed sponsor account and the agreement’s 256-bit entitlement slot. The application checks the funded agreement and authenticated record when issuing a payment or refund receipt.

Revisions of one sponsor’s obligation retain its slot. A funded v1 Job from that sponsor also occupies the slot in the new route, including after settlement or refund. A separately authorized sponsor can fund its own agreement for the same artifact. Separate licences from one sponsor need distinct agreed milestones and rights. Cross-pool exclusivity and the legal scope of a licence require separate evidence. Existing histories keep their genesis rules and v1 certificates. Deploying this software grants no in-place capability or financial authority. A live transition requires separately commissioned authorization.

Reproduce the sponsor-bound campaign from the exact successor checkout with `python -m qualification.frontier_capture_campaign certify NEW_DIRECTORY --harness PINNED_FRONTIER_DIRECTORY --sponsor-bound`. Save the resulting checkpoint separately and replay with `verify` and `--head`. The published FRONTIER workbench still produces v1 agreements.

## Verify a capture claim

Bind the opportunity revision, roles, prospective policy, source, resource assumptions and evidence to the same funded agreement. A capture certificate connects that agreement to the signed evidence and the ordered native Job transitions at an independently trusted checkpoint. Keep enough public hashes and permitted artifact bytes to reproduce the check. For protected material, retain a random secret salt and disclose the opening through the agreed channel. Keep restricted data and the salt out of public transactions, work logs and public bundles until disclosure is authorized. Evidence availability depends on the parties who retain it.

| Claim | Establish it with |
| --- | --- |
| Submission and provenance | Exact artifact commitments, a certified submission, and an opening when applicable. |
| Technical verification | Reproducible measurements or proof scoped to the declared acceptance rule and input population. |
| Accepted contribution | The applicable evidence-bound review and sponsor acceptance, including any dispute disposition. |
| Entitlement and payment | Authorized native funding, canonical Job history and a certified settlement or refund. |
| External value | Independently accepted delivery, actual external demand, authenticated receipts and complete attributable costs. |
| Successor benefit | An independently evaluated, prospective retained-capability comparison with the credible conventional route. |

Deterministic computation supports known-answer tests, independent implementations and qualified proofs. Engineering needs matched workloads, resource budgets and unedited adverse observations. Scientific, physical and commercial claims need domain methods, calibrated measurement, source provenance, genuinely independent parties and appropriate contractual evidence. Successor claims also require unseen tasks and controls for compute, access and prior information. Native signatures establish the actions of the enrolled accounts. Organizational independence and truth of external observations require their own evidence. Legal title, intellectual-property rights, authority to disclose and commercial terms derive from the applicable agreements and law. [Ω ASSETS](OMEGA-ASSETS.md)

## Walk through a valueless campaign

The case uses historical public meter readings to check where a time-bounded flexible load would fit recorded headroom. It connects the existing quarter-hour instrument and hourly peak successor to a new non-overlap scheduling question. The input population and acceptance policy are source-pinned. The campaign commits the four funded agreements before the observed calculation and repeats the technical measurement before the fixture parties sign. The observation concerns a single historical household and grants only the exercise’s stated software operating right. [UCI source and licence](https://doi.org/10.24432/C58K54)

Work from the exact clean reviewed Git checkout and install the qualified Linux native cryptography and Wasm dependencies. Use a new campaign directory. The `prospective` command shows the conditions before execution. The `certify` command creates a disposable native fixture with separate test keys under one administrator. It prepares and signs the exercise transitions. Use only the valueless profile for this walkthrough.

```sh
python -m qualification.frontier_checkout /path/to/public-harness
python -m qualification.frontier_capture_productive prospective
python -m qualification.frontier_capture_campaign certify /tmp/frontier-capture \
  --harness /path/to/public-harness
```

Read `charter.json` for the captured opportunity, exact agreement, reviewer and funding conditions. Read `claims.json` for each native stage, signed verdict commitment, settled certificate when awarded, or rejection and expiry resolution. `refusals.json` preserves the adverse transaction controls. `asset-proof.json` records the licence and operating-right proof at the specified checkpoint, and `study/` holds the matched baselines, costs, verification graph and Flywheel records. The case exercises a separate challenge and arbiter decision for the capture reward. A successor that falls below the predeclared gain threshold keeps its measurements and follows the refund path. Retaining the evidence makes both outcomes inspectable.

Keep the chain, block and state root from `head.json` through a separate trusted channel. The verifier reconstructs the original terms and replays the campaign at the independently obtained head. Recover only into a new observer directory. Reopening the recovered store checks the exact state root and uses no signing keys.

```sh
python -m qualification.frontier_capture_campaign verify /tmp/frontier-capture \
  --harness /path/to/public-harness --head /path/to/retained-head.json
python -m qualification.frontier_capture_campaign recover /tmp/frontier-capture \
  --head /path/to/retained-head.json --observer /tmp/frontier-capture-observer
```

The local recovery check supplied the authentic tip with a substituted root. Preflight refused it before creating the observer directory. A retry at the same destination with the authentic root restored all 25 blocks keylessly. The checkpoint proof concerns the stated public native history and local recovery tools.

The award, licence and fee records here describe valueless native operations. An independent external deployment and commercial campaign have separate preconditions and acceptance records. [Qualification program](../qualification/frontier_capture_campaign.py) · [Public experiment](../qualification/frontier_capture_productive.py)

| First exact local run at `f22ec2be3ca6a07ffd60473d9c374fd56ee259ca` | Observed result |
| --- | --- |
| Native continuity | 25 certificates and 260,000 conserved test units. All 36 prospectively reserved units reconciled. |
| Reward resolution | FC-D paid 3, FC-I paid 11 and the challenged FC-C paid 17 test units. FC-S refunded its 5 test units and terminal escrow was zero. |
| Native fees | 3,724 test units recorded separately from the escrow principal. |
| Asset and operating right | The same history registered the qualified software, certified a 7-test-unit licence and certified a separate buyer’s operating invocation at height 24. |
| Adverse controls | Duplicate native commission, premature refund and substituted evidence were refused. The first FC-C verdict rejected the claim, and the challenged result passed under the declared arbiter policy. |

This is the historical first-run accounting. Reproduction generates its own keys and checkpoint. Use the exact manifest and verified receipt for the run being evaluated. [First-run artifact digests and accepted scope](../qualification/frontier-capture-acceptance.json)

The local technical replay matched 27 development and 108 transfer cases against raw-row SQLite and an independently implemented optimal scheduling calculation. Feasible starts existed for 107 transfer cases. At a 29-minute duration, 250 W added load and 1,600 W point limit, the three transfer days had 20, 31 and 15 non-overlapping starts. Both routes rejected an actual partial first day with 396 readings. Other controls covered a duplicated minute, a substituted source digest and an unknown sample. One operator controlled the test roles. The case gives evidence about the selected public observations and technical policy.

Eleven repeated 108-case banks measured a median 1.708 ms wall time for the retained method, 0.417 ms for the warm conventional memo and 5.520 ms for a fresh scan. Setup work was included. The retained method failed the predeclared FC-S criterion of at least 10% wall-time and CPU improvement over the warmed memo. The transfer instrument and the unfavorable comparison remain useful for subsequent work. The successor reward requires a passing measurement under its own policy.

[Public experiment, commands and adverse observations](FRONTIER-CAPTURE-EXPERIMENT.md)

## Check the settlement model and conventional alternative

The executable model exhaustively compared 50,160 proposed transitions over 228 reachable states in a declared one-Job, five-height slice. It matched native permission and refusal decisions and checked the conserved principal and unique terminal resolution. It separately reproduced two ordinary Job IDs settling the same specification. The result establishes the importance of committing one recognized entitlement and rail. The SQLite baseline uses WAL, full synchronization and unique identities. Separate connections, rollback and exact/conflicting retry checks exercise conventional transaction guarantees. Compare operating costs and trust assumptions separately. [Assurance, adverse controls, measurements and reproduction](FRONTIER-CAPTURE-ASSURANCE.md)

## Reproduce the public foundation

The earlier licensed-meter study remains a separate 11-block valueless campaign. A five-unit Job funded the first meter. A distinct fixture buyer paid 19 test units for a licence, and seven units from the sale funded the successor. A conventional SQLite calculation independently matched the quarter-hour and hourly results. Separate fixture keys were under one operator, and the test had zero external customers or cash receipts. The successor extended the question the instrument could answer. Commercial advantage and operating speedup remain unestablished. [Original study, source data and full replay](PRODUCTIVE-FRONTIER.md)

Use a pinned Linux source checkout, the qualified native crypto and Wasm dependencies, and a fresh output directory. Supply a reviewed public HARNESS checkout and pass independently obtained chain and terminal-state pins to the verifier. The current fixture’s freshly generated head is useful for checking a local run. For third-party reproduction, use a trusted pin obtained separately from the replay archive.

```sh
python -m qualification.frontier_checkout /path/to/public-harness
python -m qualification.productive_native run /tmp/frontier-meter --harness /path/to/public-harness
python -m qualification.productive_native verify /tmp/frontier-meter \
  --harness /path/to/public-harness --pins /path/to/independently-trusted-pins.json
```

## Publish and operate

RC.4 publishes the Frontier Capture history, participant workbench and installable wheel from `fc7292966425201d95f7b928647f9ef3612d764f`. The clean consumer run passed on Linux, macOS and Windows. Its Linux job replayed the released history and operated the downloaded workbench. [RC.4 release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.4) · [Clean-install evidence](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47017269181)

Use immutable software and the exact attested manifest. Restore and verify from an independently retained checkpoint on the target machine. Maintain separate custody, public-history backups, monitoring, restart and recovery records. Published and clean-runner software evidence, separately administered operation, physical and legal commissioning, genuine commercial outcomes and real-value activation have separate acceptance decisions. The Ubuntu operator workflow requires an authorized host, custodian, topology and independent checkpoint. Protected member commissioning requires an authorized FRONTIER session and paired HARNESS. A genuine commercial campaign additionally requires an unaffiliated counterparty, an authorized agreement, accepted delivery and auditable receipts and costs. [Published release verification](PUBLISHED-RC-VERIFICATION.md) · [Ubuntu operator guide](UBUNTU-TESTNET-SERVICES.md)

Contribution 0001 remains the original zero-budget, signed-history verification commission. Independent RC.1 operator verification uses its own docket. Keep both separate from common-control qualification of Frontier Capture. [Contribution 0001](https://github.com/MontrealAI/CRYPTOGENESIS/issues/5) · [Independent RC.1 operator docket](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13)

[Machine-readable acceptance register](../qualification/frontier-capture-acceptance.json) · [Universal Programmability](UNIVERSAL-PROGRAMMABILITY.md) · [Independent commissioning](SOVEREIGN-EXTERNAL-REVIEW.md)
