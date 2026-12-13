# TEST 250 • follower costs under local CPU contention

**HOLD.** This unarmed child of 3bfd2b8 uses the existing combined path only. The original a3 producer failed. No stage dispatch, private materials, replay correction or successor admission. The original h498 retention, h500 cold return and duty clock failures stand.

## Local observation

Two disposable keyless readers independently checked h1–706 of the selected public a3 history. Each verified the certificate and independently committed and read back each native block in a temporary indexed store. Both matched every retained tip. Each made 13,177 backend calls per PQ family. The input reader checked all three ZIP hashes, 45 parts and the complete inventory stream. This probe only exercises the selected certificates. Keep the separate adverse subset audit.

For h601–706, both readers ran on the same logical CPU with 28.055 s of overlap. Both restored their original masks. The two roles remained outside both committees. The fixture uses installed LiveNode.poll with local inputs, the native verifier and a keyless JoinStore. It substitutes local fetch, installation glue and reporting, without network, production journal writes, private votes, live payment or recovery. The 28 s overlap is unrelated to the 30 s cold recovery gate.

| Retained role | Wall s | Thread CPU s | Verification and peer advance CPU s | Store commit CPU s |
|---|---:|---:|---:|---:|
| seat-0 | 28.058 | 13.959 | 9.955 | 3.071 |
| seat-10 | 28.132 | 14.029 | 9.955 | 3.110 |

Across 212 poll observations the two components accounted for 71.14% and 22.08% of measured thread CPU. Average verification and commit were 81.16 and 24.24 ms on entropy heights, 106.67 and 34.07 ms on rotations. The denominator includes local load, readback and metering. These paired observations share a host and history. No live acceleration estimate follows from them.

## Combined path

Only the prospective 250 adapter uses this diagnostic. One 32-byte volatile slot per role carries height, PID and two thread CPU durations. No keys or proof bytes. The worker measures successful peer verification and native commit in the same inactive poll before status publication. The driver reads after convergence and excludes both adjacent committees. The independent readers check height, PID, follower membership and durations against the collection interval and reject a missing store commit once prior service has been observed. A never-enrolled observer can verify without committing. Unsuccessful requests, other threads, transport and other work are outside these component times. The slots are diagnostics, never authority. Do not add component times to whole-process CPU.

The unarmed v2 projection allows 51,688,704 bytes for the trace and charges the extra bytes across staging plus slot memory. Working plus staging estimate 55,010,731,904 bytes before OS floor. Historical 25,776 s projection still exceeds 20,232 s by 5,544 s. Require fresh measurements and full fit, including independent reader. At least 34.714% less live duty time and further terminal margin remain necessary. No approval from this fixture.

## Reproduce locally

Use the isolated matching 922-file installation and its pinned provider. From scripts/scale_test set PUBLIC to the authenticated export with the wheel and original runtime samples, GROUPS to the ZIP directory and ENGINE to the absolute interpreter path. Use the historical manifests on their original commits. This child has its own manifest. Output timing varies.

```sh
set -eu
a=receipts/a3-capacity
sha256sum -c "$a/phases.sha256"
"$ENGINE" -IB check_combined_budget.py "$PUBLIC" | cmp - "$a/phases-budget.json"
"$ENGINE" -IB "$a/service_floor.py" "$PUBLIC" | cmp - "$a/service_floor.json"
for f in test_combined_250.py test_combined_service.py test_combined_readback.py; do
    "$ENGINE" -IB "$f" -v
done
"$ENGINE" -IB poll_fixture.py "$PUBLIC" "$GROUPS"/SOVEREIGN-250-49030351092-group-[012].zip
```

[68 checks](phases-tests.txt) include the 42 repository regressions in [the earlier reproduction](combined-reader.md), 8 controller, 8 service and 10 reader checks. Synthetic duty callbacks and mutation tests cannot supply the 70 required refusals against a future actual archive.
