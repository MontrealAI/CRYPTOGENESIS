# Reducing repeated work in live SOVEREIGN TEST rounds

The standard four-validator network repeatedly opened three authenticated connections to each neighbor during a poll. An experimental [installed peer implementation](../../qualification/coalesced_live.py) reads the available certificate or the current queue and round progress over one authenticated connection. It also avoids resending an identical pending queue and avoids duplicating the announcement and phase proofs already carried by a completed decision.

The default network and release sources are unchanged. This experiment is opt-in, scoped to four roles on the sustained, dual-family, valueless TEST profile. These diagnostics cover SOVEREIGN alone. See the shared W1 evidence register for the fixed workload, offered-load results, resource totals and comparison limits.

## Why this change

The [initial single-process profile](profile/baseline.txt) covered four transfers, two full paid Jobs and two worker cancellations in 18 signed blocks, including a second keyless reader. It attributed 3.51 of 5.23 profiled CPU seconds to signing and 0.63 to verifying. This exercise used the existing sealing fixture on one CPU. It leaves out real peer communication.

The [four-process baseline](profile/live-profile.json) then ran two transfers, one complete five-step paid Job and one two-step cancellation on mutually authenticated loopback. One host, one administrator, four validator identities, four validator processes, three required approvals, one controller and one cold reader. All four roles had to report the canonical tip. No second host or independent site participated.

In this trace, 1,581 of 1,581 probes for the next certificate returned no object. That count includes unavailable reads. The intake returned 34,590,274 re-encoded bytes, of which 31,576,738 matched the last nonempty response from the same peer and route. Frames containing a decision included 20,592,466 additional bytes of separately carried announcement and earlier proof fields. Fetches occupied 33.99 of 52.19 seconds summed over the workers' active polls. Concurrent waits overlap, so those numbers cannot be added to end-to-end latency.

## How it works

- The optional `/test-poll/<height>/<queue-sha256>` route uses the existing mTLS client, peer pins, deadline and 2 MiB response limit. If a certificate exists, it takes priority. Otherwise a single response carries intake and progress. A matching queue digest suppresses the redundant intake body. A digest never authorizes an action.
- Every view is scoped to one poll and discarded in a `finally` block. Separate reads remain available when a peer is older, the aggregate is too large, the outer reply is malformed or the combined request fails. Unavailable peers cannot be replaced by a cached prior poll.
- Once a decision is persisted, the peer forwards the complete decision and the separate application votes, following the existing expanded-roster frame format. Proposal, prevote, precommit, application approval, storage and canonical verification still run. No signer, family, fee, quorum, timeout or custody control was removed. The existing 650 ms leader wait, 40 ms poll interval and 18 s initial governed timeout are unchanged.

The new module's SHA-256 is `fba35ac5b8e6827b917d89c26d58e5b8812f756632cbc694e6dc68cb791c77b8`.

| Exploratory, one run per arm | [Stock](profile/live-profile.json) | [Candidate](profile/candidate-profile.json) |
| --- | ---: | ---: |
| Fully verified blocks | 9 | 9 |
| Worker polls | 527 | 797 |
| Peer GET attempts, excluding controller | 4,743 | 2,409 |
| Aggregate worker CPU seconds | 22.84 | 13.33 |
| Sum of sequential action elapsed times, s | 18.06 | 11.22 |

Candidate GET attempts combine 2,391 packed reads and 18 ordinary reads. The candidate profiler's `_logical` fields describe the objects handed to the verifier. They do not measure HTTP or TLS wire bytes. Its optional decision-byte branch only matches the unsuffixed route name, so decision-byte counts are available only for the baseline. The timing includes profiling overhead. The host had other activity, the runs were sequential, and these profiles omit total controller cost. They identify a bottleneck and test the proposed direction. No capacity or efficiency ranking comes from this pair.

Remaining costs include the fixed wait before proposing, multiple sequential phases for one transaction and substantial dual-family signing work. A separate load sweep can test the existing signed batching rules while keeping the same approval requirements and independently checking each payment and Job.

## Separate restart control

One fresh four-process network per arm used one CPU on the same host. The controller first funded a 20 TEST Job. After all peers agreed at height 1, it abruptly terminated the scheduled height-2 proposer, validator-1, then restarted that role on its existing private store. A new process had to report both ledger and store at height 1, return the same certified bytes over pinned TLS and pass keyless verification. The recovered role then accepted the worker's signed cancellation and proposed it at round zero. All peers agreed at height 2. The stock installed reader replayed both public archives and rejected a second application of the refund certificate.

| One run per arm, stock first | [Stock](profile/restart-baseline.json) | [Candidate](profile/restart-candidate.json) |
| --- | ---: | ---: |
| Process kill through verified funded readback, wall s | 0.492 | 0.424 |
| Same interval, CPU s | 0.47 | 0.34 |
| Funding through verified refund, wall s | 5.323 | 4.193 |
| Same interval, CPU s | 4.57 | 3.25 |
| Two-block cold replay including duplicate refusal, wall s | 0.078 | 0.036 |
| Same replay, CPU s | 0.04 | 0.03 |

Both arms preserved 50,000 TEST including escrow. The sponsor held 9,978 TEST at the interruption with 20 TEST locked. The refund restored the principal. The final balances were sponsor 9,998, worker 9,998, collector 10,004, reviewer 10,000 and arbiter 10,000. Final escrow was zero.

CPU uses snapshots of controller, running workers and reaped children with clock-tick resolution. The funding interval excludes genesis, network startup, shutdown and the separate final replay. It includes the restart interval. The receipt records process replacement, the signed archive independently verifies state and proposer, and the elapsed times rely on local instrumentation. This control covers a process restart with intact storage. It supplies no evidence of site loss, lost keys, sustained recovery under load or Ethereum recovery performance. One run per arm cannot establish a recovery advantage.

- [Stock archive](profile/restart-baseline.zip) and [stock-wheel readback](profile/replay-baseline.json)
- [Candidate archive](profile/restart-candidate.zip) and [stock-wheel readback](profile/replay-candidate.json)

## Reproduction

Use Linux, Python 3.12, OpenSSL 3.5 or newer, libsodium, Wasmtime 51.0.0 and psutil. The recorded runs used OpenSSL 3.5.10. Run from the checkout root with the trusted library path for this machine. For the live diagnostic choose four available cores. The recorded in-process profile used core 7, live diagnostics used cores 0–3 and the restart control used core 8. The diagnostics generate fresh TEST keys and their timings and commitments will vary.

```sh
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
P="$PWD/research/workload184/profile"
PYTHONPATH="$PWD" taskset -c 7 python3 "$P/profile_native.py" --library "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO"
PYTHONPATH="$PWD" taskset -c 0-3 python3 "$P/profile_live.py"
PYTHONPATH="$PWD" taskset -c 0-3 python3 "$P/profile_candidate.py"
PYTHONPATH="$PWD/tests:$PWD" python3 -m unittest -v test_coalesced_live test_live_admission test_round_pull test_peer_tls test_native_compute test_ledger test_unified_round_policy test_round_transcript test_chained_round
```

[All 68 targeted tests passed](profile/targeted-tests.txt), including [six new controls](../../tests/test_coalesced_live.py) for mixed-version and oversized responses over mTLS, poll invalidation, malformed input, missing providers, decision formatting, TEST restrictions, both required signature families, altered transfers and duplicate certificates.

Set `BASE` and `CAND` to the respective isolated wheel installation roots and `BASE_WHEEL` and `CAND_WHEEL` to the corresponding files from the W1 build. Use the installed stock wheel to replay either archive without signing keys. Rerunning the experiment writes fresh public-only ZIPs and refuses to overwrite existing files.

```sh
(cd "$P" && sha256sum -c SHA256SUMS)
PYTHONPATH="$BASE" python3 "$P/restart_escrow.py" verify "$P/restart-baseline.zip"
PYTHONPATH="$BASE" python3 "$P/restart_escrow.py" verify "$P/restart-candidate.zip"
PYTHONPATH="$BASE" taskset -c 8 python3 "$P/restart_escrow.py" baseline new-stock.zip --wheel "$BASE_WHEEL"
PYTHONPATH="$CAND" taskset -c 8 python3 "$P/restart_escrow.py" candidate new-candidate.zip --wheel "$CAND_WHEEL"
```
