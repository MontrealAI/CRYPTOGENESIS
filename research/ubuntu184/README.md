# #184 · U1 seven-identity calibration kit

**HOLD before Ubuntu calibration.** No new runtime measurements. The package extends [U1](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7655353733) at `6a893e8afcb88480c5bb304a9f0d448e347152d1` and preserves its comparison order and all existing evidence. The new files are confined to this directory. No CI, production, incumbent, validator campaign, monetary or release action.

| Active identities | Matched stacks proposed | Best-supported | First unresolved condition |
|---|---|---|---|
| 7 | 1, 2, 4, 7 unmeasured | Unmeasured | Approved Ubuntu SSD and quiet common allocation |
| 25 | 1, 2, 4, 7 unmeasured | Unmeasured | Interpretable calibration on both systems |
| 37 | 1, 2, 4, 7 unmeasured | Unmeasured | Prior rung and exact installed layout |
| 64 | 1, 2, 4, 7 unmeasured | Unmeasured | Prior rung and exact installed layout |
| 100 | 1, 2, 4, 7 unmeasured | Unmeasured | Prior rung and exact installed layout |

Zero scored repeats. Zero runtime failures inferred. A host rejection proves no performance limit. [screening.json](screening.json) is a refusal on a separate Debian development filesystem. No measurements of the target workstation are available. Capacity and winners remain unknown. Single-host TEST carries no independent-site or 10,000-active TEST launch credit.

## What was checked

* [Historical seven](native_result.json) replays an original [smoke archive](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/48978220649/artifacts/16618525921), SHA-256 `638e6f38d7d2d0bdd9f0004aed3fb46404233a4559298a737ec98a7070e840c0`. Replayed through h47. During h15–44 all seven workers were observed synchronized, with 174 assigned, 174 performed, 144 certificate inclusions, zero missing application duties. Seat 6 performed 15 and appeared once. Three heights used 3/4 and 27 used 5/6. This is a rotating historical workload.
* [Historical summary checks](controls.json) rederive eight [W1 pairings](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7654557043), three CPU totals, and the [first](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653460108) and [repeat](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7655198974) 100-identity assignment and inclusion totals from public terminal records. The 100 reports each show 1,578/1,578 duties and 1,262 included votes. These are fingerprint, report and GitHub metadata checks only. Neither large ZIP was replayed here. The [interrupted W2](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7655209020) stays excluded.
* [Tests](tests.log) include generated private launchers, endpoint fixtures, pending actor scheduling, unresolved votes, finality timing, payout/refund separation, namespace and volume guards, faults and keyless inventory controls. No end-to-end launch was possible. An initial staging test failed to resolve the allocation file through a symlink and the first accounting test duplicated a phase field. Both were corrected before the recorded run. An earlier host probe lacked interface permissions. It now refuses readiness in that case. A separate native fixture probe lacked Wasmtime and earned no runtime credit.

## Reproduce offline

Use a full checkout of the linked research commit. From this directory with Python 3.12 on Linux, run the following. The first command needs only standard-library Python plus ordinary shell utilities. The second additionally needs the original pinned ZIP and a compatible OpenSSL 3.5+ provider. Use the absolute file path. Each command independently runs the base checks.

```bash
bash verify.sh
bash verify.sh "$SMOKE_ZIP"
python3 -B ladder.py payment --repeat 1 --step 0
python3 -B ladder.py job --repeat 2 --step 1
python3 -B ladder.py refund --pilot
```

[SHA256SUMS](SHA256SUMS) covers this directory's published files except itself. [historical/github.json](historical/github.json) identifies the original run, job and archive digests. [matrix.json](matrix.json) commits the 25 prospective U1 cells, three alternating repeat orders and common offer traces. Trace hashes cover compact sorted JSON **without** the CLI newline. They are workload commitments, never measurements.

## Seven-identity pilot only

The pilot deliberately exposes different stack layouts for calibration. Comparing them as a matched cell is **NOT COMPARABLE**. A user-facing endpoint, a signer process and a full state service are different units.

| Lead | Calibration layout and proof boundary |
|---|---|
| SOVEREIGN runtime | [native_pilot.py](native_pilot.py) uses stock LiveNetwork, 7 full peer processes, each with its own embedded signing, consensus and state, private mTLS, one controller and separate ledger reader in the driver. Five-of-seven sustained finality requires both ML-DSA-65 and SLH-DSA-SHA2-128f. Each replay checks signed transactions, certificates, fee and escrow model and signed application outboxes. Unavailable journals are unknown unless inclusion proves performance. Idle status and per-height PID samples alone give no active credit. |
| Ethereum runtime | [eth_pilot.py](eth_pilot.py) uses 7 equal-balance identities on one Geth EL, one Lighthouse CL and one VC, local slashing protection, one controller and proof reader. Private 184184 Fulu/Osaka, 2-second slots, 32 slots per epoch. Deployment must finalize. EL receipts, signatures, fee-adjusted balances, Job storage and ancestry are checked. The reader trusts the observed non-optimistic CL/EL checkpoint agreement. It does not independently execute Casper or verify BLS or full SSZ bodies. Unincluded duties need signer-side records. |
| Harness and host | [pilot.py](pilot.py) serializes runs on one approved root. [host.py](host.py) checks Ubuntu, volume, private loopback, an existing unprivileged cgroup v2 budget and initial contention. It samples the whole cgroup including the supervisor, clients, driver and readers. No external services or additional administrators in the pilot. |
| Independent technical readback | [controls.py](controls.py), [sovereign.py](sovereign.py) and [replay.py](replay.py) are separate checks. Both pilots and the technical review remain under one administration. No independent-site acceptance. |

The W1 combined-read class explicitly requires four peers. The W1 stock seven-peer path avoids changing that restriction. [ethereum.py](ethereum.py) can generate the pinned W1 one-stack launcher and gate for all five counts. Generation alone establishes no live client support. Seven full native peers and one Ethereum stack do not answer the fixed-topology question. Production and the historical shared-proof build are unchanged.

### On the approved host

Use only an existing authorized, quiet Ubuntu x86-64 reservation and a separate operator-approved SSD directory. Keep the model volume, downloader and incumbents out of the scope. The harness uses loopback only. It does not provision the host or change existing services. It never locates an archive by scanning files. A direct nonrotating device check and an approximate archive-size exclusion are secondary safeguards. The operator identifies the actual device. Layered or opaque storage needs a verified physical mapping before use.

Use a clean W1 environment prepared offline from [the W1 build recipe](../workload184/REPRODUCE.md), the exact [package list](../workload184/requirements.txt), the installed **stock** wheel in both arms, pinned libcrypto, working OpenSSL command and libsodium. Use the requirements file for Python versions. The pinned W1 [client inputs](../workload184/ETHEREUM.md) and [launcher executable hashes](../workload184/eth_net.py) apply. Keep checkout and runtime dependencies immutable. Pilot choices below are proposed research settings, subject to the actual host preflight.

| Input | Pin or proposed pilot setting |
|---|---|
| Stock source | `55d8691a3b3eac7fdc893663ed95960fa90479b8` |
| Wheel SHA-256 | `ec447044f2d52266fec00bec36da96ec6883fe86e890be6014714f3a46559c1c` |
| CRYPTOGENESIS_BUNDLED_LIBCRYPTO SHA-256 | `95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab` |
| Job artifact SHA-256 | `dde8bd2fea1e1110992814b771be073f4b8a8b4a349c5eea8b61f106e6c71098` |
| CPU and memory | Same four logical CPUs and four-core quota, 8 GiB memory.max, zero swap. Fresh scope with only the foreground Python process at entry. |
| Disk | At least 50 GiB free at each start. Stop at 12 GiB remaining or 32 GiB filesystem growth, whichever comes first. Stop at 256 GiB cgroup writes. |
| Network | Fresh loopback-only namespace, same local link limits, 128 GiB TX stop. No public peers. |
| Noise | 30-second initial check, postpone above 5% background CPU busy or 2% aggregate I/O pressure. Check ongoing host CPU and I/O pressure samples against external activity. Retain and exclude contaminated runs. Never pause the downloader. |

The supervisor samples every 250 ms and stops its own new process group on limit breach or a 30-minute pilot timeout. These are sampled guards. Use the same enforced host storage and bandwidth limits for each arm. The supervisor cannot authenticate a reservation, enforce external quotas, or prove isolation on its own. Volume deltas cover the filesystem. Block accounting is cgroup io.stat and may lag writeback. Loopback TX is counted once. Peak memory is cgroup memory.peak. Preserve whole-scope counters and per-phase deltas.

Inside each fresh scope, the exact commands below take operator-supplied absolute paths. Use the same host, core set, link policy and SSD root every time. Each invocation is separate. Review both payment attempts before continuing to Jobs, then refunds.

```bash
python3 -I -B host.py "$APPROVED_SSD_WORKSPACE" --scope
python3 -I -B pilot.py sovereign payment "$APPROVED_SSD_WORKSPACE" "$STOCK_WHEEL"
python3 -I -B pilot.py ethereum payment "$APPROVED_SSD_WORKSPACE" "$ETH_BINS"
python3 -I -B pilot.py ethereum job "$APPROVED_SSD_WORKSPACE" "$ETH_BINS"
python3 -I -B pilot.py sovereign job "$APPROVED_SSD_WORKSPACE" "$STOCK_WHEEL"
python3 -I -B pilot.py sovereign refund "$APPROVED_SSD_WORKSPACE" "$STOCK_WHEEL"
python3 -I -B pilot.py ethereum refund "$APPROVED_SSD_WORKSPACE" "$ETH_BINS"
```

Each fresh run starts with provisioning, sync and a 64-second idle observation. Service lasts 64 seconds and drain up to 300 seconds. The payment trace has 34 scheduled offers one second apart with two alternating actors. Jobs and worker-authorized refunds each use one separate offer. The [W1 outcome definition](../workload184/EQUIVALENCE.md) applies. Only worker payout earns Job credit. Native permits one current nonce per actor. Ethereum overlaps receipts and checks finality after the dispatch interval. This short pilot tests plumbing and cannot establish comparative latency or capacity.

The printed run directory is private. Keep failed attempts intact. Never upload a workspace, signer directory, journals, actor keys, configuration secrets or raw operator logs. The supervisor emits a file allowlist in `keyless.json` for a completed pilot. Review the designated files for disclosure before copying only those paths and the index into a fresh keyless folder. Pin the printed inventory digest outside the bundle. A separate reader in the pinned environment can run the following.

```bash
python3 -I -B replay.py "$KEYLESS_FOLDER" "$KEYLESS_SHA256"
```

Unsigned timing, machine identity, power and checkpoint observations need separate provenance. No default success classification exists for an unverified transcript.

## What still separates calibration from a scored run

1. Confirm both installed pilots and recipient replays on the authorized host. Retain every refusal and interruption. Verify continuously overlapping attendance and full protocol windows, including proposal, attestation, aggregation, sync and native round duties where assigned. Derive assigned, performed, included, missed and unresolved counts independently. An eligible pool is distinct from its current voting committee. Require every counted identity to perform assigned duties. Unresolved coverage cannot qualify.
2. Qualify actual deployment adapters for each feasible combination. At fixed logical stacks vary identities. At fixed identities vary stacks. Inventory every service, signer, state replica, shared proof store, observer and administrative domain. Keep one common administrator. Freeze qualified tuning before best-supported runs. Unsupported equivalence is NOT COMPARABLE. The current drivers cover only unscored seven-identity calibration. Scaled deployments, fixed-stack native multi-identity operation and multi-stack Ethereum remain open.
3. Pin builds, initial state commitments, fresh chain identifiers, load steps, fault schedule, resource bounds and pass limits prospectively after calibration. The proposed longer traces have 1,024-second offer windows and three fresh matched repeats. Start payments at 1/8 per second and Jobs at 1/32 per second, doubling separately. The matrix commits five initial levels. Extend prospectively if no limit binds. Report a lower bound until a failure is observed. Run one arm at a time, alternating order per cell. Never reuse a partly drained history. Compare common loads only.
4. Count one verified outcome per scheduled ID. Proposed offer-to-verification deadlines are 240 seconds for payments and 270 for Jobs. Report on-time in-window count divided by window duration, deadline-valid drain separately, late, unresolved, nearest-rank p95/p99, backlog at cutoff and after drain. Divide service plus drain CPU by all deadline-valid outcomes. Report startup, idle, recovery and whole-campaign costs separately. Check comparable finality-phase backlog samples with U1. Require exact role, fee, escrow and supply reconciliation, no duplicates, no outstanding work after drain, no growing backlog, no deadline or resource breach and three passing repeats. Preserve the first binding failure and all raw repeats. Independent readback must establish each scored repeat.
5. Exercise restart, degraded voting and below-quorum outage on disposable TEST processes only. Verify actual eligible voting weights for each interval, both signature families, retained signing journals, Ethereum slashing protection and unchanged checkpoint ancestry. For equal full rosters only, the proposed below-quorum unavailable counts are 3, 9, 13, 22 and 34. Recompute on every committee or weight change. Compare actual fractions and split incompatible cases. Hold across sufficient protocol opportunities for new finality, distinguish old checkpoint visibility from new work and check every newly certified block or checkpoint for unsafe progress. [faults.py](faults.py) checks arithmetic for a complete independently replayed outcome trace. It cannot induce a fault or prove completeness. Measure restoration to readiness and first newly offered and finalized outcome. Live fault execution and independent verification remain open.
