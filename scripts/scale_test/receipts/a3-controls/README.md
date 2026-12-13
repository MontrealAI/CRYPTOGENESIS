# 250 · local TEST cost controls

**HOLD for hosted dispatch.** Both experiments are unarmed. They have no vote, signer or network path and grant zero validator, recovery or successor credit. The original [producer failure](../a3-certified/README.md) remains authoritative. Use the same isolated engine and provider with the [authenticated public tree](../a3-storage/README.md). Measure available CPU, memory, process headroom and disk first. Run serially on a noncompeting development host.

## Launcher

```sh
base=scripts/scale_test
"$engine" -IB "$base/process_probe.py" 250 400
```

[Raw observations and module hashes](pipe.json). Python 3.12.16, nine logical CPUs available. One private pipe to the installed launcher. Only the child body is replaced by an inert sleeper. All 250 distinct local PIDs must be alive in each pass. No validator is launched. Startup, one warmup per arm and cleanup excluded. Each arm checks 100,000 PID statuses via the installed launcher. The pipelined variant groups poll commands within the measured atomic pipe limit, then consumes each reply in order. There is no fast path for voting, finality, status, deadlines, signing, journals, proof checks or the convergence predicate. A middle worker was stopped after the last arm. The next candidate scan refused it and subsequent live and dead PID responses were correctly aligned.

| 400 scans in order | Elapsed s | Scan p99 ms | Controller + launcher CPU s | Context switches |
|---|---:|---:|---:|---:|
| Installed | 3.741 | 18.407 | 3.482 | 199,751 |
| Pipeline | 1.362 | 4.550 | 1.689 | 87,260 |
| Pipeline | 1.254 | 5.399 | 1.521 | 71,748 |
| Installed | 3.901 | 15.724 | 3.741 | 199,646 |

The paired totals fell 65.8% elapsed, 55.6% CPU and 60.2% switches. This addresses controller overhead alone. Most observed CPU accrued in the workers. **GO for a further matched test only.** The scope in process_checks.py must wrap the installed wait before the diagnostic wrapper. Preserve child exit diagnostics, 70 ms sleep, 100 s wait and every original predicate. The evidence collection order for the independent Ubuntu experiment remains sequential.

## Cold public h500 control

The original h500 verification took 70.100 s with real workers contending and proof provider loss. This control isolates one parked peer. It uses a fresh public block index and replays the installed chain without a wallet or listener. The machine is a development host with CPU affinity 0–3 and memory-backed storage. Affinity restricts placement and does not guarantee exclusive access. The fixture construction precedes the visible-tip clock. The installed native quorum, membership, family authorization and checkpoint checks remain the decision makers. A separate backend per thread verifies the original bytes. A pending answer binds all four of algorithm, public key, signature and message for a single call. Every arm verified 500 proofs and rounds, 15,054 provider checks and zero cache hits. Each concurrent arm scheduled 9,046 of these calls across 1,504 quorums.

| Order | Verification threads | Visible s | Process CPU s |
|---|---:|---:|---:|
| [1](1.json) | 4 | 26.045 | 33.902 |
| [2](2.json) | 1 | 26.760 | 26.699 |
| [3](3.json) | 1 | 26.244 | 26.181 |
| [4](4.json) | 4 | 23.655 | 31.327 |

The separate [24 signed mutations](refusals.json) changed each family on every h1 signer for prevote, precommit and application. They also dropped a family and a voter per phase. Both paths refused all changes, preserved the parent and accepted the original tip. **HOLD for adoption.** Mean time fell from 26.502 s to 24.850 s, but process CPU rose from 26.440 to 32.615 s. This trade is adverse on a saturated four-core host without evidence from a contended restart. The 100 s compatibility field in the original probe never grants 30 s recovery credit.

An earlier preflight with source digest `c451bf7268a8ef84eafc267b28f7bcc2fa70a0d6457a63faf1dc5a9949bbf874` failed its coverage check after reaching the public tip. Its selection predicate excluded the chain's existing elliptic-curve retirement. The narrower eligibility check in this experiment admits the recorded two-family TEST route with that retirement intact. No credit for the failed arm. A separate exploratory h498 state-copy replacement was slower (37.313 vs 35.382 s in a single unpaired development run) and was discarded.

```sh
native="$ev/public/stage-250/native"
for width in 4 1 1 4
do
  TMPDIR=/dev/shm taskset -c 0-3 "$engine" -IB "$base/concurrent_restart.py" "$native" "$width" || exit 1
done
"$engine" -IB "$base/restart_refusals.py" "$native"
"$engine" -B -m unittest tests.test_process_checks tests.test_concurrent_restart
```

Retain all output. Inspect the measured host envelope before matching placement and scratch. Neither control modifies a dispatch pin, live signing rules, replay budget or deadline. The next material test is the idle cost of followers between elections and during cold catch-up. Keep proof availability, every independent verification and the original reporting requirement.

## Follower discovery · local transport control only

Unarmed [candidate](../../follower_wake.py) and [loopback receipts](wake.json). The fork launcher can allocate one anonymous eight-byte Wake slot before workers fork, then use candidate(JoinNode, wake) in its TEST worker binding. The installed observer reports the installed height after normal installation returns. There is no shared signing state. A height hint only schedules network reads and has no effect on the verified head. A new worker, height change or any different hint initiates normal discovery. Only an inactive, bounded TEST follower at the same height may skip up to three consecutive redundant certificate queries. The admission path, other requests, round processing, active voters, federation and convergence checks stay outside the optimization.

```sh
"$engine" -IB "$base/wake_probe.py" "$native" 256
"$engine" -B -m unittest tests.test_follower_wake
```

One parked discovery path and one local mutually authenticated TLS endpoint. Pin the same authenticated public history as above. Each arm uses a new verifier, client and empty cache. The probe uses the real component handler, discovery, page fetch, reconstruction and signature checks. It has a placeholder reservation marker for the branch predicate and never installs, persists or signs. The measured interval consists of 256 back-to-back empty discovery passes after one warm-up. There are no sleeps or active committee traffic. Setup, a false future hint and subsequent proof retrieval are outside the measured interval. CPU includes client and server. No network failures occurred.

| Order | Idle TLS requests | Idle elapsed s | Idle CPU s | Polls when available |
|---|---:|---:|---:|---:|
| Original | 256 | 1.075 | 1.068 | 1 |
| Hint | 64 | 0.237 | 0.248 | 1 |
| Hint | 64 | 0.254 | 0.260 | 1 |
| Original | 256 | 0.982 | 1.004 | 1 |
| Lost signal | 64 | 0.238 | 0.249 | 4 |

For the two matched orders, CPU spent on empty discovery fell 75.5%. Every arm received 393,264 body bytes and verified the same h2 checkpoint. A premature h500 hint produced no block. Loss of a publication added three polls in the forced worst case. At the installed 0.64–1.24 s idle intervals that can add 1.92–3.72 s in waits alone. The data do not measure 250 peers, actual arrival distributions, host capacity or end-to-end savings.

**GO for a contended follower experiment. HOLD for deployment.** Preserve bad-page refusal, alternate provider loss, disjoint handoff, every deadline, independent replay and every duty. Compare standby CPU, active CPU, recovery, progress skew and missed certificate wakes. Reject the candidate on a service regression. No change to the physical Ubuntu 64-identity baseline.
