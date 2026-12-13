# 250 attempt 3 · storage and signer-free adverse readback · HOLD

[Producer 150812608997](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49030351092/job/150812608997) failed. Hosted replay 150914284882 was skipped. This directory only reads evidence from that exact run. It cannot authorize a retry, append a checkpoint, repair an incomplete retention receipt or admit 256.

## What was verified

* [Transport](transport.json) binds the original source, plan, pre-worker draw, exact log, catalog and every raw ZIP. All 802,583,101 bytes in the three groups matched. The 45 data parts reconstruct 2,426 files including inventory. Full outer packaging took 13.331025116 s. It includes the 6.876996423 s split and 5.851717005 s grouping. The subsequent interval through catalog confirmation was 11.917733 s. The three original group sizes and SHA-256 pins are in the record. The 28,114,096,045-byte proof allowance was never an archive size.
* [Independent adverse subset verification](all-subsets.json) used the installed 922-file engine and original provider. The regular completed subset receipt is absent. The authenticated inventory pins the adverse manifest. All 19,631 objects in six segments, 381,341,399 bytes, passed readback. Reconstructed and verified each of 3,060 variants for heights 1–706 against its own parent and the selected child's full checkpoint. All six additional h707 variants independently verified against the selected h706 parent and yielded one matching child checkpoint. Never combine signer sets. There is no h707 runtime report or duty file. The local time is for this diagnostic including its input checks, on a development reader. Hosted clean replay time and hash are unavailable.
* [Partial window](partial-window.json) binds the unchanged installed duty audit, complete identity schedules and samples. At h494 the old quorum signed the expected election and all 250 workers reported the new head. The queued 17 TEST settlement appears exactly once at h498. Observer verification took 108,101 ms and retention 108,289 ms from the original offer, breaching 100,000 ms. The h497 handoff (99,060 ms) overlaps that clock. Cold catch-up at h500 took 70,100 ms against 30,000 ms. 250 distinct worker generations persisted across all 2,188 profile observations during h501–706 and matched every height report in this interval. The largest sampling gap was 23,459 ms. Across those 206 heights all 250 performed 1,028 verified duties, including 822 certificate inclusions by 232 identities. Missing from the registered campaign are 550 duties, the last 110 duty heights and the three terminal heights. No terminal settlement, paid exit, credential fence or key rotation credit.
* The watchdog stopped the campaign. Kernel OOM delta was zero and the disk floor was intact. The original producer did not sample device write deltas or packaging peaks. Sampled process writes are a lower bound. In a separate local reconstruction the allocated parts plus restored files occupied 1,609,039,872 bytes on a memory-backed filesystem. Do not use that number as hosted disk demand or replay admission.

## Where to measure next

The observed 10,133.815 s for 206 duty heights projects to another 5,411.260 s at equal pace. Only 15.002 s remained at the recorded end of the partial duty window. This estimates a 5,396.258 s deficit before terminal work. It is specific to this run. A smaller ZIP cannot recover that time.

Across the 2,188 observations, worker CPU accounted for 38,774.09 of 39,264.03 sampled process CPU-seconds. Of the worker total, 30,461.77 s (78.56%) accrued to identities outside the adjacent committees. For each interval we exclude every outgoing and incoming role for all draws it touches and also those for the previous and following height. The remainder includes necessary follower work. No inference that this CPU can all be saved. The two restarted workers around h497 had consumed 35.28 and 37.61 lifetime CPU-seconds at the last sample before its report. The returning worker had consumed 31.60 lifetime CPU-seconds at the last sample before h501 duties began, which is after cold catch-up. These are sampled CPU counters, never substitutes for the service clocks.

Codex Scale should instrument returning-worker replay, including proof load, signature verification, install and catch-up, then isolate follower costs under full duty and proof retention. Runtime / Capacity owns the sole next registration. Require evidence the two service clocks and the complete 250 lifecycle fit at C$0. Preserve every original failure. No blind retry and no promotion from a prefix.

## Reproduce with public TEST evidence only

Use the integrated unarmed branch at this receipt's commit, the pinned installed interpreter (`engine`) and the original provider. [Gather the exact run, jobs, artifacts, log, host and route](../../A3-READBACK.md) in a fresh directory outside the repository (`ev`). Use the original timestamped producer log including its original encoding. The snapshot file goes inside that directory. The three **raw** grouped ZIP files go in its `groups` child. Filenames inside this child are immaterial. Keep the verification outputs outside the reconstructed public tree. The reader checks the sealed pins, job identity and historical metadata. Compare actual files against [SHA256SUMS](SHA256SUMS). Never insert the ordinary success manifest or modify original proof data.

```sh
set -eu
base=scripts/scale_test
p="$base/receipts/a3-storage"
(cd "$p" && sha256sum -c SHA256SUMS)
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
"$engine" -IB "$p/restore.py" "$ev" --restore > "$ev/transport-check.json"
cmp "$p/transport.json" "$ev/transport-check.json"
native="$ev/public/stage-250/native"
"$engine" -IB "$base/audit_duties.py" "$native" > "$ev/audit.json"
"$engine" -IB "$base/next_seal.py" "$native" 6d7a48335c87ff45d83f0f328d859ad41c86cdfe7530311439877b0e66ee2b27 > "$ev/next.json"
"$engine" -IB "$p/profile.py" "$ev/public" "$ev/audit.json" "$ev/next.json" > "$ev/partial-window-check.json"
cmp "$p/partial-window.json" "$ev/partial-window-check.json"
"$engine" -IB "$p/subset_check.py" "$ev/public" > "$ev/all-subsets-check.json"
```

The last result should agree on all fields except elapsed and CPU seconds. A new run needs a separately registered reader and actual new evidence.
