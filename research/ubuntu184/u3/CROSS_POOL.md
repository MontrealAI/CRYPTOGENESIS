# Cross-pool TEST receipt replay

**Offline control passed. Installed Ubuntu qualification remains on HOLD.** This reader consumes the existing public component archives for managed rotating native TEST pools. It launches no network, signing service or benchmark. The old fixed-roster federation and seven-identity archives keep their original readers.

## Reproduce the signed control

Run in this directory with the pinned U2 shared-proof wheel and OpenSSL library. The command checks both digests using the existing pins before loading them. It creates temporary, valueless TEST credentials in memory and keeps only public files in a temporary directory during the test. Each invocation generates fresh signatures.

```sh
python3 -I -B test_cross_pool.py "$wheel" "$provider"
```

The source pool registers five eligible identities beside its four founders. The first certified draw expands the committee to five seats with quorum four. A reservation for 17, 3 and 5 TEST precedes a disjoint handoff to four seats with quorum three. One of the reservation voters then retires, and a current validator replaces both keys. The receiving pool resolves the earlier reservation using the historical source certificate. Fresh cold readers replay two cuts with key generation and signing disabled.

| Certified cut | Spendable TEST | Application escrow | In transit | Outstanding source obligations |
|---|---:|---:|---:|---|
| After destination claim and cancellation | 1,992 | 0 | 8 | 17 claimed, 3 cancelled, 5 undecided |
| After source settlement and refund | 1,995 | 0 | 5 | 5 undecided |

Both cuts conserve 2,000 TEST. The claimed 17 already belongs to the recipient while source closure is outstanding. A cancelled amount stays in transit until its source refund. This refund exercises federation accounting only. Funded Job refunds need their own control.

The test rejects an extra roster in a receipt, altered epoch or action, wrong allocation root, swapped checkpoint, missing pool, lost proof page, changed manifest, truncated history, receipt before source, and exhausted receipt index. Even after regenerating page and manifest hashes, revoked signatures, insufficient votes and a missing signature family fail native verification.

## Replay a retained cut

Use the U3 build checks and an independent authenticated run record. Pass the following inputs to `cross_pool.replay`. Do not derive the trusted pins from the archive under test.

| Input | Binding |
|---|---|
| `archives` | One public directory per allocation slot in slot order. Each has `genesis.json` and `seals/00000001/` onward. |
| `registry` | Provisioned native allocation tree with exact domains, supply and root. |
| `checkpoints` | One independently recorded `qualification.consensus_scale_ramp.checkpoint` per slot, including chain ID, height, tip and state root. |
| `manifest_order` | Stream of pairs of slot and SHA-256 of the exact retained `manifest.json` bytes including the newline. Preserve per-pool height order and place each source before its dependent receipts. |
| `receipt_budget` | Prospectively registered maximum number of indexed reserve, claim and cancel actions across the cut. Exhaustion stops replay. |
| `library` | Previously verified OpenSSL provider path. |

The installed reconstruction code checks every referenced proof page. The unified verifier checks phase proofs and native finality against the certified parent. The rotating history index independently commits the native block before any later receipt can reference it. The two readers share the bounded signature verification cache. The cohort also tracks eligible credential fingerprints at bootstrap, registration and replacement, including former and parked keys. It reconciles the complete cut and returns authority changes, terminal checkpoints, spendable and locked balances, and every unclosed entitlement.

The allocation root fixes pool count for this history. Changing that count requires a supported certified migration or a new, separately enrolled history. The control demonstrates membership and committee changes within the allocation. It supplies no evidence of live signer custody, independent operators, duty coverage, network recovery, safe process halt or a hardware ceiling. Rejection of an insufficient quorum is a verifier control only.
