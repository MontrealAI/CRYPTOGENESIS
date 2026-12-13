# 250 TEST remains on HOLD

13 December 2026, unarmed child of `e5dc7184958b2573f04d3b5198fdd2e7c8aa8afe`. The local comparison supports testing exact page reuse on inactive followers. An adverse opening measurement rules out enabling it on cold return at this point. No dispatch, registration, fresh forecast or signing occurred.

## Matched public evidence

Both [reader arms](page-pair.json) used the archived a3 input. Each independently advanced and committed the selected history to a keyless index and read it back. Every h1–706 tip matched the original runtime evidence. Each arm recorded 41,996 native verification calls, 15,642 native cache hits and 13,177 backend checks for each of ML-DSA-65 and SLH-DSA-SHA2-128f. Keep the [separate retained variant audit](../a3-storage/) and all adverse evidence.

| Interval | Reference thread CPU s | Candidate thread CPU s | Reduction | Reference wall s | Candidate wall s |
|---|---:|---:|---:|---:|---:|
| h1–706 | 58.017 | 52.850 | 8.91% | 58.025 | 52.864 |
| h501–706 | 26.624 | 24.363 | 8.49% | 26.628 | 24.370 |
| h601–706 | 13.583 | 12.410 | 8.64% | 13.584 | 12.410 |

Intervals overlap. Order alternated in groups of four heights, reference first on 1 and 4, candidate first on 2 and 3. The candidate reader used the memo throughout, so the duty slice starts warm. Through h600 the fixture called the verifier and store directly. At h601–706 it used the installed inactive poll with local input, fixture installation and reporting. Peer verification and advance used 9.544 vs 8.982 CPU s, native commit 3.122 vs 2.480. The two arms shared a machine, process and filesystem cache. These figures describe one paired observation of selected public seals. They cannot estimate 250-worker convergence or live service.

The memo revalidates and canonicalizes each page. Its key contains the complete immutable bytes. On misses it computes both installed domain-separated hashes. No signature or certificate verdict is shared. Of 30,454 calls, 28,025 hit with 2,367 evictions. Peak key and digest payload was 2,097,150 bytes. Larger entries still receive normal hashing. No proof is limited by the memo.

## Adverse return measurement

The first fixture setup stopped before measuring an opening because it omitted public directory pages. The corrected extraction checks every inventory member against the grouped stream and retains the required directory pages. [Raw opening observation](page-open.json) includes the measured [worker source](page_worker.py.txt).

| Indexed opening through h498 and local seals h499–500 | Opening wall s | Two polls wall s | Total wall s | Process CPU s |
|---|---:|---:|---:|---:|
| Reference | 20.171 | 0.117 | 20.289 | 26.965 |
| With page reuse during opening | 26.537 | 0.129 | 26.666 | 30.095 |

Both reached the same h500 checkpoint and inactive status with 15,068 calls, 14 native hits, 4,491 helper results consumed, none unused, unchanged CPU masks and zero wallet calls. Peak RSS of the probing process was 54,216 KiB across both arms. One reference-first observation cannot isolate the cause of the slowdown. Both used a reconstructed public index, local seals and no transport or private journal. Neither demonstrates a live 30 s recovery. Preserve the original service failures and the earlier scheduling misses.

## Integrated scope and price

The combined trial passes the registered geometry to the worker wrapper. It leaves indexing and recovery on the existing path and starts with an empty memo only on an eligible inactive TEST poll during h501–816. Active voters, attached peers, other threads and federated feeds bypass reuse. Exception paths clear the thread binding. No workflow, registration, clean verifier, native installed file or service clock changes.

The [v3 estimate](page-budget.json) charges 2 MiB per worker plus three times that amount for mapping, allocator and transient overhead, 2,048,000 KiB across 250. This is an estimate requiring measurement. It gives zero timing credit. Working and staging allowance is 55,010,731,904 bytes before OS reserve. At historical pace, 25,776 s exceeds the observed 20,232 s window by 5,544 s. The 49.1933 s live duty mean must fall to at most 32.1165 s before terminal margin. The first miss remains h498 at 108.289 s, then h500 at 70.100 s. See the [service floor](service_floor.json).

Scale still needs the actual concurrent h497–498 overlap within 100 s, h500 within 30 s with journals, signatures, active voters, CPU restoration and follower convergence, and at least 34.714% less live duty time plus terminal margin. Runtime / Capacity alone must verify fresh producer, staging, archive and independent reader fit. Neither h819 nor clean replay exists for a3. No 256 admission, independent evidence or launch credit.

## Reproduction

Use the same isolated 922-file installation, provider and public export as [the phase probe](phases.md). From scripts/scale_test, PUBLIC includes the wheel, installed manifest, inventory, host plan, profile and runtime samples. Set ZIPDIR to the original grouped ZIP directory. To reproduce the historical opening in a disposable copy, substitute page_worker.py.txt for page_worker.py only after checking the manifest and running the current tests.

```sh
set -eu
a=receipts/a3-capacity
sha256sum -c "$a/page.sha256"
"$ENGINE" -IB check_combined_budget.py "$PUBLIC" | cmp - "$a/page-budget.json"
"$ENGINE" -IB "$a/service_floor.py" "$PUBLIC" | cmp - "$a/service_floor.json"
for f in test_combined_250.py test_combined_service.py test_combined_readback.py test_page_reuse.py; do
    "$ENGINE" -IB "$f" -v
done
"$ENGINE" -IB page_pair.py "$PUBLIC" "$ZIPDIR"/SOVEREIGN-250-49030351092-group-[012].zip
"$ENGINE" -IB page_open.py "$PUBLIC" "$ZIPDIR"/SOVEREIGN-250-49030351092-group-[012].zip
```

[78 passing tests](page-tests.txt) include [42 underlying regressions](combined-reader.md), 8 controller, 8 service, 10 reader and 10 page checks. The fork check exercises invalid input. The 70 mutation refusals against an actual fresh archive remain required.
