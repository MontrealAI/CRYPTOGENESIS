# SOVEREIGN Ω native funded-Job batching

Twelve native TEST committees completed both arms with four processes and three-vote dual-family certification per committee. The same fixture principals commissioned, submitted, reviewed, accepted and settled four Jobs per committee. Both arms used the coalesced conditional transport. Every domain used its own TEST supply.

| Measure | Single-action blocks | Native batches |
|---|---:|---:|
| Funded Jobs settled | 48 | 48 |
| Certified blocks | 240 | 60 |
| Simultaneous validator processes | 48 | 48 |
| Elapsed seconds | 45.560 | 18.874 |
| Jobs per second | 1.054 | 2.543 |
| Loopback received bytes | 2,347,678,659 | 867,686,328 |
| Peer and controller CPU seconds | 342.700 | 139.805 |

The arm durations include native worker startup, Job execution and teardown. Genesis keys were provisioned once before the matched arms. The coalesced transport and batch are native implementation paths. The workload controller ran on one host under one administrator.

A separate keyless process reconstructed 300 native blocks covering 24 chain histories. For each matched domain it verified equal settlement records and account balances across the arms. Terminal escrow was zero. It also restored the certified batch checkpoint via the existing witness and snapshot reader. The identities under test are disposable, with shared administration.

## Reproduce

Use a clean checkout of `de7ee661e00b6fc880d2b3a8f914f07e10fac126`, tree `61e1b0a85bd9d3f57a8c2fdebcc016a912d8f718`. Use Python 3.12, pinned Wasmtime 51.0.0 and OpenSSL 3.5.9. From the extracted disk evidence, validate `SHA256SUMS` before replay. Run these commands from the source checkout.

```sh
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/absolute/libcrypto.so.3
export PYTHONPATH="$PWD"
python -B /absolute/batched_domain_holdout.py run /absolute/fresh-evidence \
  --domains 12 --libcrypto "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO"
python -B /absolute/batched_domain_holdout.py replay /absolute/fresh-evidence
```

For the published files use the extracted `evidence/` as the replay input. The replay writes its readback report, so use a fresh writable copy of those files. The evidence includes the harness, standalone profiler, work receipts, public proofs and the original separate readback.
