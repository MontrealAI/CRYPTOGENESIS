# SOVEREIGN Ω native hyperscale TEST evidence

PR #139 adds one mutually authenticated request for a peer's next certificate manifest, transaction intake and round progress. A peer can omit each unchanged part independently. Proof pages retain their content identities, and every candidate still passes native dual-family authorization, quorum, state transition and durable signer rules. The new path is explicitly selected in the disposable TEST matrix.

| Concurrent committees | Discovery mode | Validating processes | Funded Jobs | Native blocks | Wall seconds | Jobs per second | Loopback RX bytes |
|---:|---|---:|---:|---:|---:|---:|---:|
| 12 | Separate reads | 48 | 12 | 60 | 26.910 | 0.4459 | 649,900,485 |
| 12 | Coalesced conditional reads | 48 | 12 | 60 | 18.386 | 0.6527 | 494,479,734 |
| 25 | Separate reads | 100 | 25 | 125 | 59.768 | 0.4183 | 1,473,896,307 |
| 25 | Coalesced conditional reads | 100 | 25 | 125 | 47.474 | 0.5266 | 1,192,043,470 |
| 32 | Coalesced conditional reads | 128 | 32 | 160 | 64.451 | 0.4965 | 1,617,504,226 |

Each row is one matched workload run on the same candidate revision. Every domain started four validator processes and used a three-vote quorum. Each Job funded, submitted work, received native reviewer and sponsor approvals, and settled in five certified blocks. Barriers align phase starts. Wall time includes provisioning, startup and shutdown. Offer-to-certification times are per phase. The largest run had a common active interval of 51.713 seconds. A separate process verified all 160 blocks from public data, observed all 128 roles in certificates and recovered 32 settled Jobs with zero terminal escrow. A deliberately damaged proof page was refused.

The seven-peer failure campaign exercised certified admission, leader replacement, a 5.122-second below-quorum pause, restart and catch-up, funded settlement, retirement, and a subsequent certified payment. Separate keyless replay matched height eight and the 260,000 TEST balance with zero terminal escrow.

## What the run measures

At 25 committees the candidate recorded 39.6% fewer peer reads through the final reports, 19.1% fewer loopback bytes, 21.1% less total CPU time and 25.9% higher settlement throughput. At 32 committees total throughput declined to 0.4965 Jobs/s. Process-tree PSS reached 4,446,274 KiB in that run. The sampler covered the driver, peers and transient descendants. The core report also separates controller and peer CPU time. Loopback counters measure the test environment's interface. Energy and operating expenses were unmeasured.

The inherited exact source completed fresh runs with 64 and 100 concurrent validator processes. The prior exit-137 logs are preserved with their original archive checksum. Neither those logs nor this host supplied cgroup out-of-memory attribution. The first sampling attempt missed the children because the environment did not expose the task-level children data. The matched runs used process IDs and parent IDs. The preliminary coalescing revision saved CPU but resent unchanged bytes. The final revision added per-component conditional reads.

All peers ran on one host under one administrator. Each committee's TEST supply was separate. Shared monetary ownership, independently administered hosts, sustained operation, and certified automatic topology changes remain separate acceptance gates. The 32-committee measurement establishes completed work under the observed conditions.

## Reproduction

Checkout candidate source `de7ee661e00b6fc880d2b3a8f914f07e10fac126` and confirm tree `61e1b0a85bd9d3f57a8c2fdebcc016a912d8f718`. Use Python 3.12, the OpenSSL 3.5.9 provider and pinned Wasmtime 51.0.0. Provider and wheel hashes are in the receipt. Run from a clean checkout with free loopback ports, a disposable scratch volume and a fresh output path per run.

```sh
sha256sum -c /absolute/evidence/SHA256SUMS
PYTHONPATH="$PWD" python -B /absolute/evidence/sample.py /absolute/new-run \
  python -B -m qualification.component_domain_matrix /absolute/new-run/matrix \
  --libcrypto /absolute/libcrypto.so.3 --domains 25 --online-domains 25 --coalesced-poll
```

Run the matched control with a new output path and omit `--coalesced-poll`. Repeat with 12 committees for the lower cohort. Keep the trials sequential on the same machine. Read each matrix report's source, tree, common active interval and phase timings. The archive checksum command runs within the extracted evidence directory.

Use the separately retained `report_sha256` from `receipt.json`. For an extracted published run, set `/absolute/run/matrix` to the directory that contains its pinned report and public histories.

```sh
CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/absolute/libcrypto.so.3 \
PYTHONPATH="$PWD" python -B /absolute/evidence/matrix_readback.py /absolute/run/matrix \
  /absolute/readback.json --report-sha256 <pinned_sha256>
```

The separate failure campaign uses `fault_campaign.py` with a fresh output directory and the same libcrypto path. Its public checkpoint can be checked with `qualification.component_campaign replay`. Reproduce the preliminary data by applying the archived delta to the final source in a disposable checkout, recording its measured tree and executing the same cohort sizes.
