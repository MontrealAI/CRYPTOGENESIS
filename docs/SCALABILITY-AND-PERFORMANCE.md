# Measured scalability and performance

[Français](SCALABILITY-AND-PERFORMANCE-FR.md)

**32,776 funded accounts and 4,710 certified blocks.** At RC.6 candidate `41115a5a4383d9f4aab3ba38b0ec492114fb5c22`, 59 valueless units remained committed through governed Prague and storage upgrades. After authenticated recovery, the vault paid 29, one Job paid 15 and another refunded 15. The licensed Ω Asset remained operable. A second machine downloaded the hosted history, checked it against the separately retained pins and reproduced its terminal root and all 80,502,104 units. [Hosted job](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47140874102/job/144375692188) · [Measurements and checksums](../evidence/populated-performance-41115a5.json)

## Native writes

Each row is a separate valueless lineage generated on one machine with disposable keys. The runs use the same source, scenario and authorization rules. Enrollment volume varies. The timer includes signing and account enrollment. Each block contains one signed transaction envelope. A sponsored enrollment can fund up to seven distinct owners, each with its own proof. [Writer](../qualification/native_account_expansion.py) · [Continuity campaign](../qualification/populated_continuity.py)

| Producer | Terminal accounts | Certified transactions | Producer time | Transactions/s | Newly enrolled accounts/s |
|---|---:|---:|---:|---:|---:|
| Second machine, small run | 31 | 31 | 14.061 s | 2.20 | 1.21 |
| Second machine, full run | 32,776 | 4,710 | 1,263.873 s | 3.73 | 25.92 |
| Hosted runner, full run | 32,776 | 4,710 | 542.438 s | 8.68 | 60.40 |

The full archive contains 4,682 enrollment transactions, 20 Compute transactions, seven capability changes and one transfer. It grew from 14 opening accounts through signed reservations of 32,768, 32,769 and 32,776. Further expansion requires a governor quorum, storage review and qualification of the proposed resources. Every validator on this profile holds the native state. The direct quorum requires the scheduled proposer and lacks view change. [Account policy](NATIVE-ACCOUNT-STATE.md) · [Consensus rules](../qualification/direct_round.py)

## Evidence, resources and recovery

| Observation | Measured result |
|---|---|
| Hosted history ZIP and its compressed certificate shards | 1,359,108,320 bytes and 1,159,569,342 bytes respectively |
| Full state snapshot | 94,279,898 bytes at the upgrade recovery point and 94,281,600 bytes at the terminal head |
| Canonical certificate size, all 4,710 blocks | Median and p95 each 320,704 bytes. Maximum 497,411 bytes. In total 1,505,374,807 bytes before compression and transport framing. |
| Wallet inclusion proofs, 31 distinct funded accounts | Construction median 1.899 ms, p95 3.285 ms. Verification median 1.247 ms, p95 2.379 ms. Canonical proof size median 82,198 bytes, p95 99,271 bytes. |
| Local full producer process | 1,272.170 s wall, 2,337.562 s user CPU, 71.120 s system CPU. Maximum recorded process RSS 451,700 KiB. |
| Second-machine consumer of the hosted archive | 390.734 s wall, 336.114 s user CPU, 11.041 s system CPU. Maximum recorded process RSS 480,548 KiB. Native replay took 367.027 s locally and 130.344 s on the hosted producer. |
| One interrupted observer | Linux killed the keyless follower after withdrawal at height 4,706. From the kill request, it recovered the verified durable head in 16.791 s and caught up to height 4,710 in 20.213 s. The repeated certificate was refused. |

The proof sample spans the first through last enrolled owner at evenly spaced issuance indices after one warm-up. Percentiles use the nearest rank. CPU totals include child processes. RSS is the highest recorded per-process resident set. The recovery measurement uses the local SQLite history and a witnessed checkpoint. Power loss, off-site restore and service-level recovery objectives require separate commissioning. [Raw samples](../evidence/populated-performance-41115a5.json) · [Restart probe](../qualification/populated_process_interruption.py)

Five post-checkpoint actions charged 781,215 native test units in total, including 390,003 for the reverted duplicate withdrawal. The exercise produced no external revenue. The full candidate trial recorded certificate and archive bytes. Geographic confirmation-latency distributions, total peer traffic including TLS and retransmissions, concurrent hot-account capacity, energy, hosting, bandwidth, staffing, custody and all-in operator expense remain unmeasured. The separate four- and seven-validator hosted ceremony used three witnesses per cohort under the same administration. International operator independence and sustained WAN finality are open. [Hosted ceremony](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47140873809) · [Independent operator docket](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13)

## Other qualified operating envelopes

Each earlier campaign used its own certified history and admission policy. [Seven scale campaigns and conventional comparisons](STELLAR-SCALE.md)

| Area | Demonstrated envelope and governing boundary |
|---|---|
| Commission history | 129 concurrent native Jobs. A separate Prague pool reserved 4,097 obligations. Its funding policy and the original reserve have distinct authority. |
| Evolution history | 65 signed changes with segments of 16 and 24 concurrently active slots in the tested profile. |
| Asset catalogue | 129 certified assets and an independently queryable 16,384-binding synthetic index. Result pages contain at most eight matches. |
| Intelligent workflows | 34 native stages across 55 blocks. A separate structural exercise reconstructed 1,025 stages. |
| Native accounts | 32,776 canonical accounts. A read-only observer separately projected 131,073 synthetic accounts. |
| Application state | 159 Wasm contracts and one Job filled a qualified 160-page profile. A separate Prague run grew from 16 to 28 EVM records. |
| Composition | Eight synchronous Wasm frames and 12 in the qualified Prague application. A read-only plan resumed 40 steps over five pages. |

A separate four-process mTLS payment test measured 17.798 s for eight concurrent senders using single-intent blocks and 3.268 s for one eight-payment block. For 129 certified catalogue entries, median proof-producing lookup took 0.405 ms and an already-open indexed SQLite lookup took 0.021 ms. The portable proof lets a remote reader verify the answer against a retained catalogue checkpoint. [Workloads, baselines and further operating limits](STELLAR-SCALE.md#costs-and-alternatives)

## Reproduce the measurements

Use a Linux checkout containing this guide, Python 3.12+, libsodium, libseccomp, the pinned Prague dependencies and OpenSSL 3.5+ with the required providers. Download the two artifacts from the identified job using an account with read access. The history source argument selects the exact candidate. The benchmark authenticates the ZIP and pins, recounts the actual transactions, restarts a new temporary observer and times newly generated wallet proofs. The measured timings depend on the machine and competing load. [History artifact](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47140874102/artifacts/15746140834) · [Separate checkpoint pins](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47140874102/artifacts/15745866150)

GitHub lists 3 March 2027 as the expiry date for these two Actions artifacts. Retain both exact ZIPs in operator-controlled archives. The same commands accept copies matching the recorded digests.

```bash
python -m pip install -r sovereign_compute/prague-requirements.txt
repo=MontrealAI/CRYPTOGENESIS
gh api "repos/$repo/actions/artifacts/15746140834/zip" > populated-continuity.zip
gh api "repos/$repo/actions/artifacts/15745866150/zip" > populated-pins.zip
echo '1c406d50957d54dc836492e3298166c1d6a8102bf92988f41e5b120edef0834e  populated-pins.zip' | sha256sum --check
python -m zipfile -e populated-pins.zip populated-pins
python -m qualification.populated_performance populated-continuity.zip \
  --source 41115a5a4383d9f4aab3ba38b0ec492114fb5c22 \
  --archive-sha256 374915702dbc1075b4fbb1e570c13e81143676564f69ce3a0e985ec2ed187706 \
  --head populated-pins/head.json --recovery-pin populated-pins/recovery-pin.json \
  --libcrypto /lib/x86_64-linux-gnu/libcrypto.so.3 > performance.json
```
