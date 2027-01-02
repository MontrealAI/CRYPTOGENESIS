# COMMITTEE Ω — actual local 49-peer shared-packet caching

A distinct disposable native R3.18 TEST fixture, not a continuation of
[the earlier H66 delta-only fixture](https://github.com/MontrealAI/CRYPTOGENESIS/blob/454f7856863c27dfc333b7c50f767a3730fa8324/research/r318_mixed_lab/COMMITTEE-FORTYNINE-CHANNELS-VIEWCHANGE.md).
The implemented shared packet cache is the same principle as the
[matched signer-free transport experiment](https://github.com/MontrealAI/CRYPTOGENESIS/blob/0ed30db9f2cda48b126c5bcc5e17cc2f1fc7ee8d/research/r318_mixed_lab/COMMITTEE-SHARED-PACKET-CACHE.md):
cross-endpoint reuse of exact packet bytes only after native inbox admission,
scoped to the same authenticated height and context. Every newly observed
packet still passes the native validator.

## Actual peer settlement and detached verification

52 disposable eligible identities, 49 synthetic operator labels, certified
4 → 7 → 49-seat transitions. All 49 actual local native Stores independently
authenticated the same H65 prefix; bootstrap 509,666 ms. Sixteen processes,
including first proposer v25, were then stopped before the voting round.
The surviving 33 signed the timeout quorum and successor v26 certified the
unchanged original signed payment in round one at H66. All 33 final native
Stores matched the same certified tip and state; actual controller source
markers counted 29 local-quorum and 4 peer-sync. The stopped 16 stayed H65.
No assertion of independently administered or Internet-distributed operators.

Detached verification: 66 native blocks; 1,610 native plus 200 round
signature components, **1,810 authentic accepted and all 1,810 one-bit
alterations refused**; eight transition refusals and seven additional
semantic/duplicate refusals. Exact original native certificate, block,
receipt and final state reproduced; all 33 peer seals verified.
One billion TEST conserved.

The original native v1 codec refuses the 3,654,867-byte semantic seal.
Eight separately bounded components plus manifest total 3,655,737 bytes,
largest 927,335 bytes. Eight adverse frame refusals. The actual successor
published one captured 101-packet snapshot across five bounded phase
channels (2,770,928 bytes of packet content); native authentication and
legacy logical-count refusal independently checked, three adverse channel
inputs refused. Native signature, quorum, authority and wire bounds
unchanged.

## Actual scoped HTTP counters

| Metric | Earlier distinct delta-only H66 fixture | This shared-cache H66 fixture |
| --- | ---: | ---: |
| Packet HTTP response-body bytes | 2,931,104,044 | 152,464,101 |
| Packet HTTP requests | 34,572 | 30,987 |
| Unchanged manifest polls skipped | 12,019 | 12,054 |
| Unique cached packet bytes (sum of peer counters) | 119,156,414 | 119,431,374 |
| Shared native-authorized content hits | not implemented | 101,149 |
| Native-authorized cached content bytes (sum of peer counters) | not measured | 119,431,374 |

This is **94.80% lower measured packet response-body bytes** and 10.37%
fewer packet requests than the earlier, separately generated 49-process
fixture. The two native origins and actual timing/peer synchronization
paths differ; the ratio is a descriptive cross-fixture comparison,
not a matched causal effect or a bound on total network traffic. Counters
exclude unmeasured TCP/TLS framing, requests outside the packet retrieval
counter, and other resource use. The separate matched signer-free controls
remain the appropriate evidence of causal scoped transfer reductions
(95.27–95.29%). No claim of field throughput, wall-clock or CPU superiority.

The shared-cache integration passed this particular actual loopback native
settlement trial. It is still a research controller, not a deployed wire
protocol or an independently operated production network. No universal
optimality, independent custody, production-scale DoS or sustained field
liveness qualified. Prior histories and frozen R3.18 unchanged. All 163
formal operational cases HOLD, W28 five PASS / six HOLD. No real SOV,
financial activation or incremental expenditure (C$0).
