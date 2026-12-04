# CIVILIZATION GENESIS Ω · R01 public receiver

R01 funds a tool for recovering authenticated archive objects across incomplete local holdings. Each receiver must reconstruct the requested bytes and verify a signed native history within its transfer budget. A single administration operates the simulated sponsor, contributors, reviewers and customer. The software performs the recovery, measures the byte transfers and moves valueless TEST on a certified ledger.

## Reproduce the sale-funded checkpoint

Start with the source revision accompanying the packet. Use Python 3.12 or later on Debian Linux, OpenSSL 3.5 with ML-DSA-65 and SLH-DSA-SHA2-128f, libsodium and libseccomp. A disposable environment needs the pinned scientific dependencies. From the repository root run:

```bash
python -m pip install '.[civilization]'
sovereign-civilization-replay evidence/civilization-genesis/receivers/h29.zip \
  --sha256 b70b289a0531baf153f5f6c48dc0cdb98c1dec7d0bdf9d0e8c5b447cce478506 \
  --output readback-h29.json
```

The externally retained digest above authenticates the checkpoint manifest inside the archive. For the full solver rerun add `--rerun-solvers`. That mode requires unprivileged Linux user, mount and network namespaces and the registered Python base environment with NumPy and SciPy available to isolated programs. Both modes verify native signatures, reconstruct the original funded, paid and refused cases from public data, read and authenticate recovered objects, verify the buyer's enrollment and recompute the financial accounts. A plain verifier can run offline after installation, with public data alone.

## What a recipient can check at height 29

| Event | Measured result |
| --- | --- |
| Prospective native funding | Four jobs held 5,500 TEST before construction. |
| Original discovery and invention | Discovery earned 300 TEST and invention earned 4,500. The failed 200 TEST order refunded its sponsor. |
| Productive delivery | 1,729,944 authenticated bytes reconstructed. Transfer body 445,709 bytes plus four 72-byte frame allowances. |
| Strong alternatives | The parent, direct frontier construction and stock base-relative Zstandard all used exactly 2,001,122 billed bytes across the eight original review cases. |
| One simulated order | Buyer paid 12,000 TEST and two 1,203-unit fees for the purchase and qualified exercise. Its considered incumbent would have charged 12,003 all-in. The purchase depended on the tender's modeled onboarding time for a new vendor. |
| Actual sale allocation | The supplier received 1,200 TEST. The sale funded 3,200 TEST of successor escrow, reserved 1,800 and left 4,423 unrestricted after listed costs. The original funding attempt with an ineligible native reviewer was refused. |
| Economics | At height 28 the signed estimate for the single order showed a roughly USD 727 whole-program shortfall. The later, separately registered second reviewer also contributes modeled labor. Actual external receipts are zero. |

The original scientific evaluator held its role through the prospective eligibility correction. A separately enrolled native settlement reviewer must inspect and countersign any eventual FC-S economic decision. The archive preserves the refused original, unchanged science, revised eligibility, separately held funding, governed owner permission and applicable public evidence. The funded checkpoint predates the successor verdict. Discovery, engineering and commercial acceptance require their own records.

## Run a fresh campaign

The source provides signed preparation, fee-aware funding, submission, review, refusal, expiry, refund and capital operations. The native guide lists each phase and its public inputs. The evaluation guides specify corpus custody, process isolation, resource measurement and the blind comparison. The constructor instructions describe the matched fresh sessions. A subsequent stage may proceed only after its actual prerequisites are available. The evidence journal retains the earlier decision on a retry or a refusal.

- [Native campaign commands](CIVILIZATION-NATIVE.md)
- [Recovery evaluation](CIVILIZATION-RECOVERY-EVALUATION.md)
- [Matched fresh contributors](../qualification/civilization_constructor/README.md)
- [Economic accounting](../qualification/civilization_economy/README.md)
- [Console and offline package](CIVILIZATION-GENESIS-CONSOLE.md)
- [Guide français](CIVILIZATION-GENESIS-R01-FR.md)
