# Community TEST 00001 · native comparison

**Experimental evidence only. No Genesis, operator or deployment authorization.**

The original #190 modules suffice for the observed proposals, verification, receipt computation and signer-free disk recovery with the existing port on CPython. Keep that core as the first candidate for ordinary TEST payments. Use a separate, pinned integration layer for service supervision, storage location, transport and browser primitives. Keep the #263 extensions available for their own reviewed profiles. Do not strip extensions from an existing chain, apply this recommendation to a profile that requires them, or advertise equivalence. Actual persistent voting with the original core and live browser verification remain unqualified.

## Reproduce offline

Use the private Community-TEST-00001-Experimental-Review.zip supplied for #268. Independently authenticate the evidence source before executing any code. Observed archive SHA-256 is 6afd9263f44ebdb8e509baf6040ad28ffb9a3301efdecae7b918b4237ebf5284. The build.json SHA-256 matches #268 at f66fe563e6d66911fee1746d8873a6a292cb4779 and is pinned in differential.py. This is an unsigned comparison. With the README dependencies and the extracted directory untouched, run from outside the evidence directory

```sh
python3 -ISB differential.py "$EXTRACTED_REVIEW" > observed.json
sha256sum observed.json
```

Expected SHA-256 with the committed script and original toolchain is 2c7ea20cf294294a93ba480b9ccb3750482e11e044eb3bb425572e90f93cda89. The report contains paired SHA-256 values for every changed module, exact web inputs and both source identities. The input core.patch contains the line-level review. Original and integrated refer to the embedded sources, not the PR branch or a future merge.

| Source | Commit | Tree | Rebuilt core ZIP SHA-256 |
|---|---|---|---|
| Unsigned #190 | f1451c5747db481977bc0b1bf2aac89130108ad7 | aec0f1238818588b9dffd60c5611fb7d378798bd | 4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380 |
| TEST #263 | 9ca55009a0a94fe0b9034d8ab0bff9ed9008e3b3 | 8d23a43e1c8511b8a3909feac4ae649a10df00a9 | 61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd |

Both trees were reconstructed from Git inventories and 770 module blobs checked per tree. 756 match byte for byte. No change in the bundled cryptographic primitives, round engine, native certificate verifier or store code. Their inputs and authorized state can still change through the ledger. The browser primitive provider, loaded libraries and operational service are outside this equality claim.

## What passed

Separate isolated CPython processes used separate extracted code trees. Both accepted the same historical TEST profile, regenerated the exact transfer, sponsored account and transfer proposals, authenticated signed rounds, 3-of-4 certificates and 2-of-3 witness checkpoints at issuance, and matched execution roots, transaction inclusion, receipts, balances and nonces. Each wrote each block twice and closed and reopened a signer-free native store at every height. The unmodified port returned the reference rows on both. This tests recovery of committed state, not signer locks or an interrupted network submission.

All 23 refusals agreed in exception type and reason. Four cover Genesis key reuse, extra authority, negative allocation and negative fee. Four cover chain, witness pin, missing witness and receipt. Six cover nonce, foreign chain, unsigned transaction, modified fee, amount and actor. Six cover prevote, precommit, parent, root, certificate threshold and damaged signature. Three cover resubmission after commitment. Modified fee, amount and actor failed signature checks. They do not demonstrate rejection of validly re-signed invalid operations.

The historical fixture starts with sponsor 9,799, Alice 100, Bob 100, recipient 1 and fees 0. The 201 outside the sponsor is fully accounted for. Eighty hypothetical grants cost 8,000 plus 1,120 in fees and leave 679 if there are no other sponsor debits. This trace also spends 10 from the sponsor before its single grant, leaving 9,675 after the grant. The visitor spends 7 plus 9 and retains 84. Fees total 32. All 10,000 remain accounted for. These disposable identities are ineligible as an opening roster. No durable 80-grant or failover claim follows.

## Material changes by module

Paths in the first four rows are under qualification. Remaining paths are under cryptogenesis. Each row describes the integrated version relative to #190. Unless a probe is specified, evidence for extension behavior is source inspection only. None of the four authority or continuity fields opening_continuity, continuity_test, financial_authority or founder_authority is present in the payment fixture.

| Module | Purpose and effect | Qualification boundary |
|---|---|---|
| chartered_controller.py | Hashes installed interpreter packages excluding caches and verifies replay segments against prior pins and connected handoffs. HostProducer enforces the reviewed predecessor, parent, one pending proposal and retirement boundary. Schedule selection follows the active charter. | Needed for host succession only. A digest cannot establish environment equivalence. Test stale predecessors, disconnected segments and retirement before use. |
| founding_bootstrap.py | Extends atomic option admission for opening continuity with mandatory certified time. | Exclude from ordinary bootstrap. Exercise missing clocks and mixed options before enabling. |
| stellar_domain_reader.py | Adds domain and wallet profile pins and eight closure hashes for specific complete interpreter inventories including committee, roster, atomic, charter, panel and machine dependencies. | Broadens accepted historical readers. Verify each exact set and reject partial or mixed inventories. |
| stellar_state_wave_source.py | Adds the corresponding state-source profile and eight closure hashes for those interpreter sets. | Needed for matching state recovery. Cross-check reconstructed state against the reader before activation. |
| atomic_continuity.py | Selects the common schedule for initialization, timed defaults, pauses, transitions and procedure gates. | Relevant to timed governance. Test boundary slots, paused events and legacy schedules. |
| chartered_procedure.py | Adds unsigned v3.3.3 candidate constitution and charter commitments. Selects the matching charter by candidate text and preserves the earlier constants. | Only needed for candidate instruments. Reject mismatched pairs and verify old replay before enrollment. |
| chartered_test.py | Separates opening from legacy schedules. Requires extended profile, four seats, verifier ABI, joint rulings and review and adjudication bodies, excluding roster review. Binds candidate monetary text, procedure, event cases and optional forum and host evidence. Allows reviewed host-only change, binds prior and distinct installed host to environment, specification and comparison evidence, records handoff and scopes pauses by case. | Material change to amendment admission. Neither payment success nor matching text proves authority, notice or consent. |
| continuity_machine.py | Adds a bounded exact-integer weighted-sum predicate and restricts its succession to the candidate instrument. | Direct probe with weights 2 and −1 and target 5 gives true for 4,3 and false for 4,4. Original rejects the adapter. This is a deliberate semantic difference. No live handoff tested. |
| financial_gate.py | Explicitly refuses financial operation under opening review. | Preserve that safeguard for extension users. This trial grants no financial authority under either core. |
| founder_authority.py | Routes opening panel decisions through review and refuses panel governor replacement. | Affects who can change authority. Require signed positive and refusal cases before use. |
| founder_continuity.py | Retains witness exclusions after plan removal, tracks concurrent events, holds, duplicate and expiry checks, linked dispositions and joint rulings. Conflicts restrict authority until separately authorized forum reconciliation against live prior decisions. Guards same-height activation and clears consumed records on succession. | Synthetic helper probe shows integrated restriction and retained witness versus neither in #190. No claim that this synthetic state is reachable on the payment chain. Test conflicting rulings, windows and recovery separately. |
| genesis_ceremony.py | Carries opening schedule and required certified time into the candidate before ledger validation. | Different accepted input schema. No ceremony executed. |
| ledger.py | Admits the opening schedule in time and atomic validation, checks panel configuration at creation and after execution, and applies timed completion rules. | Proposal, root, recovery and four admission refusals agree on the ordinary fixture. These checks do not qualify the added branch. |
| panel_recovery_test.py | Pins review policy to financial authority, validates rules and role separation across courts, review and forum, selects pending cases and tracks concurrent vacancies. | Relevant only to panel recovery. Require independent role and vacancy conflict tests before enabling. |

## Release boundary

Pin a fresh integrated source tree, original module inventory, service and dependency closure, exact validator executable, consensus profile, browser runtime and verifier together before accepting operator measurements. Re-run with the actual signed roster and proposed configuration before authorization, without creating a live chain. Require four independent non-AWS custodians and three independent witnesses with authenticated commitments, isolated keys, recovery and replacement procedures. Preserve the signed-vote journal across abrupt stops and refuse conflicting votes after restart. An authenticated manifest requires separate Founder approval.

After approval require independent cellular Safari and desktop evidence of a new payment, interrupted acknowledgment recovery, below-quorum Pending, encrypted wallet recovery and next-day settlement after both initial entrances disappear. This report supplies no independent field observations, public endpoint, installer authentication or launch decision.

## Cross-check the persistent-service candidate

Use research/genesis_test/persistent_review/candidate from #269 commit 3d7191c558bf3e648b0c9edb00ac367a579d056a as CANDIDATE. Run

```sh
python3 -ISB check269.py "$EXTRACTED_REVIEW" "$CANDIDATE" observed.json
```

All 770 original module digests, the 14 explicit selections and the rebuilt ZIP matched the #269 pins. Replacing exactly one core digest in the #268 worker reproduced the pinned #269 worker. Remaining web inputs matched directly. This verifies the proposed source selection. The service uses isolated local standard input and output. Runtime pin comparison cannot establish what an independent operator actually loaded or signed.
