# Joint TEST pool screen · December 12, 2026

**Use 2 × 49 as a starting TEST control only.** Hold the voting policy fixed at five seats and four votes after the existing four-founder, five-seat and disjoint four-seat transitions. Keep the independent pilot on its own path. All live workload decisions remain open. This screen confers no deployment, financial, release or 10,000-validator credit.

[Prospective design](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7652998289) · [Redacted measurements and CSVs](joint-screen.zip) · [Separate full 2 × 49 offline control](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653128059)

## What the signed diagnostics can distinguish

**All 22 signed diagnostic cases completed.** The 133 measurement windows offered 670 payments. Of those, 599 closed inside their windows and 71 closed during drain. All 71 misses were in load sweeps. No late completion received throughput credit. The 11,772 verified fixture duties across 54 pool histories confer zero concurrent validator credit.

Every federation cleared all eight offers in each traffic mix at one payment per second. At 49 members per pool, moving from two to four pools added no completions at this load. It raised total campaign CPU and the subsequent move to eight increased it again. This includes more setup, committee work and replay. In the exact 192-member comparison, the mixed payment window CPU ranges overlap across all three layouts. One shared serial verifier cannot measure the benefit of genuinely parallel hosts.

Each cross-pool payment needs one reservation, one destination decision and one final source closure. Count the closure once. Each local payment requires one certified transfer. The sweep checks for queue accumulation as well as late completions. At two mixed offers per second the one-core budget was under pressure even with the verifier in process.

### Fixed pool size and matched seed A

Only the four local offers are comparable across the single-pool boundary. The multi-pool cases also ran identical three-mix traces and a mixed load sweep. Campaign CPU includes enrollment, preflight, transfers, relay, proof checking and fresh replay. Logical workspace includes private disposable fixture inputs, which were destroyed.

| Pools × members | Local closed | Mixed closed | Full CPU-s | Δ CPU-s | Peak process MiB | Workspace MB | Keyless replay s |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 × 49 | 4/4 | n/a | 70.5 | — | 42.9 | 95.2 | 6.53 |
| 2 × 49 | 4/4 | 8/8 | 163.7 | — | 46.9 | 209.1 | 8.40 |
| 4 × 49 | 4/4 | 8/8 | 301.6 | +137.8 | 55.4 | 396.0 | 17.20 |
| 8 × 49 | 4/4 | 8/8 | 586.3 | +284.7 | 72.6 | 770.0 | 32.40 |

### Fixed and near-fixed population

Medians with min–max where repeated values differ. The approximate comparison spans 192 to 200 identities. Use seed A in `contrasts.csv` for its matched comparison. The exact 192 group was repeated with A, B and C. At two mixed offers per second the three layouts closed identical counts on each shared seed (3, 2, 3 out of 4). The boundary count varied by seed and showed no separation by grouping. One administration simulated all domains in each case.

| Pools × members | Total | Runs | Mixed closed/s | Mixed CPU-s per window | Full CPU-s | Replay s |
|---|---:|---:|---:|---:|---:|---:|
| 2 × 100 | 200 | 1 | 1.000 | 4.71 | 245.5 | 13.71 |
| 3 × 64 | 192 | 3 | 1.000 | 4.48 (4.44–4.66) | 271.6 (270.1–271.8) | 14.57 (14.02–15.47) |
| 4 × 49 | 196 | 1 | 1.000 | 4.52 | 301.6 | 17.20 |
| 2 × 96 | 192 | 3 | 1.000 | 4.66 (4.39–4.69) | 241.0 (238.2–248.4) | 13.80 (12.94–14.05) |
| 4 × 48 | 192 | 3 | 1.000 | 4.43 (4.39–4.60) | 304.1 (299.8–305.2) | 16.99 (16.60–17.00) |

### Local and cross-pool work by traffic mix

Each run offers eight payments at fixed one-second intervals over eight seconds. Counts per CPU-hour are rates computed from short observations. Both columns divide by the **same** service CPU time including signing, proof publication, relay verification and draining. The per-run CSV also gives total campaign rates. Values below are medians with ranges for repeated cases. WAN measurements are unavailable. The relay column measures serialized application records per drained payment.

| Pools × members | Local / cross offered | Local per CPU-h | Cross per CPU-h | Closed/s | End backlog | Relay kB |
|---|---:|---:|---:|---:|---:|---:|
| 2 × 49 | 6 / 2 | 6092 (5692–6371) | 2031 (1897–2124) | 1.000 | 0 | 206.5 |
| 2 × 49 | 4 / 4 | 3100 (3037–3203) | 3100 (3037–3203) | 1.000 | 0 | 275.6 |
| 2 × 49 | 2 / 6 | 1271 (1262–1333) | 3814 (3785–3999) | 1.000 | 0 | 344.7 |
| 4 × 49 | 6 / 2 | 6551 | 2184 | 1.000 | 0 | 206.5 |
| 4 × 49 | 4 / 4 | 3187 | 3187 | 1.000 | 0 | 275.6 |
| 4 × 49 | 2 / 6 | 1294 | 3883 | 1.000 | 0 | 344.7 |
| 8 × 49 | 6 / 2 | 5897 | 1966 | 1.000 | 0 | 206.5 |
| 8 × 49 | 4 / 4 | 2884 | 2884 | 1.000 | 0 | 275.6 |
| 8 × 49 | 2 / 6 | 1209 | 3628 | 1.000 | 0 | 344.7 |
| 2 × 100 | 6 / 2 | 6384 | 2128 | 1.000 | 0 | 206.5 |
| 2 × 100 | 4 / 4 | 3057 | 3057 | 1.000 | 0 | 275.6 |
| 2 × 100 | 2 / 6 | 1298 | 3895 | 1.000 | 0 | 344.7 |
| 2 × 96 | 6 / 2 | 6162 (5999–6171) | 2054 (2000–2057) | 1.000 | 0 | 206.5 |
| 2 × 96 | 4 / 4 | 3091 (3073–3282) | 3091 (3073–3282) | 1.000 | 0 | 275.6 |
| 2 × 96 | 2 / 6 | 1287 (1245–1297) | 3862 (3734–3892) | 1.000 | 0 | 344.7 |
| 3 × 64 | 6 / 2 | 6104 (5770–6105) | 2035 (1923–2035) | 1.000 | 0 | 206.5 |
| 3 × 64 | 4 / 4 | 3215 (3087–3246) | 3215 (3087–3246) | 1.000 | 0 | 275.6 |
| 3 × 64 | 2 / 6 | 1297 (1237–1303) | 3891 (3712–3909) | 1.000 | 0 | 344.7 |
| 4 × 48 | 6 / 2 | 6402 (6210–6584) | 2134 (2070–2195) | 1.000 | 0 | 206.5 |
| 4 × 48 | 4 / 4 | 3248 (3130–3277) | 3248 (3130–3277) | 1.000 | 0 | 275.6 |
| 4 × 48 | 2 / 6 | 1235 (1229–1306) | 3705 (3687–3918) | 1.000 | 0 | 344.7 |

### Queue growth and the first observed constraint

The table covers all multi-pool diagnostics. Each sweep step has four mixed payments. The 1/s row uses the separate eight-payment mixed control. These are short, fixed-arrival bursts, with full draining before the next window. The final arrival can miss the boundary even below saturation. CPU demand is total work consumed through drain divided by the offered interval. More than one core of demand exceeds the pinned CPU budget. Peak throughput and a sustained crossover still require longer windows on independently administered sites.

| Mixed offers/s | Runs with pending work | Closed/s | Pending/s | Cores required for observed work | Median p95 / p99 block ms | Median p95 / p99 settlement ms |
|---|---:|---:|---:|---:|---:|---:|
| 0.5 | 0/15 | 0.500 | 0.00 | 0.28 (0.27–0.30) | 284 / 284 | 845 / 845 |
| 1 | 0/15 | 1.000 | 0.00 | 0.58 (0.55–0.62) | 296 / 296 | 908 / 908 |
| 2 | 15/15 | 1.500 (1.000–1.500) | 0.50 (0.50–1.00) | 1.14 (1.04–1.22) | 285 / 285 | 1189 / 1189 |
| 4 | 15/15 | 1.000 | 3.00 | 2.24 (2.12–2.46) | 279 / 279 | 1492 / 1492 |

### One-pool population screen

A single domain cannot offer a cross-domain payment. All seven standalone cases ran on seed A and completed both local payments at 2/s. At 4/s one of two remained outstanding at the boundary in each case. No live population is certified by the test.

| Members | Local rate at 1/s per CPU-h | Full CPU-s | Workspace MB | Replay s | Synthetic full-coverage epoch |
|---|---:|---:|---:|---:|---:|
| 32 | 12860 | 56.5 | 78.7 | 5.69 | 9 |
| 48 | 12382 | 69.2 | 94.1 | 6.45 | 12 |
| 49 | 12460 | 70.5 | 95.2 | 6.53 | 12 |
| 64 | 14112 | 81.2 | 109.4 | 7.83 | 15 |
| 80 | 12685 | 93.2 | 124.4 | 9.53 | 19 |
| 96 | 13581 | 107.1 | 139.4 | 10.14 | 22 |
| 100 | 13278 | 106.4 | 143.1 | 10.15 | 23 |
## Measurement and limits

* **Schedules** use the installed registry and proof checker on synthetic public commitments. All 25 configurations × three seeds covered all members across 258 pool schedules, 160 epochs, 316 duty heights and 1,578 planned duties per pool. The first implementation rejected a tuple in canonical JSON before emitting any case. Encoding the same ranks as a list fixed serialization. Two complete executions then matched byte for byte.
* **Signed TEST diagnostics** used disposable native committees on the same installed wheel. There were 14 discovery cases and eight repeats, with zero operator launches or authenticated sites. Each case used one administrator, one harness process and synthetic operator labels. The three seeds `joint184-v1-A`, `joint184-v1-B` and `joint184-v1-C` fix offer order and election inputs. The 24-epoch, 44-height diagnostic verifies 218 application duties per pool. Governance enrolls members, the second handoff is disjoint, a short certificate is refused and a paid role exits with its TLS leaf fenced. Subquorum rejection is a unit-level control. Actual concurrent halt, cold restart fencing, credentials in live custody and site loss need independent evidence.
* **Lifecycle** withholds foreign proofs. For each link 17 and 3 TEST stay pending, reconnect permits one settlement and a separate certified refund, and four duplicate attempts are rejected. Reconciliation requires 1,000 TEST per fixture pool, zero unresolved balances and matching signer-free reconstructed state. After the exit, load tests measure the resulting five-seat committee, with one fewer eligible member. They do not measure rotation throughput during user traffic. The reported population is the original duty population. Raw private state and temporary seals are discarded. The archive retains schedule, vote, public inventory and terminal commitments plus time samples. It supports arithmetic checks and fresh reproduction. A separate witness must verify future live archives.
* **Counters** use monotonic time and process plus completed-child CPU. Workload CPU includes late work. Campaign CPU includes setup through inventory. The shared relay processes every certified block once for multi-pool cells. CPU and memory are for this implementation only. No physical network, independent operators, independent witness or live backup service ran. Peak process RSS excludes tmpfs and child RSS. Workspace and growth measure logical file bytes on tmpfs. No physical disk or WAN estimate is implied. Single-pool recovery replays seals, while federation recovery replays certified native blocks through the causal index.
* **Latency** uses nearest rank across all completions including drain. Block times span local collection through proof publication. Settlement times run from scheduled arrival to verified closure and include queueing. At these sample counts many p95/p99 values equal the maximum. Counts exclude lifecycle transfers, reserve legs, unclosed claims, refunds and late completions. Distinct fixtures and entropy roots prevent cross-run identity credit.
* **First constraint** is listed per run in `windows.csv`. An offer-limited run leaves the upper bound unresolved. The single-process design serializes service. The data cannot locate a distributed optimum or prove which provider or service saturates first on real sites. The report includes each window ending with backlog. Workloads ran in the same order in each case, so state growth and order effects can influence results.

## Operating decision and next experiment

Keep both dimensions in a governed run plan. Use 2 × 49 only as the initial two-domain TEST reference once authorized, with the existing 160-epoch policy. First prove each shortlisted standalone size on the identical installed build. Obtain independent proof for each prior stage before climbing its ladder. Native three-domain fixtures work offline. The existing live admission ladder does not admit a three-pool step. Require reviewed stage support before using it live.

Compare 2 × 96, 3 × 64 and 4 × 48 at equal 192 after those gates. Test aggregate mixed loads of 1.25, 1.5 and 1.75 per second around the diagnostic bracket, then adapt to the actual live bracket. Use a warm-up, fixed long measurement and drain, loads that keep every domain busy, paired fresh seeds and balanced run order. Pin actual site and operator concentration, clock margins, network and full service budgets, faults and latency thresholds in advance. Keep a separate fixed-per-pool provisioning experiment to distinguish parallel capacity from grouping. Include all host work, independent replay, proof verification, custody, witness, relays and archive services in accounting. Use new approved TEST fixtures with sufficient prefunded transfers to sustain those windows without altering fees or issuance.

**Add** pools only if independent evidence shows positive incremental verified throughput under comparable offered demand and an efficiency gain outside paired variability, within tail latency, backlog, concentration, recovery and resource limits. Stop when throughput is flat or its percentage gain fails to exceed all-in CPU growth. **Resize** at fixed count when enrollment, coverage, concentration or recovery binds. Repeat both comparisons around the current point before adopting a change. Neither choice is automatic.

The host owners and TEST operators owe separate, overlapping C$0 allocations for slots 0 and 1 through recovery. For the 49-member pilot, the current planning figures per slot are 6.3 cores, 4 GiB PSS and at least 7,058,329,600 workspace bytes before support reserves. The short offline RSS and replay times cannot size a live host. Site leads owe distinct administration and operator acceptance, custodians owe roster-bound exclusive signer, journal and storage control, and the separate witness owes both chain approvals and independent replay. See [the current intake](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653128059). No authenticated individual assignment is inferred.

## Reproduce and audit

Linux x86-64, Python 3.12.16, setuptools 84.2.1, OpenSSL 3.5.10, AMD EPYC 9V74, one pinned logical CPU per signed case, at most seven cases concurrently. Shared host, no CPU isolation guarantee. Address space cap 1.5 GiB per case, 256 MiB free temporary-space floor. Incremental cost C$0. Use an existing compatible local installation. No provisioning or workflow is invoked.

* Installed base `dd3a02d47cf9264dace8f2a4a88e4410a4f03cb1`, tree `1b6a67e850477e08d5848449e467cf91eb17f7ce`
* Wheel SHA-256 `c09137962b68832db7b1df7fdb341433a07aa14a9cdca9826e9a9bd4a6cd1bc9` with all 922 installed payload files checked
* Provider SHA-256 `95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab`
* Discovery federations [971c7c5](https://github.com/MontrealAI/CRYPTOGENESIS/commit/971c7c522ddd0178754dd1e89fd4081385938280). Standalone and repeat harness [17b130c](https://github.com/MontrealAI/CRYPTOGENESIS/commit/17b130c385b2e0dc1bcb5d0996d40dbbb4463a2d) adds the existing standalone coverage domain. Federation behavior and installed bytes unchanged. The matrix launcher automates the same per-case commands used here.
* Schedule SHA-256 `8b4883b639a8b6a27a5ecc5e384a2a546c375cdd903e214bc3cc0cae09330b91`
* Archive SHA-256 `64f7c97d56aa231268f1dc1f5e93fcb6f024c7c32c1b7dbea423796a2123f2b7`

From this research checkout, use the pinned build tools and installed system provider. The first command set verifies the saved measurements. The second runs a fresh offline screen. Fresh signed archives differ because credentials, chain IDs, timing and signatures are disposable. The synthetic schedule is deterministic.

```bash
set -euo pipefail
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export SOURCE_DATE_EPOCH=1797021921 MALLOC_ARENA_MAX=2
scratch=$(mktemp -d)
python -m venv "$scratch/env"
python -I -m pip wheel --no-build-isolation --no-deps --no-index -w "$scratch" .
py="$scratch/env/bin/python"
"$py" -I -m pip install --no-index --no-deps "$scratch"/*.whl
"$py" -I scripts/scale_test/pool_report.py scripts/scale_test/receipts/joint-screen.zip --sha256 64f7c97d56aa231268f1dc1f5e93fcb6f024c7c32c1b7dbea423796a2123f2b7
"$py" -B -m unittest tests.test_pool_benchmark
```

```bash
"$py" -I scripts/scale_test/pool_matrix.py "$scratch"/*.whl "$scratch/new-run" --jobs 1
```
