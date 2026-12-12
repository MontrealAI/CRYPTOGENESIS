# Sustained 192 · same-host TEST payments

**HOLD · no allocation · zero of nine new histories started.** [Registered design and handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7657402867) · [Redacted inspection](status.json) · [Hashes](SHA256SUMS)

Keep **2 × 96** as the higher-demand TEST lead. Keep **4 × 48** as the cost challenger and **3 × 64** in every comparison. Both dimensions stay configurable. The evidence supports no production default.

## Why the sequential run is on hold

Codex Capacity and the existing host owner still need to authenticate one uninterrupted, noncompeting C$0 allocation covering all nine histories, including setup, drains and keyless replay. Give the independent 2 × 49 pilot priority. Leave Ubuntu, the validator campaign and incumbent services alone.

- No self-hosted runner was configured in the repository. A standard [hosted job has six hours](https://docs.github.com/en/actions/reference/limits). Splitting jobs loses [machine continuity](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners).
- The nine previous worker times totalled 24,320.549 s. Adding nine 30 s idle probes gives **6 h 49 min 51 s** before orchestration and review. Eight hours is a planning estimate. The owner must allow for the actual host's speed and retain failure evidence.
- The execution workspace had 15,577,088 free bytes at registration and 13,967,360 at final inspection. The latter falls 2,133,516,289 bytes short of the prior **strictly greater than 2 GiB** check for one worker at a time. The largest preceding history alone used 1,121,822,852 bytes. Neither sibling placement nor host temperature was verifiable. Memory-backed scratch cannot replace the proof filesystem.
- The build and 14 targeted tests passed. We did not run the new driver end to end. There are no J/K/L wall times, idle costs, device writes, thermal traces, settlements, recovery times or scores. The inspection and replay commands start no benchmark workers.

## Decision from the earlier, different-machine evidence

The [G/H/I archives](../sustained192/isolated) were independently reprocessed with the original comparison script. All three CSVs matched byte for byte. This verifies published arithmetic and commitments. Native signature verification requires signed execution. See the [original measurements](../sustained192/README.md), [per-window data](../sustained192/isolated/windows.csv), [setup, proof and recovery data](../sustained192/isolated/histories.csv) and [independent readback](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7657493377).

The entries are highest contiguous 3/3 passing **offered payments/s → median on time/s** with the individual guard. A passing top step gives a lower bound on capacity.

| Cross-pool share | 2 × 96 | 3 × 64 | 4 × 48 | TEST decision |
|---|---|---|---|---|
| 25% | **2.00 → 1.9950** | 1.75 → 1.7456 | 1.75 → 1.7456 | 2 × 96 at 2.00 |
| 50% | **1.50 → 1.4925** | 1.25 → 1.24375 | **1.50 → 1.4925** | Tie at 1.50 |
| 75% | **1.25 → 1.246875** | 1.125 → 1.1250 | 1.125 → 1.1250 | 2 × 96 at 1.25. All HOLD at 1.375 |

In total, 21,240 payments finished on time and 360 drained late across 63 windows. **49/63** met the combined guard. Reading the base flag alone gives 50. On G, 3 × 64's 950.561748 ms mixed block spent 710.85 ms syncing. Its 759.464091 ms cross-heavy block spent 508.99 ms syncing and that window also failed other limits. The separate [939.32 ms claim](../busy192-sweep.zip) remains unexplained. Preserve the [interruption](../busy192-interrupted.zip) and the [earlier concurrent control](../sustained192/concurrent) separately.

Historical per-history medians include all seven steps, including overload. CPU columns use seconds. Proof counts serialized in-process data. Disk counts retained history size. Device writes and a dedicated idle measurement were unavailable.

| Layout | Setup CPU | Through cutoff CPU | With drain and checks CPU | Whole CPU | Proof MiB | Disk MiB | Cold application replay s |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2 × 96 | 542.85 | 1,418.79 | 1,431.86 | 2,149.11 | 1,078.82 | 830.84 | 125.34 |
| 3 × 64 | 881.31 | 1,565.58 | 1,637.23 | 2,722.63 | 1,235.29 | 951.14 | 145.34 |
| 4 × 48 | 948.90 | 1,351.84 | 1,352.45 | 2,474.54 | 1,389.46 | 1,069.67 | 123.90 |

## What setup changes

[Every pair and seed](history/pairs.csv) · [Range and median across three pairs](history/ranges.csv) · [Continuity and failures](history/steps.csv)

Percentages show **4 × 48 CPU saved relative to 2 × 96**, using service through drain and reconciliation per timely payment. Negative means 2 × 96 used less. Calculations use each seed's own timely count. At 1.75 on H, for example, 4 × 48 completed 399 on time versus 400 for 2 × 96. Crossover hours allocate each layout's own setup cost once, then repeat its respective measured rate and CPU cost.

| Cross share · offers/s | G | H | I | Median | Hours until 4 × 48 costs less, G / H / I |
|---|---:|---:|---:|---:|---|
| 25% · 1.75 | +14.19% | −19.24% | +2.14% | +2.14% | 0.80 / never / 7.55 |
| 50% · 1.25 | +13.35% | −18.66% | +1.62% | +1.62% | 0.91 / never / 10.60 |
| 50% · 1.50 | +17.01% | −11.25% | +4.36% | +4.36% | 0.55 / never / 3.04 |
| 75% · 1.125 | +16.36% | −15.17% | +4.29% | +4.29% | 0.63 / never / 3.37 |

G paired Xeon 8573C with 6975P-C. H paired 6973P-C with 8573C. I paired EPYC 9V74 with EPYC 9V74 on separate VMs. These observations cannot isolate hardware from seed effects. At 1 active hour, 2 × 96 costs less on H and I across the table. By 8 hours, 4 × 48 costs less on G and three I points. At 24 and 168 hours, it costs less across G and I while H still favors 2 × 96. No uniform advantage survives.

For each layout, let `r = timely / offered_window_seconds`. Estimated CPU per timely outcome over `D` active seconds is `charged_cpu / timely + (setup_cpu + k * cold_cpu) / (r * D)`. The pair table models 1, 8, 24 and 168 active hours, with k = 0 or 1 fresh replay. Crossover times use k = 0. These are constant-rate projections. They exclude startup downtime, warmup, idle intervals, teardown, nonlinear growth and future incidents. No projection is recorded for an incomparable or discontinuous pair. The sign and size of the effect matter more than a pooled mean here. With three independent non-tied pairs even unanimous direction would give a two-sided exact sign-test p of 0.25.

## Frozen experimental design

The upstream [sustained harness](../../sustained_192.py) and its dependencies are pinned in [status.json](status.json). [serial.py](serial.py) wraps the runner. [paired.py](paired.py) produces the comparisons. [test_same.py](test_same.py) checks the registration, adverse cases and cost rules. Original evidence commit `6d5db004a9df6e901fcf1d9005918bf21ef171e6`.

| Seed | First | Second | Third |
|---|---|---|---|
| sustained192-same-J | 2 × 96 | 3 × 64 | 4 × 48 |
| sustained192-same-K | 3 × 64 | 4 × 48 | 2 × 96 |
| sustained192-same-L | 4 × 48 | 2 × 96 | 3 × 64 |

- Sequential fresh histories with 192 fixed role and operator IDs, seat-000 through seat-191, partitioned by contiguous slices. Fresh disposable signing and transport credentials in each run. Compare roster digests. No shared private key or journal. The same 120,000 TEST, fee rules, 160 epochs, rotation and handoff rules, insufficient quorum rejection, 17/3 TEST pair per link, isolated refusal, exact settlement and refund, retirement and fencing. Each pool verifies 1,578 duties and reports performers and certificate inclusion separately. Timed service uses each pool's final four-of-five committee.
- Fixed order of cross percentage and offers/s for every arm — 50% at 1.25, 25% at 1.75, 75% at 1.125, 50% at 1.50, 25% at 2.00, 75% at 1.25, 75% at 1.375. Twelve excluded warmups per window, then 200 offers for mixed and 400 otherwise. Paired schedules match classes and times. Source domains rotate by class. The deadline is inclusive at count divided by offered rate with the original nanosecond ceiling. Credit each offer once. Report late and queued work separately. Fully drain and reconcile before moving on.
- At most one pending at cutoff. Preserve the registered growth veto when the final queue exceeds a positive midpoint queue. Charged CPU including late work and reconciliation must fit the offer window. Nearest-rank cross payment p99 ≤2 s, block p99 ≤750 ms, **every individual block ≤750 ms**. No rounding before decisions. Require conservation, completed lifecycle, both signature families and a fresh keyless interpreter replay matching all checkpoints, totals and history digest. This measures application-cold recovery. Filesystem caches are not flushed. The independent pilot has its own recovery clock.
- Throughput requires 3/3 passing at that step and every lower registered step for that mix. An advantage needs at least one higher passing step. Compare cost at equal continuously passing steps only. Require at least **5% less CPU per timely payment on all three pairs**, for both cutoff and charged CPU, with no loss in timely work. Compare the candidate's measured cutoff cost to the other arm's conservative lower bound after subtracting the full cutoff sampling lag. The chosen 5% is a decision margin. It carries no statistical confidence claim.
- One fixed worker CPU with a 1.5 GiB per-process address limit. Separate monitor physical core. Same boot, filesystem and sibling configuration throughout, with all siblings reserved. Host temperature in millidegrees Celsius, load and per-thread CPU ticks every 5 seconds during each history. Reject gaps over 15 s, CPU steal, invalid readings, reaching the host owner's thermal ceiling, sibling busy time over 1% across a history, or window scheduler wait or estimated other busy time over 1%. The latter estimate subtracts process CPU from busy CPU ticks excluding idle and I/O wait. Review placement and traces with the owner before interpreting results.
- Record 30 seconds of quiescent process CPU after setup, excluding the separate monitor. This is an idle harness baseline. Window write counts use Linux process write_bytes, separate from retained bytes and physical device counters. Per-leg sync latency includes file and directory fsync. The serial controller retains partial evidence and stops on a worker or environmental failure. Slow but valid windows remain in the history. Never splice runs. Use a new, separately registered attempt after failure.

## Reproduce the existing evidence

Run from the evidence checkout in Bash with Python 3.12. This section reads only public data.

```bash
set -euo pipefail
base=scripts/scale_test
packet="$base/receipts/same192"
old="$base/receipts/sustained192/isolated"
tmp=$(mktemp -d)
(cd "$packet" && sha256sum -c SHA256SUMS)
(cd "$old" && sha256sum -c SHA256SUMS)
python3 -IB "$base/sustained_compare.py" "$old" "$tmp/raw"
python3 -IB "$packet/paired.py" "$tmp/raw" "$tmp/pairs"
for table in histories steps windows; do
  cmp "$old/$table.csv" "$tmp/raw/$table.csv"
done
for table in steps pairs ranges; do
  cmp "$packet/history/$table.csv" "$tmp/pairs/$table.csv"
done
```

## Prepare and verify an authorized offline execution

Use the pre-existing approved Python 3.12.16 installation, original native dependencies, setuptools 84.2.1 and a clean local checkout. See the [original environment](../../../../.github/workflows/docket-184-sustained-192.yml) for the pinned container. No workflow dispatch is needed. An existing wheel matching the pin also suffices. Keep the allocation and private paths off the docket.

```bash
export SOURCE_DATE_EPOCH=1797021921 MALLOC_ARENA_MAX=2
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
git worktree add --detach "$tmp/source" dd3a02d47cf9264dace8f2a4a88e4410a4f03cb1
(cd "$tmp/source" && python3 -IB -m pip wheel --no-index --no-cache-dir --no-deps --no-build-isolation -w "$tmp" .)
wheel=$(echo "$tmp"/cryptogenesis_omega-*.whl)
echo "c09137962b68832db7b1df7fdb341433a07aa14a9cdca9826e9a9bd4a6cd1bc9  $wheel" | sha256sum -c -
python3 -m venv "$tmp/env"
py="$tmp/env/bin/python"
"$py" -IB -m pip install --no-index --no-deps "$wheel"
"$py" -IB "$packet/test_same.py"
"$py" -IB "$packet/serial.py" inspect "$disk" "$wheel" --cpu "$cpu" --monitor "$monitor" --sensor "$sensor"
```

The owner selects the durable proof volume, measured and monitoring CPUs and a matching sysfs temperature sensor. Verify the 922 installed files and provider with inspect, which always returns dispatch false. Require no inspection reasons, more than 512 MiB free private scratch and enough reserved memory for workers, monitor and OS. Confirm host continuity, access and isolation outside the driver. A hash only binds the exact private allocation record. **Authenticate its holder and approval separately using the existing protected channel.**

The private allocation JSON binds scope `same192-JKL-1`, the registration hash, cpu, monitor, siblings_sha256, device, boot and thermal_source from inspection. It specifies integer incremental_cents equal to zero, UTC Unix start_s and end_s, a positive max_temp_mC and true values for authorized, noncompeting, sibling_reserved, durable_storage, telemetry_approved and pilot_priority_preserved. Use the independently authenticated SHA-256 of the record's bytes. Use a new private output directory on the reserved volume. Run only within the confirmed allocation.

```bash
"$py" -IB "$packet/serial.py" run "$disk" "$wheel" "$allocation" "$allocation_sha256" "$out" \
    --cpu "$cpu" --monitor "$monitor" --sensor "$sensor"
"$py" -IB "$packet/serial.py" replay "$out" "$manifest_sha256" "$new_tables"
```

Retain the printed manifest hash separately. Redact machine identifiers and review before sharing. Replay requires all nine complete non-overlapping histories, unchanged files, a common allocation fingerprint and fresh chain IDs. It reconstructs window, leg, breach, history and comparison tables. The raw event packets support arithmetic replay. The native signer-free replay runs inside each worker before temporary proof material is removed.

No funded-Job inference, independent-site credit, ≥10,000-active TEST credit, production change, release publication or real-SOV activation.
