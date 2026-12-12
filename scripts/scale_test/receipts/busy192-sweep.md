# 192 eligible TEST validators under load

**Keep 2 × 96 on the shortlist for cross-pool-heavy traffic. Hold independent live testing.** It retained the smallest setup and replay cost. Almost all its CPU savings came from setup. At the highest common passing rate for each traffic mix, 4 × 48 delivered more on-time work per service CPU-hour than 2 × 96 on all nine paired traces.

| Traffic | First choice for the next comparison | Highest passing offer/s | Median verified/s | Median verified/service CPU-h |
| --- | --- | --- | --- | --- |
| 75% local | 4 × 48 | 2.00 | 1.9375 | 8,058 |
| 50% local | 4 × 48 and 3 × 64 tied on throughput | 1.50 | 1.4375 each | 5,937 and 5,855 |
| 75% cross-pool | 2 × 96 | 1.25 | 1.1875 | 4,700 |

**What the results support.** Choose 4 × 48 as the initial busy offline comparison for predominantly local and mixed traffic. For mixed traffic, the 1.4% median efficiency difference falls within overlapping ranges. Keep 3 × 64 as a diagnostic control. Its lower campaign cost makes it relevant when setup and recovery recur often. For cross-heavy traffic at one offer/s, 4 × 48 produced 5,148 on-time payments per service CPU-hour versus 4,896 for 2 × 96. If demand rises above that step, only 2 × 96 passed all repeats at 1.25/s. Its edge is narrow. Both alternatives missed the same trace by a single additional unfinished payment.

**Cost depends on the time horizon.** Relative to 4 × 48, 2 × 96 consumed 22.0% less full campaign CPU and recovered 16.0% faster. Setup alone accounts for 443.90 of the 444.86 CPU-seconds saved. During measured service, 4 × 48 used 2.5% less CPU and closed 991 payments on time versus 979. Across the full load ladder including overload, service-only output was 4,818, 4,551 and 5,002 on-time payments/CPU-h for 2, 3 and 4 pools respectively. These are descriptive totals over the same offered mix, separate from the passing limits. At fixed 192, moving from two to three pools raised total CPU by 14.9% and reduced on-time work by 44 payments. From three to four, CPU grew 11.7% for 56 more on-time payments (+6.0%). Neither step paid for itself across this campaign. Changing grouping at fixed population also changes pool size, so these comparisons do not isolate the effect of adding a pool at fixed size.

**First constraints by layout**

* **2 × 96.** At two mostly-local offers/s, seed E ended with two in flight while D and F each ended with one. At 1.25 mixed, seed F took 939.32 ms to finalize the claim block of a cross-pool payment. The limit was 750 ms. The full payment took 1,671.67 ms. All three later mixed runs at 1.5 passed, but the earlier miss breaks the required continuous sequence. Calling 1/s a physical ceiling would overstate the evidence. At 1.5 cross-heavy, every seed exceeded CPU and cross-pool latency limits and ended with three pending.
* **3 × 64.** At two mostly-local offers/s, every seed breached the backlog and cross-pool latency limits. In D and E only 76.3% and 84.1% of elapsed event time was CPU time, so scheduling or I/O may have affected the gap. At 1.75 mixed, the queue grew and CPU exceeded budget in all three repeats. At 1.25 cross-heavy, F needed 16.07 CPU-seconds and ended with two pending.
* **4 × 48.** At 2.25 mostly-local and 1.75 mixed, every repeat exceeded CPU, queue and cross-latency budgets. At 1.25 cross-heavy F ended with two pending despite using only 15.12 CPU-seconds. Average CPU demand alone would have missed this failure.

All nine layout and mix combinations encountered a failed step. In **every** repeat on every layout, measured CPU exceeded the one-core budget by 2.25 mostly-local, 1.75 mixed and 1.5 cross-heavy offers/s. One local event used about 311–324 ms of CPU versus 937–970 ms for a cross-pool event, averaging each class over all measured events per layout. The three certified cross-pool legs share the same serialized service path. Component-level cryptographic and intersite causes cannot be isolated here.

**Evidence.** All three layouts passed the offline safety and lifecycle checks. The nine domains recorded 14,202 verified fixture duties and 11,988 certified blocks. Each layout reconciled 120,000 TEST with zero in transit and zero application escrow, then passed fresh keyless replay. Of 135 windows, 65 passed and 70 breached at least one service threshold. All 3,492 measured payments settled, 2,905 on time and 587 late, plus 540 excluded warmups. Failed windows remain in the archive. This evidence is separate from the [funded-Job exercise](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653890143).

## Decision and next experiment

**GO for further offline evaluation of 2 × 96. HOLD for independent live 2 × 96.** Keep [2 × 49 first](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653286420). Its independent pass is outstanding. Do not inherit any authorization from the pilot. For 2 × 96, the deployment authority and runtime lead must bind the installed build, two enrollment sets, schedules, workload and faults. The two host owners and operators must attest overlapping, noncompeting C$0 capacity through recovery including support services. Both network operators must supply directed throughput and RTT. The second site administrator and operator group must accept independent operation. Local custodians must attest exclusive signer, journal and storage control. The separate witness administrator must accept both chains, backup access and independent recovery. No qualifying receipts for these gates were established here.

Next, repeat the three layouts in longer, counterbalanced windows on isolated cores, swapping CPU assignments and rebuilding fresh histories. Predeclare new seeds and test around the ambiguous points first. Prioritize mixed 1.25 and 1.5/s to check whether the 939 ms claim recurs, then cross-heavy 1.125, 1.25 and 1.375/s and mostly-local 1.75 and 2/s. Record per-leg CPU and scheduling delay. Retain fixed total CPU before testing additional per-pool parallelism separately. Only after the site gates pass, measure live rotation under load, actual WAN bytes, custody, quorum loss, independent restore and durable readback.

Keep pool count and membership governed and adjustable. Add pools when repeatable gains in required on-time work exceed full incremental CPU cost and all safety, latency, concentration and recovery limits still pass. Resize at fixed count when enrollment, duty coverage, concentration or recovery binds. The research cases set no production defaults. No change to the first pilot, 100-validator pair, protected release, frozen specification, either signature family or real-SOV state. No launch credit toward the independent 10,000 concurrently active TEST validators performing real duties. No publication or activation authority.

## Highest continuous passing offers

Traffic is the share of cross-pool payments. Figures show the median and the observed minimum–maximum across D, E and F. Offers are aggregate payments per second. Verified throughput counts only closures inside the window. A single payment may finish late under the pass rule. Each late payment earns zero throughput credit.

| Cross | Layout | Offer/s | Verified/s | Verified/CPU-h | Late D/E/F | First failed offer/s |
| --- | --- | --- | --- | --- | --- | --- |
| 25% | 2 × 96 | 1.5 | 1.5000 (1.5000–1.5000) | 7,900 (7,811–8,039) | 0 / 0 / 0 | 2 |
| 25% | 3 × 64 | 1.5 | 1.5000 (1.5000–1.5000) | 8,138 (7,974–8,175) | 0 / 0 / 0 | 2 |
| 25% | 4 × 48 | 2 | 1.9375 (1.9375–2.0000) | 8,058 (7,790–8,067) | 0 / 1 / 1 | 2.25 |
| 50% | 2 × 96 | 1 | 1.0000 (1.0000–1.0000) | 5,738 (5,528–6,046) | 0 / 0 / 0 | 1.25 |
| 50% | 3 × 64 | 1.5 | 1.4375 (1.4375–1.5000) | 5,855 (5,762–5,897) | 1 / 1 / 0 | 1.75 |
| 50% | 4 × 48 | 1.5 | 1.4375 (1.4375–1.5000) | 5,937 (5,532–6,120) | 1 / 0 / 1 | 1.75 |
| 75% | 2 × 96 | 1.25 | 1.1875 (1.1875–1.2500) | 4,700 (4,664–4,927) | 1 / 0 / 1 | 1.5 |
| 75% | 3 × 64 | 1 | 1.0000 (1.0000–1.0000) | 4,948 (4,843–5,092) | 0 / 0 / 0 | 1.25 |
| 75% | 4 × 48 | 1 | 1.0000 (1.0000–1.0000) | 5,148 (4,954–5,181) | 0 / 0 / 0 | 1.25 |

## At the highest offer all three layouts passed for each mix

Compare the same load before interpreting CPU efficiency. Each percentage uses the same seed on 2 × 96 as its denominator. Positive values favor the listed alternative.

| Cross | Layout | Offer/s | On time D/E/F | Verified/CPU-h | Difference D/E/F | Cross p99 ms |
| --- | --- | --- | --- | --- | --- | --- |
| 25% | 2 × 96 | 1.5 | 24 / 24 / 24 | 7,900 (7,811–8,039) | reference | 967 |
| 25% | 3 × 64 | 1.5 | 24 / 24 / 24 | 8,138 (7,974–8,175) | +0.9% / +1.7% / +4.2% | 1,109 |
| 25% | 4 × 48 | 1.5 | 24 / 24 / 24 | 8,362 (7,917–8,520) | +0.2% / +6.0% / +7.1% | 933 |
| 50% | 2 × 96 | 1 | 16 / 16 / 16 | 5,738 (5,528–6,046) | reference | 1,059 |
| 50% | 3 × 64 | 1 | 16 / 16 / 16 | 5,928 (5,774–6,290) | +3.3% / +4.0% / +4.5% | 977 |
| 50% | 4 × 48 | 1 | 16 / 16 / 15 | 6,295 (5,673–6,346) | +10.6% / +4.1% / +2.6% | 952 |
| 75% | 2 × 96 | 1 | 16 / 16 / 16 | 4,896 (4,832–4,906) | reference | 969 |
| 75% | 3 × 64 | 1 | 16 / 16 / 16 | 4,948 (4,843–5,092) | +0.8% / +5.4% / -1.1% | 949 |
| 75% | 4 × 48 | 1 | 16 / 16 / 16 | 5,148 (4,954–5,181) | +1.0% / +7.2% / +5.1% | 937 |

## Latency and cost at each passing limit

Each latency pair is the median of the three window p95 values and the median of their p99 values in milliseconds. The maximum cross p99 shows the worst repeat. CPU seconds include the full drain.

| Cross | Layout | Offer/s | Block p95 / p99 | Cross p95 / p99 | All payments p95 / p99 | Max cross p99 | CPU s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 25% | 2 × 96 | 1.5 | 326 / 343 | 967 / 967 | 934 / 967 | 1,014 | 10.94 |
| 25% | 3 × 64 | 1.5 | 329 / 492 | 1,109 / 1,109 | 1,034 / 1,109 | 1,939 | 10.62 |
| 25% | 4 × 48 | 2 | 302 / 327 | 1,329 / 1,329 | 1,182 / 1,329 | 1,346 | 14.28 |
| 50% | 2 × 96 | 1 | 333 / 355 | 1,059 / 1,059 | 1,059 / 1,059 | 1,125 | 10.04 |
| 50% | 3 × 64 | 1.5 | 311 / 382 | 1,456 / 1,456 | 1,328 / 1,456 | 1,467 | 14.37 |
| 50% | 4 × 48 | 1.5 | 310 / 326 | 1,501 / 1,501 | 1,385 / 1,501 | 1,738 | 14.12 |
| 75% | 2 × 96 | 1.25 | 294 / 331 | 1,196 / 1,196 | 1,143 / 1,196 | 1,349 | 14.61 |
| 75% | 3 × 64 | 1 | 286 / 316 | 949 / 949 | 949 / 949 | 1,033 | 11.64 |
| 75% | 4 × 48 | 1 | 279 / 304 | 937 / 937 | 937 / 937 | 939 | 11.19 |

The local and cross-pool rates use the same whole service CPU denominator. Values are medians of separate ratios. Proof volume includes every measured payment through drain. Growth counts compressed public blocks added during a window. RSS is the main process high-water mark through the window.

| Cross | Layout | Offer/s | Local/CPU-h | Cross/CPU-h | Proof KiB/payment | Growth MiB | RSS MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 25% | 2 × 96 | 1.5 | 5,925 | 1,975 | 201.6 | 3.64 | 57.5 |
| 25% | 3 × 64 | 1.5 | 6,103 | 2,034 | 201.6 | 3.64 | 60.0 |
| 25% | 4 × 48 | 2 | 6,031 | 2,017 | 201.6 | 4.86 | 64.2 |
| 50% | 2 × 96 | 1 | 2,869 | 2,869 | 269.1 | 3.24 | 56.2 |
| 50% | 3 × 64 | 1.5 | 2,948 | 2,948 | 269.2 | 4.86 | 61.2 |
| 50% | 4 × 48 | 1.5 | 3,060 | 2,886 | 269.1 | 4.86 | 64.3 |
| 75% | 2 × 96 | 1.25 | 1,227 | 3,695 | 336.7 | 5.07 | 57.5 |
| 75% | 3 × 64 | 1 | 1,237 | 3,711 | 336.7 | 4.05 | 58.8 |
| 75% | 4 × 48 | 1 | 1,287 | 3,861 | 336.7 | 4.05 | 62.0 |

## First failed step

D, E and F are in order. Q means more than one unfinished payment at cutoff, G means the queue grew from zero to midpoint and grew again by cutoff, C means more than 16 CPU-seconds, X means cross-pool p99 exceeded 2,000 ms, F means block p99 exceeded 750 ms. Queue counts include work in service. The last column is the lowest ratio of event CPU to elapsed service time. A low ratio can reflect host scheduling or I/O.

| Cross | Layout | Offer/s | Failed limits D · E · F | Queued 8s D/E/F | Queued 16s D/E/F | Max CPU s | Max cross p99 ms | Min CPU share |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 25% | 2 × 96 | 2 | pass · Q · pass | 1 / 0 / 1 | 1 / 2 / 1 | 15.03 | 1,361 | 99.7% |
| 25% | 3 × 64 | 2 | Q+G+X · Q+X · Q+G+C+X | 3 / 0 / 2 | 8 / 4 / 7 | 16.63 | 4,791 | 76.3% |
| 25% | 4 × 48 | 2.25 | Q+G+C+X · Q+G+C+X · Q+G+C+X | 3 / 5 / 5 | 5 / 6 / 6 | 18.48 | 3,882 | 90.7% |
| 50% | 2 × 96 | 1.25 | pass · pass · F | 0 / 0 / 0 | 0 / 0 / 1 | 12.51 | 1,756 | 99.6% |
| 50% | 3 × 64 | 1.75 | Q+G+C+X · Q+G+C+X · Q+G+C+X | 2 / 6 / 2 | 4 / 11 / 5 | 20.05 | 7,344 | 83.2% |
| 50% | 4 × 48 | 1.75 | Q+G+C+X · Q+G+C+X · Q+C+X | 4 / 3 / 4 | 8 / 5 / 4 | 19.58 | 5,146 | 96.3% |
| 75% | 2 × 96 | 1.5 | Q+G+C+X · Q+G+C+X · Q+C+X | 1 / 2 / 3 | 3 / 3 / 3 | 18.36 | 3,387 | 99.3% |
| 75% | 3 × 64 | 1.25 | pass · pass · Q+G+C | 1 / 1 / 1 | 1 / 0 / 2 | 16.07 | 1,718 | 97.5% |
| 75% | 4 × 48 | 1.25 | pass · pass · Q+G | 0 / 1 / 1 | 1 / 0 / 2 | 15.12 | 1,614 | 100.0% |

## All measured attempts including overload

| Cross | Layout | Windows | Pass | Offered | On time | Late local | Late cross | CPU s | Longest drain s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 25% | 2 × 96 | 15 | 8 | 444 | 390 | 38 | 16 | 215.7 | 9.37 |
| 25% | 3 × 64 | 15 | 6 | 444 | 369 | 55 | 20 | 218.1 | 7.49 |
| 25% | 4 × 48 | 15 | 9 | 444 | 398 | 32 | 14 | 207.1 | 5.13 |
| 50% | 2 × 96 | 15 | 8 | 360 | 309 | 28 | 23 | 232.7 | 11.04 |
| 50% | 3 × 64 | 15 | 9 | 360 | 303 | 29 | 28 | 233.0 | 8.56 |
| 50% | 4 × 48 | 15 | 9 | 360 | 317 | 19 | 24 | 225.1 | 5.62 |
| 75% | 2 × 96 | 15 | 6 | 360 | 280 | 20 | 60 | 283.0 | 14.42 |
| 75% | 3 × 64 | 15 | 5 | 360 | 263 | 25 | 72 | 288.5 | 14.09 |
| 75% | 4 × 48 | 15 | 5 | 360 | 276 | 21 | 63 | 281.0 | 13.28 |

## Full signed histories

| Layout | Duties | Distinct performers | In certificates | Blocks | On time | Late | Warmups |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2 × 96 | 3156 | 192 | 186 | 3674 | 979 | 185 | 180 |
| 3 × 64 | 4734 | 192 | 186 | 3996 | 935 | 229 | 180 |
| 4 × 48 | 6312 | 192 | 188 | 4318 | 991 | 173 | 180 |

| Layout | Setup CPU s | Windows CPU s | Cold CPU s | Total CPU s | Wall s | Recovery s | On time/full CPU-h |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2 × 96 | 624.42 | 731.45 | 101.10 | 1,573.24 | 1,419.65 | 102.91 | 2,240.21 |
| 3 × 64 | 843.78 | 739.60 | 107.57 | 1,807.01 | 1,718.05 | 116.24 | 1,862.75 |
| 4 × 48 | 1,068.32 | 713.20 | 120.31 | 2,018.10 | 1,677.19 | 122.50 | 1,767.80 |

| Layout | Main RSS MiB | Replay RSS MiB | Sum of peaks MiB | Proof MiB | Disk MiB | Disk growth after opening MiB |
| --- | --- | --- | --- | --- | --- | --- |
| 2 × 96 | 63.8 | 63.8 | 127.7 | 746.52 | 574.75 | 268.53 |
| 3 × 64 | 65.7 | 65.7 | 131.4 | 902.80 | 694.87 | 268.76 |
| 4 × 48 | 69.3 | 69.3 | 138.7 | 1,056.47 | 813.03 | 269.01 |

## All tested load steps

Each cell shows passing windows out of three, followed by median verified settlements/s. A later success cannot repair a failed step below it. No adaptive extension was needed.

| Cross | Offer/s | 2 × 96 | 3 × 64 | 4 × 48 |
| --- | --- | --- | --- | --- |
| 25% | 1 | 3/3 · 1 | 3/3 · 1 | 3/3 · 1 |
| 25% | 1.5 | 3/3 · 1.5 | 3/3 · 1.5 | 3/3 · 1.5 |
| 25% | 2 | 2/3 · 1.9375 | 0/3 · 1.5625 | 3/3 · 1.9375 |
| 25% | 2.25 | 0/3 · 2 | 0/3 · 1.875 | 0/3 · 1.875 |
| 25% | 2.5 | 0/3 · 1.6875 | 0/3 · 1.6875 | 0/3 · 1.8125 |
| 50% | 1 | 3/3 · 1 | 3/3 · 1 | 3/3 · 1 |
| 50% | 1.25 | 2/3 · 1.25 | 3/3 · 1.25 | 3/3 · 1.25 |
| 50% | 1.5 | 3/3 · 1.4375 | 3/3 · 1.4375 | 3/3 · 1.4375 |
| 50% | 1.75 | 0/3 · 1.5 | 0/3 · 1.4375 | 0/3 · 1.4375 |
| 50% | 2 | 0/3 · 1.3125 | 0/3 · 1.3125 | 0/3 · 1.5625 |
| 75% | 1 | 3/3 · 1 | 3/3 · 1 | 3/3 · 1 |
| 75% | 1.25 | 3/3 · 1.1875 | 2/3 · 1.1875 | 2/3 · 1.1875 |
| 75% | 1.5 | 0/3 · 1.3125 | 0/3 · 1.125 | 0/3 · 1.3125 |
| 75% | 1.75 | 0/3 · 1.25 | 0/3 · 1.125 | 0/3 · 1.1875 |
| 75% | 2 | 0/3 · 1.125 | 0/3 · 1.0625 | 0/3 · 1.0625 |

## How to interpret the measurements

* This is a single-administrator, signed offline TEST diagnostic. Each layout has 192 eligible identities, split across two, three or four native domains. The collector dispatches one job at a time across the domains. Physical sites and operators were not emulated. There is no measured WAN rate, independent witness, concurrent live validator count, multi-host parallel speedup or production authority. The proof byte count is the serialized native block stream read by the shared verifier, including local blocks, before compression. WAN overhead remains unmeasured.
* [Predeclared protocol](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653382500) and [storage amendment](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653600579) precede the measured runs. The three processes in the first attempt were killed before recovery. Host memory pressure is a plausible cause, without a confirmed per-process diagnosis. Only the first two 2 × 96 windows were recorded. The [partial evidence](busy192-interrupted.zip) is excluded in full. All three new fixtures put public proposals and compressed history on the same local disk and keep temporary signer material in memory. All thresholds, workload seeds and resources were otherwise retained. No paid runners, new accounts, reservations or live operations. C$0 incremental.
* Same AMD EPYC 9V74 shared Linux host, 1.5 GiB address-space cap per process and two logical CPUs per preparation. Pairs were 0/1, 3/4 and 6/7 respectively. One pinned CPU per layout during service and recovery, the first in each pair. All three launches overlapped. Their measurement windows started after their respective preparations. Different cores, start times, background activity and history growth can affect comparisons. The D/E/F seeds vary the arrivals and routes within a single fixture per layout. Each fixture has one setup and one recovery observation. The medians and ranges describe three workload repetitions, without a statistical independence claim for whole campaigns.
* The [earlier screen](joint-screen.md) used shorter histories and a different sequence. Here, each pool starts with four founders, moves to five, hands off to a disjoint four and returns to five. Quorum follows floor(2n/3)+1. The installed signing pair is ML-DSA-65 and SLH-DSA-SHA2-128f. The 160-epoch run uses the public election namespace `busy192-v1-duty`, 316 measured duty heights per pool and 1,578 verified votes per pool, including authenticated application votes outside the certificates. Every identity must perform a duty. Short certificates must leave the tip unchanged. The signed governance, join and handoff precede load. The final 4-of-5 committee serves the timed payments with all members still eligible. The timed windows do not include continuous rotation or live quorum-loss faults.
* A fresh, isolated allocation of 120,000 TEST per layout is split equally across its domains. The unchanged transfer fee is 60 TEST. Withheld cross-domain proofs must leave 17 and 3 TEST per link pending. Reconnection must settle 17 once and separately certify a refund of 3. Each link rejects duplicate claim, cancellation, settlement and refund. One local payment verifies a balance increment. One cross payment verifies reserve, claim and settlement including both terminal statuses. Reconciliation after each warmup and measured batch checks the exact cumulative entitlement count and total supply. Paid retirement and transport credential fencing follow the load. A missing safety or lifecycle check rejects the entire layout.
* Fresh load seeds `busy192-v1-D`, `busy192-v1-E` and `busy192-v1-F` fix the mix order, class sequence and source placement. The class and due time are identical across layouts. Sources rotate within each class, and the next pool receives cross-pool work. Each step starts with four warmup jobs in the target mix. Then a deterministic open-loop queue starts empty. For N offers, job j arrives at floor(j × 16,000,000,000 / N) ns for j from 0 to N−1. Time in queue counts even if service starts after the deadline. Completion at the exact cutoff counts. All pending work drains before the next warmup.
* A window passes with at most one late payment, no increase in backlog across both halves, at most 16 CPU-seconds through drain, block p99 at most 750 ms and cross-pool p99 at most 2,000 ms. Require all three seeds at every step through the selected offer. This is a conservative tested operating point. The first miss can be a transient tail or a boundary effect. The higher overload points show where a shared CPU can no longer keep up. These short windows cannot guarantee long-run capacity.
* Nearest-rank block finality covers collection and proof publication. Cross-pool latency runs from scheduled arrival through the three certified legs and final relay verification, including queueing. Both include payments completed during drain. For small samples p99 often equals the maximum. Backlog at cutoff divided by 16 is the net growth rate from an empty queue. The records also include snapshots at 4, 8 and 12 seconds.
* Window CPU includes all signing, proof production, relay, replay verification, compression, service, reconciliation and drain in the shared process. The denominator for each window is CPU-seconds divided by 3,600. Only verified on-time payments count. Full campaign CPU additionally charges setup, warmups, inventory, retirement and the fresh replay child. It spans fixture construction through successful recovery verification, excluding build, package validation and report generation. The setup, window and replay columns omit other campaign stages so they do not sum to the total. There were no external relay services.
* Disk is logical public genesis, compressed history and order bytes. Growth after opening includes all warmups, measured payments, exits and the replay order file. It excludes deleted staging, transient component seals and filesystem allocation overhead. Peak RSS is per process, excluding page cache and tmpfs. Summed peaks are an upper bound for main plus replay RSS, never a concurrent PSS measurement. Recovery is elapsed time from launching a fresh isolated interpreter through receiving its result. It reconstructs from genesis with public native history only, comparing chain IDs, heights, tips, roots, ordered history digest and reconciled balances. OS cache may be warm. This is a cold application verifier on one machine. Independent restoration and durable readback remain live requirements.
* The [measurement ZIP](busy192-sweep.zip) includes each plan, signed-work summary, event record, checkpoint, terminal receipt, CSV and SHA-256 manifest. It records public commitments to the ephemeral histories. It omits keys, journals and full native block bodies. The audit regenerates the tables and checks receipt consistency. To verify native signatures again, execute a fresh signed reproduction. Disposable credentials, chains, signatures and timings will differ.

## Pins and reproduction

* Installed source [dd3a02d47cf9264dace8f2a4a88e4410a4f03cb1](https://github.com/MontrealAI/CRYPTOGENESIS/commit/dd3a02d47cf9264dace8f2a4a88e4410a4f03cb1), tree `1b6a67e850477e08d5848449e467cf91eb17f7ce`. The research checkout reproduces the same wheel byte for byte. The isolated runner verifies all 922 installed payload files.
* [Matched runner 1a4c50c107547400cc5f2e5539ac7df8fbe6c051](https://github.com/MontrealAI/CRYPTOGENESIS/commit/1a4c50c107547400cc5f2e5539ac7df8fbe6c051), tree `1473fc5b3d8ef18ed107adf040942ab32a767a5f`. [Prior joint benchmark 31d49d8](https://github.com/MontrealAI/CRYPTOGENESIS/commit/31d49d87a15d02700529bea559ac0c620670683b).
* Wheel SHA-256 `c09137962b68832db7b1df7fdb341433a07aa14a9cdca9826e9a9bd4a6cd1bc9`
* OpenSSL 3.5.10 provider SHA-256 `95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab`
* Plan code SHA-256 `552a6c8755d86c87ebf26d8d70fa55711d74bd8a403af7bc81d45f0c156ae8ca`
* Runner SHA-256 `ffc849cc2bdf808b0df66f4b8dc9bcf71c752ceb40bd9ceb023002b4f6e56200`
* Interrupted ZIP SHA-256 `cef0dbeff19f60773fe1d3f6c5dd935a40e107c5ded47aa50586ca6fcd0f830e`
* Complete ZIP SHA-256 `74c12c9b3db02c43b54bb858408e58f5135c45d325b7ab5123f7b10d6e910865`

Use Linux x86-64, Python 3.12.16 and setuptools 84.2.1. The temporary build directory is private. Use the original 022 build mask for wheel metadata, then 077 for private scratch. From this research checkout, the first command independently checks the archived arithmetic with the standard library. The remaining commands verify the installed environment and the complete measurement archive without a network connection.

```bash
set -euo pipefail
umask 077
python -B -m unittest tests.test_busy_archive
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export SOURCE_DATE_EPOCH=1797021921 MALLOC_ARENA_MAX=2
scratch=$(mktemp -d)
python -m venv "$scratch/env"
(umask 022 && python -I -m pip wheel --no-build-isolation --no-deps --no-index -w "$scratch" .)
py="$scratch/env/bin/python"
wheel="$scratch/cryptogenesis_omega-1.1.0-py3-none-any.whl"
echo "c09137962b68832db7b1df7fdb341433a07aa14a9cdca9826e9a9bd4a6cd1bc9  $wheel" | sha256sum -c -
echo "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab  $CRYPTOGENESIS_BUNDLED_LIBCRYPTO" | sha256sum -c -
"$py" -I -m pip install --no-index --no-deps "$wheel"
tool=scripts/scale_test
"$py" -I "$tool/busy_report.py" "$tool/receipts/busy192-sweep.zip" --sha256 74c12c9b3db02c43b54bb858408e58f5135c45d325b7ab5123f7b10d6e910865
"$py" -B -m unittest tests.test_busy_192 tests.test_pool_benchmark
```

To repeat the signed experiment, select an existing empty local disk workspace for `PROOF_DISK` with room for all three histories. Use authorized, free cores and memory-backed private scratch. The commands below reproduce the CPU assignments. Each output path must be new. Changing any experimental variable calls for a separate pinned run.

```bash
: "${PROOF_DISK:?Set an existing private scratch directory on the local disk}"
export TMPDIR=/dev/shm
measure_case() {
    taskset -c "$1" "$py" -I "$tool/busy_192.py" "$wheel" \
        "$scratch/results/${2}x${3}" "$2" "$3" --proof-disk "$PROOF_DISK"
}
measure_case 0,1 2 96 & p2=$!
measure_case 3,4 3 64 & p3=$!
measure_case 6,7 4 48 & p4=$!
status=0
for pid in "$p2" "$p3" "$p4"; do wait "$pid" || status=1; done
test "$status" -eq 0
"$py" -I "$tool/busy_report.py" "$scratch/results" --write "$scratch/repeat.zip"
sha256sum "$scratch/repeat.zip"
```
