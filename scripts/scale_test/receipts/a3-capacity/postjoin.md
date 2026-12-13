# Single-host 250 TEST · where first membership stops helping

**Keep the installed controller unarmed.** The original h498 and h500 misses stand. Neither experiment uses signers, private journals, active votes or new stages. These are local CPU measurements on the retained public bytes of 49030351092. No qualification, h707 runtime credit, speedup forecast, funding or dispatch.

## Historical time constraint

At h600 all 250 roles had appeared active at least once in retained runtime samples. This is a cumulative membership count, not simultaneous voting or a new duty receipt. From the h600 sample through h706, 106 post-enrollment height intervals took 5,047,424 ms (47,617.208 ms/height). The h706 sample preceded duty-window end by another 1,573 ms. Projecting just those intervals over h601–816 gives 10,285,317 ms. That exceeds the entire 10,148,757 ms ceiling by 136,560 ms **even if h501–600 cost zero**. This extrapolation assumes unchanged late pace. It is not a lower bound on a different machine or implementation. Terminal costs require further margin.

## Isolated packing experiment

A never-enrolled follower constructs public components twice, for first-join evidence and persistence. A uses the existing two preparations with the fast worker codec. B also uses two preparations, retaining only exact pairs of immutable strings previously decoded by the native codec during this one operation. Excess pairs take the ordinary path. Nothing caches a verdict, changes a signature or replaces the native proof layout. B includes wrapper setup and teardown. ABBA on odd heights, BAAB on even heights. Each arm used the same reconstructed peer-sync packet. Both preparations and both arms produced identical manifest bytes and pages. Each page was compared to the retained bytes. No storage or live network time in this measurement.

| Retained heights | Calls to the two-preparation test per arm | A CPU s | B CPU s | B CPU reduction | B wall reduction |
|---|---:|---:|---:|---:|---:|
| 497–500 | 8 | 0.067724 | 0.042219 | 37.66% | −3.45% |
| 501–599 | 198 | 3.925635 | 2.665609 | 32.10% | 33.00% |
| 501–706 | 412 | 6.911414 | 4.532255 | 34.42% | 34.77% |

Only 11,712 role-height observations during h501–706 were outside all committees observed to date. Weighting each height's local CPU difference by that count gives 58.875 CPU-s, approximately 0.15% of the original 38,774.09 sampled worker CPU-s. This cross-machine sensitivity cannot be subtracted from the host forecast. The helper stays outside the producer. No claim of 34.714% live duty improvement.

## Separate installed store profile

The isolated 922-file install replayed h1–706 with the combined worker's existing fast codec, the installed dual-family verifier and a disposable keyless ComponentBlockStore on local temporary storage. Each selected seal was loaded against its exact parent, verified, independently committed and read back against the original native block. Both ledger tips matched the retained runtime at every height. 41,996 verification requests, 15,642 native memo hits and 13,177 backend calls per family. No observer packing helper in this measurement.

| h601–706 component | Process CPU s | Share |
|---|---:|---:|
| Load and reconstruct | 0.448 | 3.57% |
| Verify certificate and advance peer | 8.865 | 70.71% |
| Store commit including native checks | 2.780 | 22.17% |
| Read back and compare block | 0.444 | 3.55% |

Measured total 12.537 CPU-s. Backend verification accounted for 5.676 CPU-s **within** the total. This single process excludes network, serving other peers, active rounds, launch, private journal behavior, shared proof publication and host contention. The first local invocation stopped on missing runtime samples before profiling. The retained public input was then supplied. No stage was started.

Next for Scale is to measure recurring verification and store costs in the actual follower loop under contention. Preserve both independent checks. Runtime / Capacity needs representative h497–498 overlap, h500 cold return with the private journals, and full producer, staging and independent reader fit. A3 remains a failed prefix.

## Reproduction

From scripts/scale_test set ENGINE to the isolated matching Python, PUBLIC to the authenticated public export and GROUPS to the directory holding the three original ZIPs named SOVEREIGN-250-49030351092-group-0.zip through -2.zip. The local reader needs inventory.json, the original wheel, installed-files.json, stage-250/native/local-runtime-samples.jsonl and stage-250/native/duty-coverage.json. It checks group pins, stream order and every inventory member. It does not replace signed subset readback.

```sh
set -eu
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
a=receipts/a3-capacity
sha256sum -c "$a/postjoin.sha256"
"$ENGINE" -IB test_observer_pairs.py -v
"$ENGINE" -IB observer_cost.py "$PUBLIC" "$a/pairs.json" | cmp - "$a/pair-summary.json"
out=$(mktemp -d)
set -- "$GROUPS"/SOVEREIGN-250-49030351092-group-[012].zip
"$ENGINE" -IB measure_observer_pairs.py "$PUBLIC" "$@" > "$out/pairs.json"
"$ENGINE" -IB observer_cost.py "$PUBLIC" "$out/pairs.json" > "$out/summary.json"
"$ENGINE" -IB postjoin_profile.py "$PUBLIC" "$@" > "$out/postjoin.json"
```

Expect machine-dependent times. Compare the source, groups, inventory, manifest and page hashes, heights, verification counts and tip separately.
