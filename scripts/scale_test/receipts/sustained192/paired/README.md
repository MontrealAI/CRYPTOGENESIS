# 192 eligible TEST validators on one machine

**HOLD · no admitted reservation, 0/9 histories started, 0/63 scored windows.** The [registration](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7657402867) and [prior evidence](../README.md) stand. This supplement prepares the registered comparison. It supplies no new performance estimates. Preserve 2 × 96 as the higher-demand TEST lead, 4 × 48 as cost challenger and 3 × 64 as a full arm. Leave both settings governed. The prior 939.32, 950.56 and 759.46 ms observations remain adverse.

## Capacity decision

Codex Capacity and an existing host owner need to authenticate one noncompeting C$0 Linux allocation through all nine histories, recovery and archive retention. The prior isolated runs summed to 24,320.549 s. Adding nine 30 s idle intervals gives **6 h 49 min 51 s**, rounded to a second. Three times the slowest observed duration for each layout plus idle gives **7 h 7 min 59 s**. Both are sizing calculations using [prior wall times](../isolated/histories.csv), excluding provisioning and failure margin. An eight-hour reservation is a planning target, not a guaranteed completion time. The prior largest single public history was 1,121,822,852 bytes. Check available space again before each arm. Allow extra for evidence retained after a failure.

A standard [hosted job is capped at six hours](https://docs.github.com/en/actions/reference/limits). Separate [hosted jobs](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners) cannot secure this same machine. The current workspace has no verified reservation and cannot expose sibling topology and throttling data. Free space on another volume would not establish exclusive access. No hosted dispatch, Ubuntu benchmark use, operator instruction or reservation was made. The 2 × 49 pilot has priority. No funded-Job, intersite, live duty, independent recovery or 10,000-active TEST credit.

## Inputs and treatment

[Exact schedule and route commitments](inputs/schedule.json) · [Planning data](inputs/sizing.json) · [Checksums](SHA256SUMS)

The baseline is [6d5db004](https://github.com/MontrealAI/CRYPTOGENESIS/commit/6d5db004a9df6e901fcf1d9005918bf21ef171e6), application source `dd3a02d47cf9264dace8f2a4a88e4410a4f03cb1`. The installed wheel and provider must match [the previous pins](../README.md#identities-and-replay) and all 922 payloads must agree. Keep the interpreter, durable disk, quota, installed packages and signing rules fixed.

| Trace | First | Second | Third |
| --- | --- | --- | --- |
| sustained192-same-J | 2 × 96 | 3 × 64 | 4 × 48 |
| sustained192-same-K | 3 × 64 | 4 × 48 | 2 × 96 |
| sustained192-same-L | 4 × 48 | 2 × 96 | 3 × 64 |

The baseline named roles by pool and seat, so only 96 role labels coincided across layouts. The adapter partitions one fixed roster v000 through v191 into consecutive groups. It checks the application-derived operator ID for each role. The same TEST identities mean matching logical roles and operators. Each history generates its own dual-family signing keys, journals, transport and chain. The verifier rejects repeated public key fingerprints or chain IDs. Signing material stays in private disposable memory. The original runner and signed application are unchanged. The adapter sets the role partition, seed and CPU, inserts the idle sample after setup and records additional observations. The installed runtime performs the original verified duty, lifecycle, conservation and cold replay checks.

Each timed cell follows 12 fully drained warmups. Offer the fixed mix at the aggregate rate through the inclusive N/rate cutoff, then drain fully and reconcile. Pay once per completed payment, including all three legs for a cross-pool transfer. Late work gets no on-time credit. Durations below are rounded for display.

| Order | Cross share | Offers/s | Timed payments | Seconds |
| --- | --- | --- | --- | --- |
| 1 | 50% | 1.25 | 200 | 160.000 |
| 2 | 25% | 1.75 | 400 | 228.571 |
| 3 | 75% | 1.125 | 400 | 355.556 |
| 4 | 50% | 1.50 | 200 | 133.333 |
| 5 | 25% | 2.00 | 400 | 200.000 |
| 6 | 75% | 1.25 | 400 | 320.000 |
| 7 | 75% | 1.375 | 400 | 290.909 |

## Reproduce the unscored checks

Run at this evidence commit from the repository root. The offline rebuild requires Linux x86-64, Python with setuptools 84.2.1 available, libsodium and pinned libcrypto. Verification here used Python 3.12.16. This does not start any measured history.

```bash
set -euo pipefail
base=scripts/scale_test/receipts/sustained192/paired
work=$(mktemp -d)
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export MALLOC_ARENA_MAX=2 SOURCE_DATE_EPOCH=1797021921
python -m venv "$work/env"
(umask 022 && python -I -m pip wheel --no-index --no-deps --no-build-isolation -w "$work" .)
py=$work/env/bin/python
wheel=$work/cryptogenesis_omega-1.1.0-py3-none-any.whl
echo "c09137962b68832db7b1df7fdb341433a07aa14a9cdca9826e9a9bd4a6cd1bc9  $wheel" | sha256sum -c -
"$py" -I -m pip install --no-index --no-deps "$wheel"
sha256sum -c "$base/SHA256SUMS"
"$py" -IB scripts/scale_test/paired192_inputs.py "$wheel" "$work/inputs"
diff -r "$base/inputs" "$work/inputs"
"$py" -B -m unittest tests.test_paired192 tests.test_sustained_compare tests.test_sustained_192 tests.test_busy_192 tests.test_busy_archive tests.test_pool_benchmark
```

## Execution after approval only

Use one authorized Linux host with cgroup v2 CPU counters, CPU sibling topology, a temperature input in millidegrees Celsius, private memory-backed /dev/shm and the same durable application disk for all arms. Keep one fixed logical CPU for the application with its physical siblings quiet. Use another physical core to sample load, sibling ticks, temperature and throttling. Each arm has a 1,536 MiB address-space limit. Maintain more than 2 GiB of free work disk and 512 MiB of free private scratch. Hold other jobs away from the reserved resources. Operator and host identities, paths, original approval and raw infrastructure details stay private.

From the verified shell, the owner can obtain a placement digest without signing or running any workload. The disk variable names the private work directory. The CPU variable is its assigned logical CPU number.

```bash
"$py" -IB scripts/scale_test/paired192_host.py inspect "$disk" "$cpu"
```

The operator must verify the actual reservation through the existing protected channel. Its private JSON uses integer Unix seconds `start` and `end`, integer `cpu` and `monitor`, the inspected `binding`, the committed `schedule` SHA-256, integer `incremental_CAD` equal to zero and true booleans `offline_TEST_only`, `dedicated` and `quiet_siblings`. Supply the independently verified digest of that exact receipt. A hash only checks byte identity. It cannot establish authority, site independence or ownership. The code neither books capacity nor verifies an owner's identity.

After admission, use an unused private output path, the same work directory, and the authorized sensor file. Run one controller. Any interruption or changed placement retains the incomplete attempt and blocks scoring. No automatic restart, selective rerun or substitute runner.

```bash
"$py" -IB scripts/scale_test/paired192_host.py run "$wheel" "$disk" "$out" "$sensor" "$reservation" "$verified_receipt_sha256"
```

Review every arm and the complete monitor logs against the allocation before approving the manifest digest. Check background utilization, CPU siblings, thermal state, throttling, disk interference and reservation coverage. Keep interference or missing telemetry as HOLD. The replay refuses throttle-count increases or a telemetry gap over three seconds with one-second sampling. A missing optional core thermal counter is reported separately. Keep the provider and exact controller hashes. The controller stores only timing, telemetry, public commitments and redacted application receipts. A fresh signed execution is required to reproduce native history. Never transfer signing material.

```bash
"$py" -IB scripts/scale_test/paired192_report.py "$out" "$reviewed_manifest_sha256" "$tables"
```

## Interpret the outputs

- Read `windows.csv` using **guarded**. Require the original pass limits, every individual block at most 750 ms, cross-pool p99 at most 2 s, no more than one pending and no queue increase over both halves. All CPU through drain and reconciliation must fit the window. A single miss prevents a higher step from restoring eligibility. Proof and relay work are included. Writes include warmup and drain. Application writes reflect Linux process accounting. Sync delays are individually timed.
- `histories.csv` separates setup, quiescent CPU, service, drain, reconciliation, recovery and total application CPU. Idle is the 30 s quiescent in-process harness sample. It does not represent a live validator fleet. `legs.csv` and any `over750.csv` retain timing detail. `steps.csv` shows guarded passes and the layouts that passed every step through the given rate on J, K and L.
- `pairs.csv` gives percent savings of the left layout relative to the right. Require at least 5% on **every** pair on both CPU measures, after allowing for cutoff lag, with no fewer on-time outcomes. Compare eligible layouts only. A sole survivor can lead capacity without establishing cost superiority. No live promotion follows.
- `modeled.csv` compares equal on-time volume per paired seed using the slower observed timely rate. The cost difference after N payments equals the setup difference plus N times the charged per-payment difference, left minus right. A positive crossover exists only when signs oppose. Divide its volume by the matched rate to estimate active time. The 1, 8, 24 and 168 hour projections assume constant observed cost and one setup. Idle intervals and recovery frequency are separate terms for operators. Larger histories may change service cost. No crossover is currently measured.

No configuration change, release, financial activation or change to either signature family is authorized.
