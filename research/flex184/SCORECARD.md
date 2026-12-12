# Flexible deployment · keyless replication

**Second series, 12 fresh 25-identity histories.** One Debian host, one site, seven logical CPUs, identical test inputs and 25 signer processes. The first series and all adverse observations are retained below. The replacement run used [the batch controller](https://github.com/MontrealAI/CRYPTOGENESIS/tree/a2804bcee8f64b6287204720e9310d96c8bc8fe0/research/flex184) with the same producer and verifier. Archives contain new genesis keys' public policies and fresh signatures. They cannot reconstruct lost histories. No production default.

| Node layout | Setup wall / CPU s | CPU s per terminal | Saving | Peak sampled PSS MiB | Disk growth MiB | IPC MiB | In-window / total | Backlog cutoff / drained | In-window / through-drain terminals per s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 × 25 | 0.494 / 0.896 | 7.622 | 44.1% | 317.55 | 43.94 | 197.94 | 9 / 9 | 0 / 0 | 0.375 / 0.3745 |
| 5 × 5 | 0.609 / 1.305 | 8.870 | 34.9% | 382.66 | 43.95 | 198.13 | 9 / 9 | 0 / 0 | 0.375 / 0.3746 |
| 25 × 1 | 0.848 / 2.638 | 13.627 | reference | 698.63 | 43.98 | 199.06 | 8 / 9 | 1 / 0 | 0.333 / 0.3743 |

Medians of three clean repeats, excluding fault drills. Each terminal outcome is a payment, paid Job or refund. The 25-node repeat that missed cutoff drained its refund. With three observations per class the nearest-rank p95 and p99 equal the largest observation. There is insufficient data to estimate a production tail.

| Nodes | Payment latency s | Paid Job latency s | Refund latency s | Recovery s | Roles per unavailable node | Seats after group stop |
|---:|---|---|---|---:|---:|---:|
| 1 | 0.6735, 0.6488, 0.8600 | 3.3768, 3.4762, 3.8297 | 3.6842, 3.8479, 4.2679 | 0.869 | 25 | 0 |
| 5 | 0.7719, 0.6324, 0.8092 | 3.3637, 3.5861, 3.5648 | 3.5888, 3.9998, 3.9098 | 1.115 | 5 | 15 |
| 25 | 1.0015, 1.1332, 1.0478 | 4.7289, 5.0690, 5.0915 | 5.7168, 6.0053, 5.9355 | 1.397 | 1 | 16 |

Each arm certified eight blocks and passed cold replay with 608 performed duties including eight proposals, 416 inclusions, exact 17-of-25 quorums, one paid Job, one refund and zero final escrow. The two independent series agreed on the direction of the resource difference. These figures compare split deployments only. Neither series qualifies the Ubuntu control or a claim of superior efficiency to Ethereum.

### Replacement rotating runs

Each run used five local nodes on one machine, with a separate key pair per family and journal per role. There were 64 signer processes at 64 and 128. A fresh executor ran the complete 256 arm with 32 signer processes. The timelines and signer placements differ, so these runs demonstrate coverage only. The native parent had four or five voting seats. Each history contained one payment, one paid Job and one refund. All three settled within the offer window with no terminal backlog or escrow. Later rotations complete service-duty coverage. They are included in the cost and elapsed measurements.

| Active over service | Signer processes | Terminal height | Service blocks | Per phase performed / included | Setup wall s | Service + drain s | CPU s per terminal | Sampled peak PSS bytes |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 | 64 | 158 | 34 | 167 / 133 | 50.382 | 9.395 | 10.010 | 888667136 |
| 128 | 64 | 312 | 60 | 297 / 237 | 100.162 | 19.238 | 20.338 | 902750208 |
| 256 | 32 | 620 | 112 | 557 / 445 | 253.973 | 55.533 | 43.012 | 684113920 |

**256 passed on a fresh chain.** The independent reader checked 112 service proposals and 557 duties per phase, including 445 per phase in the exact native quorums. All 256 performed service duties over time. Each signer process held eight distinct policies and journals. A signer-process loss affects those eight roles. Node dependencies were 52, 51, 51, 51 and 51. This arm ran under higher background load. No matched performance inference.

The fresh 256 run used an explicit layout after the preceding 128 replay and the failed 256 prefix audit. To reproduce it from the pinned checkout, with the same environment and a separate private directory, run

```bash
"$PYTHON" -I -B - "$PRIVATE_EMPTY_DIR/layout.json" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
from common import c, placement
c.write(Path(sys.argv[1]),placement(256,5,32,5))
PY
taskset -c 0-6 "$PYTHON" -I -B batch.py lab "$PRIVATE_EMPTY_DIR" --layout "$PRIVATE_EMPTY_DIR/layout.json"
```

**512 held before startup.** For a 1,234-block compact trace, the 32-worker estimate including tmpfs was 3,397,739,356 bytes RAM and 2,645,214,044 bytes storage. Available after reserve was 2,826,570,957 bytes RAM and 2,590,252,647 bytes storage. The 16-, 64- and 512-worker plans also failed admission. This is a single-host resource limit. No 512, 1,024, 2,048 or larger execution or participation credit.

### 256 · earlier interrupted attempt, preserved separately

The second attempt started with 5,326,323,712 bytes available and a 1,065,264,742-byte RAM reserve. Five nodes, 64 signer processes and 256 independent keys per family. The producer stopped on its host headroom check at **h583 of 620**. The storage volume still had about 2 GB free against a 322 MB floor immediately after the stop. The guard combined RAM and disk, with no instantaneous breakdown retained. Subsequent measurement identified insufficient RAM to retry. This is an operational hold. The evidence does not identify a protocol limit.

[Prefix replay](prefix.py) authenticated 583 contiguous blocks. It verified 256 registered policies, 169 distinct service participants, 75 proposals and 372 duties including 297 certificate inclusions per phase. All three offers cleared exactly once. One paid Job, one refund, zero escrow. **87 identities lacked verified service duties.** No full timing or final journal inventory was emitted. The complete-arm reader refuses the partial bundle. No credit toward 512, 1,024 or 2,048.

At readmission, 2,028,331,008 bytes were available before a 405,666,201-byte reserve. The 64-worker forecast was 2,419,499,241 bytes including memory-backed storage. Both the 32- and 16-worker forecasts remained above the budget at 2,324,102,582 bytes using the observed memory floor. The stopped history was preserved before retrying on a new host. Dotty retains Ubuntu dispatch.

**Partial archive** · `Flex184-Partial256.zip` · SHA-256 `6b2bad76383d81c3b323df8eab15ed9d137a9034b727de8cc98caf72149694a0`. Verify that digest, extract into its own directory and run the prefix-only command against the public subdirectory.

```bash
"$PYTHON" -I -B prefix.py "$EXTRACTED/public" cd279a6d7d46b97ec966f09c9040878f93d536c2b62c5f9d856f0f79eaceb1ca
```

### Replay archives

Each private archive is bound by the following SHA-256 and the individual [inventory receipts](replication.json). The public aggregate includes the exact production and verification pins. See [instructions](README.md#independent-replay). For the five complete archives below, the four input documents per arm are the signed public history, launch record, completion record and recomputed result. Process, timing and availability samples are supervisor observations.

| File | SHA-256 |
|---|---|
| Flex184-Recovery25.zip | `39acc5d0c33e040b32d1bed50c490e761fc93a7d1d3ded8ea6123bb62949faa0` |
| Flex184-Repeats25.zip | `2a489be1c830845aa8e1046b304246d288c7315eca4b7599c681caefb45210af` |
| Flex184-Rotation64.zip | `44a4166602d705ba245778aad50f21c7a89d4c54912c33e4ec0d29c7faea19f8` |
| Flex184-Rotation128.zip | `3e67a63374d763405ca8975cabfec0a50c6ad4bc3e6c02773b59ef9aa2aeb979` |
| Flex184-Rotation256.zip | `c1e5c97bc2b2575db1ec0e7255ea0f48050a0b265f0de45681bba3dfb381f8fb` |

## First series and incident record

**Scope** · One Debian development host, one operator, one site. The [producer and reader](https://github.com/MontrealAI/CRYPTOGENESIS/tree/8551967a62915182bc258da1b5ff63134286eea5/research/flex184) used the unmodified U2 engine. These are unscored short diagnostics. No production default is selected. C$0 incremental.

## Within-driver replication test

All arms used CPUs 0–6 on the same shared development machine, fresh TEST genesis and disposable keys, exactly 25 voting identities and 25 signer processes. The only planned topology change was the number of verifying nodes. One payment, one funded Job and one refund were due at offsets 0, 1 and 2 seconds with an 8-second offer window. Each Job requires five actions and each refund two. No service credit for setup. The unit for CPU is one terminal outcome including refunds. A refund is never a successful payout.

One separate fault drill per layout preceded three counterbalanced fresh orders (1/5/25, 5/25/1, 25/1/5). All twelve histories verified through height 8. For each history, 8 scheduled proposals and 200 duties per voting phase were verified, including 136 per phase in certificates. Across all twelve this is 7,296 performed duties and 4,992 included. Every Job settled once, every refund returned once and final escrow was zero. Each voting phase had an exact quorum of 17 with both signature families.

| Nodes × identities per node | Setup wall / CPU s | Service + drain CPU s per terminal | Median sampled peak PSS MiB | Disk growth MiB | Socket payload MiB | Terminal by cutoff / after drain | Cutoff / drained backlog | Terminal per s in window / through drain |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 × 25 | 0.477 / 0.799 | 7.872 | 305.61 | 43.94 | 197.94 | 9 / 9 | 0 / 0 | 0.375 / 0.3745 |
| 5 × 5 | 0.600 / 1.159 | 9.228 | 368.83 | 43.95 | 198.13 | 9 / 9 | 0 / 0 | 0.375 / 0.3746 |
| 25 × 1 | 0.714 / 2.090 | 13.892 | 701.32 | 43.98 | 199.06 | 7 / 9 | 2 / 0 | 0.292 / 0.3622 |

Setup and resource columns give medians over the three clean repeats. Rates use totals across those repeats. Two refunds crossed the cutoff with 25 nodes. The one- and five-node layouts used 43.3% and 33.6% less service CPU per terminal than the split 25-node layout. Those percentages do not describe the integrated full-peer control or Ethereum.

| Nodes | Payment latency s | Paid Job latency s | Refund latency s | Fault recovery s | Roles dependent on one node | Nodes stopped / remaining seats |
|---:|---|---|---|---:|---:|---|
| 1 | 0.6232, 0.6374, 0.6591 | 3.5456, 3.4765, 3.5502 | 3.9424, 3.9514, 3.9118 | 1.045 | 25 | 1 / 0 |
| 5 | 0.7436, 0.8411, 0.9697 | 3.8037, 3.3477, 3.9131 | 4.1498, 3.7438, 4.4207 | 0.995 | 5 | 2 / 15 |
| 25 | 1.0404, 0.9239, 1.0542 | 4.9338, 5.1519, 5.4536 | 5.8544, 6.1111, 6.6929 | 1.443 | 1 | 9 / 16 |

Latency runs from due time to all-node acceptance. With three samples per class the nearest-rank p95 and p99 are both the maximum in each cell, too few for a reliable tail estimate. Recovery is one observation from the first stop to the resumed block, including restart, reconciliation and refusal probes. Withholding individual node tickets established dependency counts. The drill terminated the listed quorum-breaking group of processes after funding, then restored their state, reconnected a signer and retried the same precommit. A site failure removes all 25. This driver requires every duty and does not demonstrate continued progress through a smaller outage.

The OS measurements are local observations, not independently attested telemetry. PSS was sampled at phase and block boundaries, so brief peaks can be missed. Files were memory-backed. Block-device counters reported zero. IPC used Unix sockets and shared files, with zero network payload. The IPC column counts framed JSON payload, excluding framing and file reads. No isolated Ubuntu RAM ceiling or physical disk, TLS or WAN result can be inferred.

## Rotating coverage

Five nodes, same CPU affinity and compact workload. One fresh engineering arm at each count. Each run certified all three outcomes within the window with zero final backlog and zero escrow. Assignment and certification refer to service heights, excluding enrollment. Four or five identities voted simultaneously.

| Active over service | Signer processes | Terminal height | Service blocks | Per phase performed / included | Setup wall s | Service + drain s | Peak sampled PSS bytes |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 64 | 64 | 158 | 34 | 167 / 133 | 47.706 | 9.629 | 899837952 |
| 128 | 64 | 312 | 60 | 297 / 237 | 93.081 | 16.104 | 910915584 |

Coverage rotations after the last outcome still count towards service and drain. At 128, the initial one-process-per-role peak forecast was 2,967,803,904 bytes on a 3,389,095,936-byte available host before the 20% reserve. The admitted 64-process configuration forecast 2,067,965,952 bytes. Each process then held two separately journaled identities. The change in signer placement prevents attributing the scaling difference to validator count alone.

## Adverse observations and open work

- An initial four-role instrumentation attempt could not read process I/O counters after restricting process inspection. Replaced that measurement with OS resource usage counters. Preserved the restriction.
- The first five-node loss drill stopped at height 2 when a leader that had already prevoted rejected a repeated proposal as stale. The recovery driver now retains the existing proposal and requests only missing votes. Repeated all layouts on the corrected producer. No relaxation of the signer.
- Six offline checks passed for schedules, companion placements, role placement, malformed routes and journal locking. Nineteen altered-transcript checks rejected missing duties outside quorum, missing families, signature substitution, altered placement, short inclusion, invalid anchor or state, missing refund, duplicate block, absent recovery evidence and journal omission.
- 256 began with 64 signer processes, five nodes, committee size five and target h620. Admission counted tmpfs against RAM, with projected RAM 2,287,058,136 bytes, available 2,939,330,560 and reserve 587,866,112. The last observed producer file count was 301 seals. The development executor disconnected. The cause is unknown. No certification or advancement credit is claimed for this interrupted attempt.
- [Original full-peer U2 control](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7659222920) is retained unchanged. Its 34-payment Ubuntu smoke had 25 integrated peers versus one Ethereum stack. [Dotty's replication control](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7659688346) last reported provisioning only. No matched cross-chain result. Native finality here requires proposal-bound prevotes, precommits and native application certification. The private Ethereum reader checks signed consecutive FFG checkpoint links and execution evidence under its restricted fixture. Epoch timing, participation and outage tolerance are different. Do not transfer the 17-of-25 calculation to Ethereum.

[Inventory commitments](receipts.sha256) identify the 14 successful isolated public replays. They are digests of canonical file inventories. The original archives were on the disconnected development executor and could not be exported. These hashes cannot substitute for the original transcripts. Use the runner to generate fresh independently replayable bundles. The original 25 and rotating measurements used the producer entry point directly, serially. The second series used the unattended controller. The physical Ubuntu launcher still requires a workstation check.
