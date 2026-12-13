# Hosted 250 · reducing the cost of verified public replay

**Single-worker replay GO. Hosted 250 HOLD.** A TEST implementation cut elapsed time on the recorded duty window by **46.40%**. It also brought both isolated cold recoveries under 30 seconds. The loaded candidate took **44.525 s**. No fresh 250 was dispatched. No change to the application wheel, protocol, funding, durable signer records, dispatch registration or deadlines.

## What changed

* [Worker adapter](../../fast_worker.py) compiles the private helper once before forking. A separate rehearsal can enter `fast_worker.trial()` outside `exact_io.producer(...)`. The producer retains first-draw checks, exact geometry, admission, option checks and the original launcher protocol. The registered controller and clean reader do not import this adapter.
* [Scoped bindings](../../fast_public.py) accelerate exact built-in JSON types. The [CPython extension](../../public_json.c) checks the depth, total items, string lengths, integer range and encoded length. Other inputs including escaped strings return to the installed encoder. The copy operation preserves shared references. The one-entry block digest memo requires equality of the entire newly validated byte string. It retains both SHA-384 and SHA3-384 with the original domain separation. There is no shortcut for a height, identity, signature, family or state root.
* The keyless probe uses the installed worker's ComponentCrypto in both arms. Both preserve the installed verification memo. Each complete replay issued 28,410 verification calls with the same 1,644 existing memo hits. Of these calls, 13,356 fell inside the recorded duty interval. Verification calls include memo hits. The independent clean qualification reader remains separate and pending.
* The [new fork probe](../../fast_fork.py) keeps the launcher, fork, lifetime fence and cleanup. A fixed, signer-free cold fixture replaces the child CLI. It explicitly checks the inherited node, store and accelerator bindings. This is a diagnostic and supplies no private-journal evidence.

## Evidence and clocks

Original [attempt 3](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49030351092/job/150812608997), source `439d33f6523276afc993f60080967ae249e5d098`. See [signed selected prefix and variants](../a3-certified/README.md), [archive reconstruction](../a3-storage/README.md), [prior cold recovery](../a3-gap/README.md), [worker CPU accounting](../a3-capacity/README.md) and [live minimum](../a3-capacity/duty_budget.json).

Debian 13 x86-64, Xeon Platinum 8573C, CPython 3.12.16, GCC 14.2.0, CPUs 0–3, memory-backed scratch. All matched arms began in separate isolated processes on one shared host. The harness checks the 922 installed files, wheel, provider and whole original public inventory. Inventory SHA-256 `022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723`. Compiled module SHA-256 `027c1ab4f042b457f36220dadb8799f7fcfa4738d7fddb226031b4f3394805a2`. Receipts also bind the benchmark sources and provider. Compiler and fixture setup times are separate. Peak RSS applies to the measured process only.

| Phase and order | Installed reference | Candidate | Reduction |
|---|---:|---:|---:|
| h501–706, candidate first | 42.371 s | 22.120 s | 47.80% |
| h501–706, reference first | 41.910 s | 23.059 s | 44.98% |
| Mean duty wall | 42.141 s | 22.590 s | 46.40% |
| Mean duty process CPU | 41.986 s | 22.502 s | 46.41% |
| h500 recovery, reference first | 31.723 s | 22.026 s | 30.57% |
| h500 recovery, candidate first | 31.177 s | 21.628 s | 30.63% |
| Mean opening through h498 | 31.206 s | 21.650 s | 30.62% |

Duty time runs from the first h501 proof load through final h706 audit output after an untimed, fully verified h1–500 prefix. Duplicate work in the differential arm is excluded. Peak process RSS reached 51,900 KiB for reference duties and 54,208 KiB for candidate duties. Cold peaks were 64,244 and 63,732 KiB respectively. Only two timing pairs per experiment. Raw times and CPU deltas are in [summary.json](summary.json).

All five duty runs reproduced output SHA-256 `d688a062ced5cb92e4f34822eead442d2f964429ad50643b4a919572a9153231`. The extra [differential pass](duties-5-audit.json) compared 64,991 encodings, 8,486 copies and 5,792 block hashes. [Fault cases](refusals.json) cover each of three members and both ML-DSA-65 and SLH-DSA-SHA2-128f across prevotes, precommits and the independent native certificate, plus a missing family and insufficient quorum in every phase. The unchanged parent and original valid child are rechecked. The [unit controls](../../../../tests/test_fast_public.py) also exercise limits, escapes, mutation, aliasing, cleanup and 2,500 seeded inputs.

Recovery includes opening the h498 public index, retrieving h499–500 from alternate loopback mTLS providers with seat-158 offline, replacing the deliberately corrupted cached page and reporting h500. All runs require 15,010 verification calls at opening and 15,068 overall, the original elected role, original checkpoint and zero wallet calls. The h498 public index is reconstructed in scratch. A fresh private signer process and durable journal are outside this test.

## Contention and failure record

The [candidate](load-candidate.json) took **44.525 s** (33.018 CPU-s) and the [reference](load-reference.json) took **67.957 s** (47.573 CPU-s). Three independent reference readers began at worker construction and stayed alive until visible recovery. Their CPU counters totalled 98.62 and 139.26 CPU-s during the respective intervals, equivalent to 2.215 and 2.049 cores. Each finished the full signed audit and matched its SHA-256. This is a single sensitivity pair on a shared machine with differing background load. The 34.48% elapsed difference has no live duty or admission credit. The additional [forked candidate](fork.json) reached the correct h500 in **30.030477362 s** and also missed.

One earlier load harness incorrectly included the two compiler clock reads in its window. It rejected itself before emitting a result. The [failure log](rejected.txt) retains the error and closed-pipe fallout with scratch paths removed. First harness SHA-256 `42a4138f1563430d89d3b3d1e4825eaa4501f6eddb645c63651933128246fc6e`, original stderr SHA-256 `66cf8ef8b0ab36e725c15393bd4788457c1b4ed8e32862a7e22da3417ca39499`. Both reported arms use [the corrected harness](../../fast_load.py), scoped to exactly the five recovery marks. The timer must equal the returning worker's own interval.

## Scheduling experiment on CPUs 4–7

Separate host window and CPU set. [One-seal preverification](../../early_seal.py) submits candidate SLH-DSA checks to two helper threads while the installed verifier executes. It can consume a result only inside the same seal, on the requesting verifier thread, with the same provider instance and exactly matching algorithm, key, signature and message. The provider implementation stays the same. A miss executes normally. No optimistic success reaches the ledger. No verification work survives to the next seal. The underlying worker still derives both round messages, validates the exact prior state, evaluates the candidate and checks the independent native certificate. The original per-thread backend counter excludes helper CPU. Use process CPU to include it.

Every valid h500 run consumed all 4,491 submitted checks, with zero unused and 15,068 total verification calls. [Negative controls](early-negative.json) include unused speculative work from rejected or already memoized requests. The 24 corruptions and missing approvals were all refused. This experiment is absent from the first worker adapter and clean reader.

| Scenario | Elapsed | Process CPU | Mean cores used by the three competing readers | 30 s |
|---|---:|---:|---:|---|
| [Isolated](early-isolated.json) | 20.560 s | 28.675 s | 0 | GO |
| [All four CPUs shared](early-competing.json) | 35.273 s | 36.346 s | 2.923 | HOLD |
| [Temporary CPU sharing policy](share.json) | 21.704 s | 29.673 s | 1.983 | GO |

[Scheduling probe](../../recovery_share.py) gives its three disposable background readers access to CPUs 6–7 between the two samples while the returning worker retains access to CPUs 4–7. All three get CPUs 4–7 back when the h500 report is visible. All three finished with the pinned audit receipt. The total CPU set stays at four. No incumbent, voter or unrelated process is modified. Restricting other work during recovery costs the readers about 0.94 cores of service over the observed interval compared with the unpartitioned case. This is one observation per condition on a shared machine. The change in CPU time also points to machine variability. Neither result predicts all-peer convergence.

The [separate score](early-summary.json) is a reason to test a temporary allocation to recovering workers. A live implementation would have to restore access on every exit, protect active committees and preserve the original service clocks. Never apply the probe directly to signers.

## Integrated indexed opening

The separate [return worker](../../return_worker.py) extends the first fork adapter. Its opt-in `trial()` selects the pool around the existing `exact_io.producer(...)` checks. Early verification is scoped to initial local TEST store opening. The provider helpers end and both original verifier methods are restored before that call returns, including on exceptions. Normal application operation and the clean reader keep their own verifier. The temporary scheduling experiment is **not** applied to operators.

The [forked public fixture](return.json) reached h500 in **21.812434 s** on CPUs 0–3. Opening took 21.637892 s. Process CPU was 29.186977 s overall and temporary index setup was 24.485688 s outside recovery. All 4,491 submitted results were consumed, 15,010 verification calls occurred at opening and 15,068 overall. The fixture checked restoration at the opening boundary. Single observation, unscored background load. The child CLI was replaced with the public fixture. No credit for service across all live operators, private journals or whole-campaign timing.

## Reproduce and decide

With the [reconstructed public tree](../a3-storage/README.md), exact installed engine and original bundled provider, run from repository root on an otherwise available machine. Use a new output path and writable memory-backed scratch. The final three sensitivity runs require CPUs 4–7. Other builds may have different native object bytes and must be recorded as such.

```sh
set -eu
base=scripts/scale_test/receipts/a3-fast
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
(cd "$base" && sha256sum -c SHA256SUMS)
bash "$base/reproduce.sh" "$engine" "$ev/public" "$ev/new-benchmark"
"$engine" -IB "$base/compare.py" | cmp - "$base/summary.json"
"$engine" -IB "$base/early_check.py" | cmp - "$base/early-summary.json"
"$engine" -IB "$base/return_check.py"
"$engine" -B -m unittest tests.test_fast_public tests.test_fast_receipts tests.test_return_worker
```

The original live run reached h706 with 250 distinct performers and 1,028 of 1,578 duties, 822 certificate inclusions by 232 identities and no terminal h819 or independent replay. The six additional h707 variants have no runtime or duty credit. The 17 TEST transfer settled once but took 108.289 s against 100 s. Cold catch-up took 70.100 s against 30 s. This benchmark fixes neither historical result.

**Next measured gate.** Scale must combine the installed worker with bounded follower discovery and measure the disjoint h497–498 handoff and h500 return under live contention. Compare full live h501–816 progress with the [a3 baseline](../a3-capacity/duty_budget.json) of 49.1933 s/height. Even 32.1165 s/height leaves no allowance for the terminal lifecycle. The measured 46.40% on the offline verifier cannot be applied to the whole producer. Runtime / Capacity owns a single C$0 controller. Recheck fresh whole-run CPU, PSS, scratch, archival staging, delivery and clean independent reader headroom. Require a fresh 250 with full service, quorum, terminal settlement, retirement, credential fencing and replay evidence before 256. Keep Ubuntu, independent federation and the real-SOV HOLD separate.
