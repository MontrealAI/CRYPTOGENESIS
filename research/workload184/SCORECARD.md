# 192-validator capacity and operating cost

**No layout has qualified for independent operation.** The 50/50 payment screen favored 3 × 64 and 4 × 48 at higher demand. The cross-heavy screen favored 2 × 96. The latter used the least total CPU and had the shortest full replay. That points to different experiments for different users. It does not establish an operating-cost winner.

This adds the [approved C1 comparison](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7654119737) to the [payment sweep](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7654197676) and [funded work results](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7654167608). The earlier acceptance rules and run records are unchanged. [Recomputed tables](evidence/history192.json) · [C1 targets and schedule digests](evidence/scorecard.json) · [Gate checker](scorecard.py) · [Participation test](evidence/economics.json)

## Capacity and cost at the same demand

**Historical, signed offline TEST** on a shared host. One CPU per service path. Payment capacity below is the median verified rate by cutoff at the highest contiguous offer passing three 16-second repeats under the original limits. It is a short screen. The mixed Job test used separate software and local Jobs interleaved with payments. Job counts show on-time payouts from 12 offers. All 12 eventually paid in each layout.

| Layout | 50/50 payment screen, verified/s | CPU-s per on-time payment at 1/s | Timely at 1/s | Paid Jobs by cutoff | Sustained C1 payments/s and Jobs/s | Full CAD per payment and Job |
|---|---:|---:|---:|---:|---|---|
| 2 × 96 | 1.0000 | 0.625 | 48/48 | 8/12 | Unqualified | Unknown |
| 3 × 64 | 1.4375 | 0.601 | 48/48 | 8/12 | Unqualified | Unknown |
| 4 × 48 | 1.4375 | 0.590 | 47/48 | 9/12 | Unqualified | Unknown |

The CPU columns use total service CPU through drain divided by on-time closures at that rate. Per-repeat ranges were 0.595–0.651, 0.572–0.623 and 0.567–0.635 CPU-s respectively. The ranges overlap. The 4 × 48 row includes work on the one late payment and gives it no throughput credit. All three passed the old limits. The old rule allowed a pending payment. Reusing those passes as C1 would overstate the evidence.

| Layout | 25% cross, verified/s | 50% cross, verified/s | 75% cross, verified/s | Service CPU-s per timely payment at 1/s for 25% / 50% / 75% cross |
|---|---:|---:|---:|---|
| 2 × 96 | 1.5000 | 1.0000 | 1.1875 | 0.439 / 0.625 / 0.738 |
| 3 × 64 | 1.5000 | 1.4375 | 1.0000 | 0.436 / 0.601 / 0.726 |
| 4 × 48 | 1.9375 | 1.4375 | 1.0000 | 0.428 / 0.590 / 0.707 |

**Where demand changed the result.** At 75% cross and one offer/s, 4 × 48 used the least measured service CPU per on-time outcome. At 1.25 offers/s only 2 × 96 passed all three repeats. With 25% cross, only 4 × 48 passed at 2/s. In the 50/50 mix, one 939 ms block at 1.25/s ended the 2 × 96 contiguous passing range. Its later 3/3 at 1.50/s remains visible. Keep 2 × 96 as the lead candidate. No full-cost crossover has been observed.

| Payment campaign | Full CPU-s per on-time outcome | Full replay s | Proof feed MiB | History MiB | Peak process MiB | Verified by cutoff / eventual |
|---|---:|---:|---:|---:|---:|---:|
| 2 × 96 | 1.607 | 102.91 | 746.52 | 574.75 | 63.8 | 979 / 1,164 |
| 3 × 64 | 1.933 | 116.24 | 902.80 | 694.87 | 65.7 | 935 / 1,164 |
| 4 × 48 | 2.036 | 122.50 | 1,056.47 | 813.03 | 69.3 | 991 / 1,164 |

Whole-campaign CPU includes setup, relay, proof verification, drain and recovery across **all loads**. Setup accounts for 443.90 of the 444.86 CPU-s difference between 2 × 96 and 4 × 48. A one-time setup saving can disappear during sustained service. None of these from-genesis replays met 30 seconds. They are different from a witnessed site restore. Backup replication, WAN, operator labor and standby costs at a common load are missing.

The earlier [joint screen](evidence/joint-screen.zip) used much shorter histories. Its 13.80, 14.57 and 16.99 second replay times cannot replace the longer results. [Full payment archive](evidence/busy192-sweep.zip) · [Excluded interrupted attempt](https://github.com/MontrealAI/CRYPTOGENESIS/blob/5f19e6b51c0e69e1718e548fe023759eed0ea67c/scripts/scale_test/receipts/busy192-interrupted.zip)

### Jobs in the earlier mixed diagnostic

| Layout | Local paid Jobs by cutoff at lower aggregate load | Local Job event CPU-s per eventual payout | Entire mixed campaign CPU-s | Keyless replay s | Passed windows |
|---|---:|---:|---:|---:|---:|
| 2 × 96 | 5/6 in 36 s | 1.841 | 287.93 | 16.97 | 3/6 |
| 3 × 64 | 5/6 in 36 s | 1.597 | 322.98 | 15.82 | 5/6 |
| 4 × 48 | 6/6 in 36 s | 1.668 | 361.74 | 20.26 | 4/6 |

The event CPU column is attributable to the five Job actions across both loads. It excludes shared overhead. All nine lower-rate windows passed their own rules. At one aggregate offer/s with 75% cross-pool payments every layout had two late outcomes. The [18 original window records and inventory](evidence/mixed-jobs.zip) cover 12 local Jobs and 24 payments per layout. No isolated 0.1 Job/s test, remote Job payout or Job capacity ranking follows from them. Both historical archives carry commitments and measurement records. Their underlying signed histories are outside this bundle.

## Future independent comparison

**HOLD at the independent 2 × 49 pilot.** The [protected intake](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653286420) still needs two overlapping authorized reservations, measured spare resources and both directed links, independent administration, exclusive signer, journal and storage custody, deployment pins, backup availability and a separate accepted witness. No seat, permission, cost or approval can be inferred from a local receipt. Every participating pool needs independent control. Within each pool, enforce the existing operator and fault-domain bounds too. One common beneficial owner controlling separate labels does not qualify.

| Workload | Base | Second level only after that workload and layout pass 3/3 | Timed duration per repeat, base / second |
|---|---:|---:|---:|
| Finalized native payments | 1/s | 2/s | 2,400 / 1,200 s |
| Completed funded Jobs | 0.1/s | 0.2/s | 24,000 / 12,000 s |

Separate the workloads. Rotate layout order across three fresh repeats. Exclude 120 warmups and drain before each timed run. Use 2,400 time-scheduled offers, exactly 1,200 per route. The [schedule generator](scorecard.py) binds role-independent identifiers, arrival times, amounts and source/destination pool indices across 36 cases. For every two offers, one stays local and one reaches the next pool. A remote Job requires a proof-bound payout that closes the original obligation exactly once. No remote Job has been substituted with two independent transactions.

Report nearest-rank p95 and p99 for each route and repeat. For 1,200 observations the p99 is order 1,188. Orders 1,181–1,195 give about 95.9% pointwise coverage under independent continuous observations. Correlation and small repeat counts limit inference. Show the maxima and dispersion too. The Job clock runs from the start of funding submission through finalized payout. Subtract only measured off-chain work for the chain-and-client elapsed time. Report scheduled-offer latency separately.

Require every offered outcome within the agreed limits, including queueing. Maximum and p99 at most 750 ms per block, 2 s per cross-pool payment and 10 s per complete Job. A local transfer has one block. Measure outstanding work immediately before quarter boundaries. Require no increase above the first observation and no positive linear trend. Count by-cutoff and drain completions separately. No rejected, missing, duplicate, misdirected or open obligation. Require signed dual-family replay, controlled refund and duplicate refusal, full lifecycle checks, real site and link loss and independent restoration within 30 s of restored availability. Preserve every failed stage and never erase an earlier pass.

Cost each repeat using one consolidated ledger across operators. Include hardware amortization or hosting, power, labor, standby, storage, network, relays, verification, backup copies and transfers, recovery, and the witness. Allocate shared services once. Document bundled components as zero additional line items with invoice or metering references. Divide measured and estimated CAD separately by verified timely outcomes at the same load. Record CPU, memory, storage, traffic and recovery alongside the currency range. The checker requires an independently accepted record digest for the arithmetic, full base evidence binding for a doubled row, and nonoverlapping full-cost ranges before identifying a lowest-cost layout among comparable alternatives. It cannot authenticate an operator or sign off a deployment. The separate review must reconcile names to real control and verify identical resource budgets. No new benchmark bill was incurred. Gross operating costs remain unknown.

## Independent operator economics

**Zero-fee demand covers zero positive operating cost from fees.** The valueless TEST units contribute C$0 revenue by design. At 10% of break-even fee revenue per transaction and 50% of planned demand an operator covers 5% of fixed running cost. At 10% of each it covers 1%. These are dimensionless sensitivity cases. Actual break-even requires trustworthy cost and demand observations for each operator. For positive demand, the required net fee per outcome is uncovered operating cost divided by verified volume and the operator's realized fee share. If no fees arrive, an independently funded service budget would have to cover the entire shortfall. None was authorized or assumed.

The [splitter and registry test](economics.py) exercises the installed five-seat TEST fee arithmetic and 3,840 deterministic ordinary draws at fixed pool size. The 100% validator share gives 12 TEST per active payee on a 60 TEST local transfer and 3 TEST each across five 3 TEST Job charges without rotation. This is the separate committee fixture. The 4-validator W1 fee collector is different.

| Eligible pool size | Eight records of a common operator, expected gross selection credit vs one | Probability the draw is refused for concentration |
|---:|---:|---:|
| 96 | 5.86× | 5.39% |
| 64 | 4.93× | 11.36% |
| 48 | 4.10× | 18.87% |

**Common ownership matters even if the committee rejects two seats from one operator.** Given k eligible records of the same owner in N records, a five-seat ordinary draw selects exactly one with probability k C(N−k,4) / C(N,5). Divide by 5/N for the displayed multiple. Two or more common-owner seats fail the whole draw and get zero credit. The actual verifier rejected 368 of 3,840 controlled draws across k = 1, 2, 4, 8, 16. The model assigns equal exposure per accepted duty, no redraw, and no additional eligibility cost. It excludes coverage priority, disjoint handoffs, and ownership verification outside the registry. If identities were incorrectly attributed to unrelated operators, the corresponding equal-weight exposure would scale as k. These are conditional gross incentives. No illicit admission, net profit, on-chain identity creation or real operator revenue was demonstrated. Verify beneficial ownership, unique custody and effective control before counting identities as independent. Test reward per unit of verified service and per real operator before expansion. No compensation or consensus change is made here.
