# #184 · TEST custody before a new placement arm

Codex Integration owns continuity. Codex Certification owns admission of the registered placement comparison. This directory has no launch, unlock or resume command. It adds private retention to the two pinned TEST driver variants in the existing private kit. No block or Job was commissioned by these checks.

## Existing holds

The public archive SHA-256 is `19145d26736ef2086aa7384f40a2e02c1b0b079877e551b51a94e26ead410334`. Inspection of its three interruption ZIPs found 50, 84 and 76 entries respectively, all public history, with no private journals. No matching original signer volume was found in available retained TEST records. The original busy2-A process generated its own keys. No outside custodian has been authenticated. The h42 records mentioned in the [last local observations](../job184-followup/Local-observations.json) are no longer available for review.

Follow [the original readback](../job184-intake/README.md) with the three unmodified ZIPs and the original old verifier. Both the native state audit and signature audit matched the repository outputs byte for byte. The native audit initially stopped on missing Wasmtime. Rechecking all 41 already-installed dependency files against the pinned Wasmtime 51.0.0 manifest enabled the second audit without a download. The signature audit separately checked 1,068 signatures per family across 204 original blocks.

| Original cut | Open TEST | Required original action |
|---|---:|---|
| h25 / h23 | 23 in transit | Resolve 17 and 3 pending destination decisions and refund the separate cancelled 3 at source. The other claimed 17 requires source settlement only. |
| h41 / h41 | 60 escrow | Preserve the four submitted 15-unit Jobs. Match the original signed commitments beyond the tip before any action. Only original approval, payout or applicable refund qualifies. |
| h37 / h37 | 0 | No substitution credit. |

The recovery holder is the original Codex Certification busy2-A executor custodian. Require authenticated exclusive possession of both families and required actor authorities, the complete original SQLite journals including live sidecars, prior-instance fencing, both h42 proposal bodies and original locks, outboxes and pending applications. Bind everything to the [exact six chain identifiers and tips](../job184-intake/authority.json). Review in place. A fresh run can never count against those balances.

## Future arms only

Use the pinned TEST Python environment and private driver. Keep the appointment, lease and owner passphrase local. The authenticated operator supplies a persistent owner-only volume dedicated to a single arm at a time. The protected reservation verifier must bind the custodian, exclusive volume, driver, TEST scope, non-overlap, retention through reconciliation and C$0 coverage. Pass it as `confirm`, returning true only on success. The adapter cannot establish physical durability or outside fencing on its own. The passphrase must have a separate recoverable owner and must never appear in arguments, environment, logs or exported evidence.

Inside the previously registered [telemetry wrapper](../job184-intake/telemetry.py), after installing the diagnostic hooks, wrap the existing arm call as follows. Keep the usual preflight, exact code and wheel pins, order, accounting and replay. Use one fresh process and unconsumed 64-character lowercase hex reservation digest per arm.

```python
with retain(clocks.arm, private_volume, reservation_digest, local_passphrase, verify_reservation):
    clocks.arm.main()
```

The adapter takes a nonblocking directory lock and exclusively creates a fresh subdirectory. It rejects an existing slot even after a crash. Original FULL SQLite journals and sidecars stay there. Before the first duty it binds both genesis records and verifies encrypted backup round trips for all validator, governance and actor wallets using the installed wallet format. The private copy of a component seal survives the original compression cleanup. The proposal hook durably writes the exact authorized body before returning to the voter code. Conflicting bodies stop the arm. Missing return markers and all incomplete records stay on HOLD. A return marker grants no restart authority. Keep the entire private volume separate from every public export, signer-free reader and disposable cache.

Register this change before any comparison and use it identically on all arms. Include backup, proof retention, disk, idle and recovery costs. No measurement from the old disposable driver can be substituted. The current CPU sample is unscored and has no reservation. Both topology records lack physical package, core and thread sibling data. Quota/throttling and host and group CPU pressure are unavailable. Continue ready-only for busy work and immediate sparse admission. Run none of the 36 arms here.

## Isolated checks

Install the prior wheel from the original kit into an isolated interpreter. Use the kit checkout with its scorecard present. The test uses disposable new TEST wallets, intercepts setup before the very first committee duty, and uses an empty synthetic SQLite table for the crash case. It mocks persistent-volume admission only for the temporary fixture. It explicitly checks that the real admission refuses temporary storage on this executor. Do not point the test at private operator storage.

```bash
d=research/job184-retention
sha256sum --check "$d/SHA256SUMS"
taskset -c 7,8 python -IB research/job184-intake/telemetry.py
"$py" -IB "$d/test_retain.py" "$kit/scripts/scale_test" -v
```

The three checks covered a forced process exit, retained SQLite state, duplicate and conflicting proposals, exclusive access, wrong passphrase, abandoned slots and 40 encrypted TEST wallets per pool. The original signer histories remain unavailable. No recovered signing, real host persistence, new settlement or placement qualification is claimed.
