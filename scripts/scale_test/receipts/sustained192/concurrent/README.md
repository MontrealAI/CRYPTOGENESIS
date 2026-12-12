# Matched payments on distinct logical CPUs of the same VM

These are the complete first results, including all threshold breaches. Use [the prospective design](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7655304813), [signed run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/48996037551) and [separate VM control](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7656196419) together.

All nine single-administrator histories passed the signed lifecycle and recovery checks. Across 63 windows, 19,944 measured payments closed on time and 1,656 closed during drain. Only 28 windows passed the registered service limits. No offer passed on every arm and every repeat. Only the mixed 1.25/s cell on 2 × 96 passed 3/3 from the lowest tested step. No clear layout winner.

The lowest processing CPU per on-time payment followed logical CPU 1 in all seven G cells (3 × 64) and all seven I cells (2 × 96) on Intel Xeon 6975P-C. It followed logical CPU 2 in all seven H cells (2 × 96) on AMD EPYC 9V74. Treat the concurrent placements as potentially interference-sensitive. The first run did not record guest topology. These observations cannot identify the original tail event.

G and I had no block above 750 ms. H had eleven. Nine spent 428–635 ms in the benchmark's added file and directory fsync calls. The two remaining cases also showed large gaps between elapsed and CPU time, without an equivalent increase in recorded scheduler wait. These different signatures do not explain the old 939.32 ms claim. All 1.25/s mixed blocks across the three repeats and layouts were under 750 ms. In H, 3 × 64 and 4 × 48 exceeded cross-pool arrival-to-closure p99 at this rate.

The three ZIPs contain redacted raw observations, timing column definitions in each plan, checkpoints, public commitments, terminal records, CSV tables and a SHA-256 manifest. These bundles were reconstructed from the three downloaded action artifacts. Each matches its corresponding pre-upload audit hash. Reconstructing the arithmetic requires no signing material. Full native histories are temporary and the only way to recheck fresh signatures is to rerun the signed program.

Run from the repository root with Python 3.12 or newer.

```bash
base=scripts/scale_test/receipts/sustained192/concurrent
(cd "$base" && sha256sum -c SHA256SUMS)
python -IB scripts/scale_test/sustained_compare.py "$base" "$(mktemp -d)/tables"
```
