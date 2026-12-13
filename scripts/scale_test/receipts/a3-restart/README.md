# TEST 250 · h500 restart cost

**HOLD.** [The hosted producer](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49030351092/job/150812608997) missed h498 retention and h500 cold recovery before its job clock stopped collection. Keep the registered 100 s retention and 30 s recovery limits. The hosted h500 receipt took 70.100 s. This separate measurement gives zero recovery, stage or dispatch credit.

[The measurement](h500.json) is a local, isolated single-worker diagnostic. One inactive founding role opens a synthesized public block index and revalidates all 500 sealed heights up to the hosted recovery checkpoint. No wallet calls, signing, listener, missing peer, provider outage or historical private journal. Development host, memory-backed temporary storage. It differs from the live returning role and excludes rebuilding the input fixture. The legacy `within_100s` field is only a parked-worker diagnostic.

| Local observation | Measurement |
| --- | ---: |
| Time to visible tip | 37.153 s |
| Total process CPU | 36.167 s |
| 500 proof loads | 1.813 CPU-s |
| 500 round verifications | 32.896 CPU-s |
| Installed signature verifier | 15,054 calls, 0 cache hits, 16.653 backend thread CPU-s |
| Public proof reservation before deduplication | 163,588,077 B |

Inclusive clocks overlap. The installed signature backend counter also spans startup. Do not sum these figures. Increasing the existing verification memo alone would have saved none of the recorded first-use calls. Measure the remaining round processing and the cost of fully verifying each follower before choosing a repair. A faster single-worker check still needs the original provider and quorum faults, all identities and duties, durable journal and terminal checks on a fresh admitted host.

## Reproduce

Follow [the independent storage check](../a3-storage/README.md) on the original authenticated groups. Use the same isolated wheel and provider. Keep output outside the pinned public directory and choose a noncompeting filesystem for temporary work. This probe sizes the public manifest, signature pairs, page indexes and directory allocation from the selected history, adding the existing headroom and checking available bytes and inodes. It grants no full-stage capacity reservation.

```sh
base=scripts/scale_test
native="$ev/public/stage-250/native"
"$engine" -IB "$base/restart_probe.py" "$native" --identity seat-3 \
  --audit "$native/cold-proof-recovery.json" \
  --audit-sha256 ec5a9ef31f9828c140e655ff4c950cd8f2b2a49f95bb997583f2080b0ffe987d \
  --libcrypto "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO" > "$ev/restart-readback.json"
```

Compare height, tip, state verification and operation counts. Timings and available space will vary.

| Original file | SHA-256 |
| --- | --- |
| restart_probe.py | `1995bc9b8ed845ed22bae4fbecb2e76129dd8cf7eedeb4ca02adf53600a5e994` |
| h500.json | `e80ed61d37ee364672aae087e491e5b8f7acf8de03d5ddb80cb522470eaf2ebf` |
