# 250 a3 · CPU during the two missed service windows

**HOLD.** This is read-only accounting on the [failed producer](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49030351092/job/150812608997). It cannot register, resume or qualify a stage. The [authenticated archive and signed prefix](../a3-storage/README.md) remain authoritative.

The returning worker used **12.52–14.66 CPU-seconds by the 30 s recovery deadline** and reached **30.71 CPU-seconds** while recovery was still running. All 58 scans through that reading saw one thread. At the same CPU cost, 30.71 s of strictly serial work alone would exceed the deadline even with a full core. The scans cannot rule out short parallel intervals or prove which work is avoidable.

| Selected interval on the four-core producer | Samples | Span (s) | Restarting workers (CPU-s) | Other committee workers (CPU-s) | Outside committees (CPU-s) | Outside mean cores |
|---|---:|---:|---:|---:|---:|---:|
| h498 payment overlapping h497 rotation | 67 | 97.474 | 72.48 (two) | 42.86 | 231.25 | 2.3724 |
| h500 recovery through last consecutive one-thread observation | 58 | 67.274 | 30.64 (one) | 31.69 | 167.46 | 2.4892 |

The rows use differences in process CPU counters over selected scans. The returning worker had already used 0.07 CPU-s at the first h500 scan, hence 30.64 in the row versus 30.71 lifetime. Match each worker by role, PID and start ticks. Exclude the launcher and controller. Count each restart once and exclude it from the other two categories. At handoff use the union of outgoing and incoming committees. At recovery the original provider is absent and 249 workers are visible. CPU outside the committee includes essential work. Neither row measures idle polling alone or establishes the cause of a stall.

## Timing and limits

* The h498 intake time is approximated from its retained timestamp minus 108,289 ms. The selected snapshots run from +1.017 to +98.491 s. They include both restarted outgoing workers and omit the final portion of settlement. Do not add the overlapping h497 service clock.
* The installed [recovery sequence](https://github.com/MontrealAI/CRYPTOGENESIS/blob/439d33f6523276afc993f60080967ae249e5d098/qualification/committee_rotation_campaign.py#L261-L301) records h500 retention, stops the provider, injects the fault, starts the timer, starts the returning worker and waits for the tip. It restarts the provider only after recovery. The new worker generation was present in the scan starting +0.501 s after retention, which finished by +1.704 s. This bounds timer origin to between retention and +1.704 s. The 30 s deadline therefore falls between the reads in scans starting +27.956 s (next scan +28.955 s) and +32.413 s. CPU counters are sampled, not exact event timestamps.
* The scan at +67.775 s finished by +68.956 s, before even the earliest possible completion at +70.100 s. The replacement provider first appeared at +70.774 s. Profile wall-minus-monotonic offset varied by 1 ms over the selected trace. The analysis allows 10 ms clearance around the deadline. It does not recover device writes, exact time runnable, blocked time or export peak.

**Next measurement for Scale.** Exercise the actual parked role at h498 with the unavailable provider, corrupt page and two missing seals. Measure CPU through local opening, independent signature verification, alternate retrieval and reporting while the other workers remain active. The isolated [complete h500 index](../a3-controls/README.md) has no two-seal gap. Compare absolute CPU and wall times under contention. Keep the 30 s recovery and 100 s settlement clocks, independent verification, journals, quorum and full convergence. Runtime / Capacity still needs measured full-stage and independent reader headroom before a fresh 250.

## Reproduce without signers

Use the original restored public root with its externally pinned inventory. The reader checks every indexed byte before processing the profile. It never modifies the input. From the research checkout run

```sh
set -eu
p=scripts/scale_test/receipts/a3-capacity
"$engine" -IB "$p/test_phase_cost.py"
"$engine" -IB "$p/phase_cost.py" "$ev/public" > "$ev/phase-check.json"
cmp "$p/phase-cost.json" "$ev/phase-check.json"
```

[Result](phase-cost.json) SHA-256 `17aded15268c9ac3a402ba9060b93ac7fac9d6d4d2ab56b99f11287ed33bb92c`.
