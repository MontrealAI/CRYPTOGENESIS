# Flexible deployment • engineering scorecard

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
- 256 began with 64 signer processes, five nodes, committee size five and target h620. Admission counted tmpfs against RAM, with projected RAM 2,287,058,136 bytes, available 2,939,330,560 and reserve 587,866,112. The last observed producer file count was 301 seals. The development executor disconnected. The cause is unknown. No certified height, complete participation or advancement credit is claimed. 512, 1,024, 2,048 and higher remain on hold.
- [Original full-peer U2 control](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7659222920) is retained unchanged. Its 34-payment Ubuntu smoke had 25 integrated peers versus one Ethereum stack. [Dotty's replication control](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7659688346) last reported provisioning only. No matched cross-chain result. Native finality here requires proposal-bound prevotes, precommits and native application certification. The private Ethereum reader checks signed consecutive FFG checkpoint links and execution evidence under its restricted fixture. Epoch timing, participation and outage tolerance are different. Do not transfer the 17-of-25 calculation to Ethereum.

[Inventory commitments](receipts.sha256) identify the 14 successful isolated public replays. They are digests of canonical file inventories. The original archives were on the disconnected development executor and could not be exported. These hashes cannot substitute for the original transcripts. Use the runner to generate fresh independently replayable bundles. All original 25 and rotating measurements used the producer entry point directly, serially. The unattended wrapper and physical launch require their own end-to-end check.
