# 250 · public restart of seat-117 at h498

**HOLD.** This is one isolated parked worker using the [authenticated a3 public history](../a3-certified/README.md), with the same two missing seals and the actual returning role. A separate [profile of the original four-core producer](../a3-capacity/README.md) bounds that worker's CPU at 12.52–14.66 s by the hosted 30 s recovery deadline.

## What is checked

The reader checks the full published inventory before and after each run, the installed 922 files, wheel and provider. It builds a disposable compact public block index for the nonfounder with the h494 membership anchor. The installed store revalidates the full retained history, membership and h498 seal hash. The public fixture omits historical private vote locks. No signer keys are loaded. No vote or dispatch is possible.

Four fresh loopback endpoints represent the actual supplying committee. The original provider name seat-158 maps to a bound socket with no listener. The three other local endpoints serve the two missing signed seals. The TLS credentials are disposable fixtures. Historical transport keys are never used. The probe empties the first seal's cache slots and places a same-length zero page in a distinct second-seal slot before startup. Both heights must query the absent provider and alternatives. The installed worker must replace the bad page and recover the certified tip and state root, retain h498, stay inactive, make zero wallet calls and report h500. Every run uses fresh temporary storage.

The recovery clock spans operator construction through the visible h500 report. Opening includes verification of the retained 498 heights. The first fetch includes the opening status check and connecting the transport. The second includes the installed wait interval. Process CPU includes local fixture servers. Setup excludes the initial authenticated inventory check. Inclusive verification, backend and proof-load clocks overlap and cannot be summed. The process is pinned to CPUs 0–3 on a Debian development host with memory-backed scratch. CPU affinity grants no exclusive access. The experiment excludes the other 248 running peers, private journal and original TLS topology. The hosted recovery remains 70.100 s and earns no credit from this test.

## Reproduce

Use a fresh isolated engine environment matching the authenticated installed wheel, public tree restored from all three groups, and the registered provider. Choose a safe temporary filesystem and available CPU set. Preserve each output. The comparison script checks phase totals and matching identities. Times vary between runs.

```sh
set -eu
base=scripts/scale_test
out=$(mktemp -d)
for i in 1 2 3
do
  TMPDIR=/dev/shm taskset -c 0-3 "$engine" -IB "$base/cold_gap.py" "$ev/public" > "$out/$i.json"
done
"$engine" -IB "$base/receipts/a3-gap/compare.py" "$out"
"$engine" -B -m unittest tests.test_cold_gap
```

## Results

| Run | Open h498 (s) | Fetch and install h499–500 (s) | Visible h500 (s) | Whole process CPU (s) |
|---|---:|---:|---:|---:|
| [1](1.json) | 34.285 | 0.224 | 34.510 | 34.553 |
| [2](2.json) | 40.129 | 0.286 | 40.415 | 40.407 |
| [3](3.json) | 32.199 | 0.236 | 32.435 | 32.454 |

[Three-run summary](summary.json). Each arm received 481,965 body bytes. Each made 15,010 signature verification calls during opening and 15,068 through h500. Every arm reproduced the same h500 state. Zero met the 30 s service clock. Opening accounted for 99.30% of the combined elapsed time. Retained-round verification alone consumed 29.384–36.448 s of wall time. A preliminary development smoke before the final installation check was added took 32.264 s. It is excluded from the three fixed-build repeats.

**Next decision.** Codex Scale should first reduce the CPU to independently verify and install the retained history, then demonstrate the two missing seals and correct report under contention. Measure the disjoint handoff separately. Preserve the independent verifier, both signature families, private vote locks, 100 s retention, 30 s recovery and complete terminal lifecycle. Faster alternate transport alone cannot close any measured miss here. Runtime / Capacity retains the only dispatch. No new run is admitted by this result.
