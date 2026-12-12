# Sustained settlement at 192 eligible TEST identities

**No general default. Keep 2 × 96 as the lead for higher demand.** It alone passed all three repeats at 2.00 mostly-local and 1.25 cross-heavy offers/s in the isolated comparison. No layout passed 3/3 at 1.375 cross-heavy. At every common passing load, 4 × 48 had the lowest median service CPU per on-time settlement. On each of those four comparisons it beat 2 × 96 on G and I and lost on H. Hosts varied. No layout earned a repeatable efficiency win.

[Predeclared traces](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7655304813) · [Placement control](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7656196419) · [Isolated run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49001982460) · [Raw results and ZIPs](isolated) · [Concurrent results kept separately](concurrent) · [Original 16-second windows](../busy192-sweep.md)

## What operators can use

The table shows the top offer followed by the median verified in-window rate, both in payments/s. Each step through the selected point had to pass on G, H and I. The 750 ms individual-block guard is stricter than the p99 scoring rule.

| Workload | 2 × 96 | 3 × 64 | 4 × 48 | Decision for the next TEST comparison |
| --- | --- | --- | --- | --- |
| 25% cross | **2.00 → 1.9950** | 1.75 → 1.7456 | 1.75 → 1.7456 | Prioritize 2 × 96 at 2/s. At 1.75/s there is no repeatable cost winner. |
| 50% cross | 1.50 → 1.4925 | 1.50 → 1.4925* | 1.50 → 1.4925 | Tie on throughput. Keep 4 × 48 and 2 × 96 paired. |
| 75% cross | **1.25 → 1.246875** | 1.125 → 1.1250 | 1.125 → 1.1250 | Prioritize 2 × 96 at 1.25/s. At 1.375/s hold all layouts. |

\* At 1.50 mixed, 3 × 64 passed the original p99 rules but one block took 950.56 ms. Its largest step also satisfying the maximum-block guard was 1.25/s. On that same 1.50 repeat, the worst cross payment took 2,000.7 ms. No higher mostly-local or mixed load was authorized here. The highest passing test point is a lower bound where the next step was not measured.

1. **Filter for the workload first.** Require all safety and recovery checks, a continuous 3/3 sequence through the required offer, the maximum-block guard and acceptable pending work. At 2/s mostly local, both alternatives had a two-payment queue in at least one repeat even with CPU under budget. At 1.25/s cross-heavy both alternatives exceeded CPU, queue and latency limits in at least one repeat. At 1.375/s, 2 × 96 used 302–322 CPU-s against a 290.91 s budget and left 40, 16 and 24 payments pending.
2. **Compare only matched, eligible demand.** Prefer a layout only if its CPU per on-time payment is lower in every paired repeat, both with and without the drain, with no loss of on-time work. Include actual fixed setup and recovery frequency in budgeting. A median improvement that reverses between machines is insufficient. Avoid adding pools when verified work grows more slowly than all-in CPU, or when backlog or tail limits fail. Resize at fixed count if enrollment, rotation coverage or recovery binds. Changing both dimensions at fixed population cannot identify the effect of pool count alone.
3. **Keep the decision governed.** The three layouts are experiment inputs. No production default, automatic change or live progression follows. A decisive cost comparison would rotate all three arms sequentially on each identical reserved host, holding processor model, physical sibling occupancy and storage constant. Focus first on the common loads and cross-heavy 1.25/s. Preserve the same signing, durability and latency limits.

## Where the CPU went

These sums cover the complete isolated ladder for each layout, including overload attempts. Summing is for cost accounting only. A pooled average never overrides a failed seed.

| Layout | On time / offered | Late | Setup CPU s | Through-cutoff CPU s | CPU s/on time through cutoff | With drain and reconciliation | Full CPU s | Full CPU s/on time | Median cold wall s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 × 96 | 7,108 / 7,200 | 92 | 1,663.4 | 4,311.0 | 0.6065 | 0.6156 | **6,573.4** | **0.9248** | 125.34 |
| 3 × 64 | 7,004 / 7,200 | 196 | 2,525.6 | 4,504.0 | 0.6431 | 0.6657 | 7,766.9 | 1.1089 | 145.34 |
| 4 × 48 | 7,128 / 7,200 | 72 | 2,986.1 | 4,162.0 | **0.5839** | **0.5908** | 7,734.1 | 1.0850 | 123.90 |

2 × 96 saved 1,160.7 total CPU-s (15.0%) against 4 × 48. Its setup saving alone was 1,322.7 CPU-s. During payment windows 4 × 48 instead used 3.7% fewer CPU-seconds per on-time outcome, with 20 more payments on time. At the common 1.50 mixed point all layouts closed 597/600 by cutoff. The 4 × 48 median cost advantage over 2 × 96 was 6.4%, yet the per-seed costs reversed on H. Use measured host-specific values when assessing longer duty periods. There is no measured time-to-crossover.

## What happened to the 939 ms claim

The [original record](https://github.com/MontrealAI/CRYPTOGENESIS/blob/5f19e6b51c0e69e1718e548fe023759eed0ea67c/scripts/scale_test/receipts/busy192-sweep.zip) remains a failure. In `2x96/w017.json`, event 13 waited 106.09 ms, consumed 1,565.49 ms of process CPU in 1,565.58 ms of service, and closed at 1,671.67 ms from offer. Reserve, claim and close took 274.64, **939.32** and 266.76 ms. Only about 0.09 ms separated measured service wall time and process CPU. The old recorder cannot locate CPU time within that block. Off-CPU scheduling alone is a poor explanation. The record cannot exclude slower execution while scheduled.

The miss did not recur at 1.25 mixed. On 2 × 96 the isolated worst blocks were **281.53, 269.29 and 254.74 ms** across 1,200 certified payment blocks. The concurrent control also stayed below 750 ms at that cell. New windows used a different history age, fresh credentials and a different Python interpreter from the historical local sweep. No retrospective pass or contention attribution.

Two isolated blocks crossed 750 ms, both local on 3 × 64 seed G. The 950.56 ms block at mixed 1.50 spent 710.85 ms in file and directory sync, with 239.72 ms of block CPU and 0.05 ms of runnable wait. The 759.46 ms block at cross-heavy 1.375 spent 508.99 ms syncing, with 250.49 ms CPU and 0.02 ms of runnable wait. This explicit durability fence was added to the measurement harness. The historical sweep did not time that fence. Across isolated windows, signing inside collection accounted for 71–84% of aggregate block elapsed time, a steady cost distinct from these two long writes. No production code defect was established, so no product or cryptographic change was made.

## Placement matters

In the [original matched triplets](concurrent), each VM hosted all three layouts on disjoint logical CPUs. The lowest through-cutoff cost tracked the same CPU at all seven loads on each VM. That was CPU 1 on both Intel machines and CPU 2 on AMD. No offer passed all three layouts on all three seeds.

The [second set](isolated) changed only the workflow placement and measurement collection around the same installed harness. Each VM ran one layout. Seeds, prehistory workload, offer times, CPU slots and scoring stayed paired. Each run used fresh keys. All 63 isolated windows together delivered 21,240 on time versus 19,944 concurrently. This comparison also changes host instances and processor models. It demonstrates sensitivity to placement and does not establish a causal effect size for physical sibling sharing. In the isolated group the lowest service cost followed 4 × 48 on G and I, and 2 × 96 on H, **at all seven offers**. The service rank therefore cannot be separated confidently from host choice. The maximum recorded runnable wait fraction was under 0.013% of a window.


## On-time output and CPU per on-time settlement

The pass column uses the original window rules. Service cost is CPU-seconds through the cutoff divided by payments closed by the cutoff. Charged cost also includes the entire drain and reconciliation. G, H and I are matched by input trace. Pending at cutoff equals payments closed during drain. Rates and costs on failed rows describe the attempt and earn no capacity credit.

| Cross | Offer/s | Layout | Pass | Median verified/s | Service CPU s G/H/I per on-time | Median | Charged median | Pending G/H/I |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 25% | 1.75 | 2 × 96 | 3/3 | 1.7456 | 0.423 / 0.394 / 0.400 | 0.3999 | 0.4005 | 1 / 0 / 1 |
| 25% | 1.75 | 3 × 64 | 3/3 | 1.7456 | 0.391 / 0.469 / 0.477 | 0.4687 | 0.4690 | 0 / 1 / 1 |
| 25% | 1.75 | 4 × 48 | 3/3 | 1.7456 | 0.363 / 0.470 / 0.391 | 0.3914 | 0.3919 | 0 / 1 / 1 |
| 25% | 2 | 2 × 96 | 3/3 | 1.9950 | 0.462 / 0.441 / 0.430 | 0.4408 | 0.4412 | 1 / 1 / 1 |
| 25% | 2 | 3 × 64 | 1/3 | 1.9900 | 0.409 / 0.493 / 0.499 | 0.4933 | 0.4945 | 1 / 2 / 2 |
| 25% | 2 | 4 × 48 | 2/3 | 1.9950 | 0.377 / 0.486 / 0.410 | 0.4097 | 0.4099 | 1 / 2 / 1 |
| 50% | 1.25 | 2 × 96 | 3/3 | 1.2500 | 0.555 / 0.526 / 0.527 | 0.5268 | 0.5268 | 0 / 1 / 0 |
| 50% | 1.25 | 3 × 64 | 3/3 | 1.2437 | 0.517 / 0.621 / 0.633 | 0.6208 | 0.6223 | 0 / 1 / 1 |
| 50% | 1.25 | 4 × 48 | 3/3 | 1.2500 | 0.481 / 0.622 / 0.518 | 0.5183 | 0.5183 | 0 / 1 / 0 |
| 50% | 1.5 | 2 × 96 | 3/3 | 1.4925 | 0.603 / 0.582 / 0.569 | 0.5818 | 0.5830 | 1 / 1 / 1 |
| 50% | 1.5 | 3 × 64 | 3/3 | 1.4925 | 0.545 / 0.653 / 0.661 | 0.6528 | 0.6543 | 1 / 1 / 1 |
| 50% | 1.5 | 4 × 48 | 3/3 | 1.4925 | 0.501 / 0.647 / 0.545 | 0.5446 | 0.5454 | 1 / 1 / 1 |
| 75% | 1.125 | 2 × 96 | 3/3 | 1.1250 | 0.736 / 0.690 / 0.692 | 0.6919 | 0.6919 | 0 / 0 / 0 |
| 75% | 1.125 | 3 × 64 | 3/3 | 1.1250 | 0.667 / 0.799 / 0.812 | 0.7995 | 0.7995 | 0 / 0 / 1 |
| 75% | 1.125 | 4 × 48 | 3/3 | 1.1250 | 0.615 / 0.794 / 0.662 | 0.6622 | 0.6622 | 0 / 0 / 0 |
| 75% | 1.25 | 2 × 96 | 3/3 | 1.2469 | 0.782 / 0.750 / 0.739 | 0.7503 | 0.7510 | 1 / 1 / 1 |
| 75% | 1.25 | 3 × 64 | 1/3 | 1.1906 | 0.699 / 0.837 / 0.848 | 0.8372 | 0.8793 | 1 / 19 / 24 |
| 75% | 1.25 | 4 × 48 | 2/3 | 1.2469 | 0.635 / 0.813 / 0.694 | 0.6936 | 0.6938 | 0 / 8 / 1 |
| 75% | 1.375 | 2 × 96 | 0/3 | 1.2925 | 0.806 / 0.754 / 0.771 | 0.7715 | 0.8196 | 40 / 16 / 24 |
| 75% | 1.375 | 3 × 64 | 0/3 | 1.1584 | 0.719 / 0.861 / 0.874 | 0.8606 | 1.0219 | 8 / 63 / 68 |
| 75% | 1.375 | 4 × 48 | 2/3 | 1.3716 | 0.649 / 0.830 / 0.698 | 0.6982 | 0.6983 | 1 / 51 / 1 |

## Latency in milliseconds

Each pair shows the median window p95 and median window p99. Maxima span all three repeats. Payment tails include queueing and late work.

| Cross | Offer/s | Layout | Block p95 / p99 | Block max | Local p95 / p99 | Cross p95 / p99 | Queue p95 / p99 | Cross max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 25% | 1.75 | 2 × 96 | 249 / 263 | 314.3 | 522 / 681 | 868 / 1047 | 248 / 413 | 1162.7 |
| 25% | 1.75 | 3 × 64 | 287 / 294 | 603.7 | 791 / 1053 | 1116 / 1323 | 466 / 738 | 1359.9 |
| 25% | 1.75 | 4 × 48 | 241 / 251 | 428.1 | 486 / 685 | 814 / 1017 | 222 / 420 | 1322.7 |
| 25% | 2 | 2 × 96 | 275 / 285 | 430.6 | 878 / 1080 | 1270 / 1295 | 565 / 778 | 1399.0 |
| 25% | 2 | 3 × 64 | 300 / 307 | 486.1 | 1283 / 1308 | 1474 / 1493 | 926 / 977 | 1656.9 |
| 25% | 2 | 4 × 48 | 250 / 270 | 391.5 | 695 / 923 | 1147 / 1164 | 414 / 648 | 1473.5 |
| 50% | 1.25 | 2 × 96 | 249 / 261 | 281.5 | 293 / 303 | 827 / 837 | 13 / 32 | 956.2 |
| 50% | 1.25 | 3 × 64 | 285 / 292 | 445.8 | 697 / 757 | 1199 / 1242 | 311 / 437 | 1366.4 |
| 50% | 1.25 | 4 × 48 | 241 / 247 | 338.3 | 265 / 277 | 800 / 809 | 0 / 4 | 1352.3 |
| 50% | 1.5 | 2 × 96 | 271 / 282 | 291.6 | 902 / 1021 | 1289 / 1410 | 470 / 653 | 1675.8 |
| 50% | 1.5 | 3 × 64 | 298 / 304 | 950.6 | 1322 / 1528 | 1658 / 1875 | 951 / 1139 | 2000.7 |
| 50% | 1.5 | 4 × 48 | 251 / 299 | 424.3 | 684 / 903 | 1135 / 1296 | 332 / 482 | 1877.4 |
| 75% | 1.125 | 2 × 96 | 263 / 274 | 334.0 | 286 / 309 | 873 / 888 | 0 / 0 | 1017.7 |
| 75% | 1.125 | 3 × 64 | 294 / 300 | 621.4 | 766 / 849 | 1273 / 1366 | 351 / 472 | 1460.3 |
| 75% | 1.125 | 4 × 48 | 246 / 264 | 490.5 | 272 / 293 | 822 / 928 | 0 / 0 | 1319.9 |
| 75% | 1.25 | 2 × 96 | 283 / 293 | 352.0 | 852 / 878 | 1299 / 1369 | 463 / 568 | 1849.5 |
| 75% | 1.25 | 3 × 64 | 305 / 312 | 513.8 | 15325 / 16266 | 15789 / 16728 | 14881 / 15894 | 21177.2 |
| 75% | 1.25 | 4 × 48 | 253 / 278 | 475.6 | 482 / 511 | 979 / 1015 | 168 / 214 | 6790.5 |
| 75% | 1.375 | 2 × 96 | 284 / 296 | 333.5 | 17726 / 18621 | 17945 / 18838 | 17016 / 18104 | 32545.4 |
| 75% | 1.375 | 3 × 64 | 312 / 329 | 759.5 | 51315 / 53640 | 52302 / 54599 | 51248 / 53548 | 60234.6 |
| 75% | 1.375 | 4 × 48 | 255 / 306 | 396.6 | 942 / 1100 | 1333 / 1484 | 574 / 689 | 42551.1 |

## Failed steps and individual maximum breaches

Queue means more than one payment unfinished. Growth means an increase over both halves. CPU includes drain. Block and cross labels mean p99 exceeded 750 and 2,000 ms respectively. A p99 pass can include individual blocks over 750 ms. Those are separately counted and veto a recommendation at that point.

| Cross | Offer/s | Layout | Failed limits G · H · I | Blocks over 750 ms G/H/I | CPU s G/H/I | Budget s | Drain wall s G/H/I |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 25% | 2 | 3 × 64 | pass · queue+growth · queue | 0 / 0 / 0 | 163.6 / 196.8 / 199.4 | 200.0 | 0.32 / 0.48 / 0.65 |
| 25% | 2 | 4 × 48 | pass · queue+growth · pass | 0 / 0 / 0 | 150.5 / 194.0 / 163.6 | 200.0 | 0.27 / 0.41 / 0.10 |
| 50% | 1.5 | 3 × 64 | pass · pass · pass | 1 / 0 / 0 | 108.5 / 130.2 / 132.1 | 133.33 | 0.16 / 0.32 / 0.65 |
| 75% | 1.25 | 3 × 64 | pass · queue+growth+CPU+cross · queue+growth+CPU+cross | 0 / 0 / 0 | 279.0 / 335.0 / 339.3 | 320.0 | 0.14 / 16.10 / 20.38 |
| 75% | 1.25 | 4 × 48 | pass · queue+growth+CPU+cross · pass | 0 / 0 / 0 | 254.1 / 324.3 / 276.8 | 320.0 | 0.00 / 5.66 / 0.09 |
| 75% | 1.375 | 2 × 96 | queue+growth+CPU+cross · queue+growth+CPU+cross · queue+growth+CPU+cross | 0 / 0 / 0 | 321.8 / 302.0 / 308.2 | 290.91 | 31.66 / 12.38 / 18.14 |
| 75% | 1.375 | 3 × 64 | queue+growth+cross · queue+growth+CPU+cross · queue+growth+CPU+cross | 1 / 0 / 0 | 286.9 / 344.4 / 349.1 | 290.91 | 5.44 / 54.46 / 59.13 |
| 75% | 1.375 | 4 × 48 | pass · queue+growth+CPU+cross · pass | 0 / 0 / 0 | 259.0 / 331.5 / 278.6 | 290.91 | 0.05 / 41.82 / 0.03 |

## Timed service and resource usage

Values are medians except for peak RSS, which is the largest high-water reading through a window. Proof bytes use every drained payment as the denominator. The disk column is compressed public history growth during the measured window including drain.

| Cross | Offer/s | Layout | Service CPU s | Drain CPU s | Reconcile CPU s | Proof KiB/payment | Disk MiB | Peak RSS MiB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 25% | 1.75 | 2 × 96 | 159.55 | 0.004 | 0.001 | 201.6 | 60.7 | 69.5 |
| 25% | 1.75 | 3 × 64 | 187.02 | 0.114 | 0.002 | 201.6 | 60.7 | 78.8 |
| 25% | 1.75 | 4 × 48 | 156.15 | 0.121 | 0.002 | 201.6 | 60.7 | 84.6 |
| 25% | 2 | 2 × 96 | 175.88 | 0.158 | 0.005 | 201.6 | 60.7 | 75.3 |
| 25% | 2 | 3 × 64 | 196.34 | 0.467 | 0.006 | 201.6 | 60.7 | 84.3 |
| 25% | 2 | 4 × 48 | 163.46 | 0.267 | 0.005 | 201.6 | 60.7 | 90.1 |
| 50% | 1.25 | 2 × 96 | 105.36 | 0.0 | 0.001 | 269.2 | 40.51 | 67.6 |
| 50% | 1.25 | 3 × 64 | 123.54 | 0.133 | 0.001 | 269.1 | 40.51 | 76.9 |
| 50% | 1.25 | 4 × 48 | 103.66 | 0.0 | 0.001 | 269.2 | 40.51 | 82.1 |
| 50% | 1.5 | 2 × 96 | 115.79 | 0.218 | 0.004 | 269.2 | 40.51 | 74.3 |
| 50% | 1.5 | 3 × 64 | 129.9 | 0.309 | 0.005 | 269.2 | 40.52 | 83.3 |
| 50% | 1.5 | 4 × 48 | 108.38 | 0.138 | 0.004 | 269.2 | 40.51 | 89.2 |
| 75% | 1.125 | 2 × 96 | 276.75 | 0.0 | 0.004 | 336.7 | 101.35 | 73.3 |
| 75% | 1.125 | 3 × 64 | 319.8 | 0.0 | 0.004 | 336.7 | 101.35 | 82.4 |
| 75% | 1.125 | 4 × 48 | 264.87 | 0.0 | 0.004 | 336.7 | 101.35 | 88.2 |
| 75% | 1.25 | 2 × 96 | 299.38 | 0.264 | 0.007 | 336.7 | 101.35 | 78.8 |
| 75% | 1.25 | 3 × 64 | 318.96 | 16.057 | 0.008 | 336.7 | 101.36 | 87.8 |
| 75% | 1.25 | 4 × 48 | 276.75 | 0.085 | 0.007 | 336.7 | 101.35 | 93.5 |
| 75% | 1.375 | 2 × 96 | 290.07 | 18.105 | 0.009 | 336.7 | 101.35 | 82.4 |
| 75% | 1.375 | 3 × 64 | 290.02 | 54.367 | 0.011 | 336.7 | 101.36 | 91.1 |
| 75% | 1.375 | 4 × 48 | 278.56 | 0.044 | 0.009 | 336.7 | 101.35 | 96.8 |

## Entire histories by seed

One pass through all seven windows including overload. Each history has 2,400 timed offers, 84 excluded warmups and one full keyless replay. CPU totals include the remaining lifecycle and inventory work in addition to the phases shown. The final column is wall time.

| Layout | Seed | On time | Late | Setup CPU s | Warm CPU s | Steady CPU s | Drain CPU s | Reconcile CPU s | Cold CPU s | Full CPU s | Cold wall s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 × 96 | G | 2356 | 44 | 578.79 | 51.82 | 1480.64 | 32.82 | 0.03 | 130.71 | 2276.35 | 130.72 |
| 2 × 96 | H | 2380 | 20 | 541.77 | 49.09 | 1418.79 | 13.03 | 0.03 | 123.78 | 2147.98 | 123.79 |
| 2 × 96 | I | 2372 | 28 | 542.85 | 48.84 | 1411.53 | 18.86 | 0.03 | 125.33 | 2149.11 | 125.34 |
| 3 × 64 | G | 2389 | 11 | 738.25 | 46.75 | 1358.53 | 5.58 | 0.03 | 119.33 | 2270.6 | 119.34 |
| 3 × 64 | H | 2313 | 87 | 881.31 | 56.24 | 1565.58 | 71.61 | 0.04 | 145.33 | 2722.63 | 145.34 |
| 3 × 64 | I | 2302 | 98 | 906.06 | 57.09 | 1579.88 | 81.29 | 0.04 | 147.03 | 2773.71 | 147.03 |
| 4 × 48 | G | 2397 | 3 | 883.57 | 43.03 | 1250.44 | 0.39 | 0.03 | 113.98 | 2293.64 | 113.99 |
| 4 × 48 | H | 2336 | 64 | 1153.68 | 55.49 | 1559.73 | 48.42 | 0.04 | 145.73 | 2965.91 | 145.74 |
| 4 × 48 | I | 2395 | 5 | 948.9 | 46.69 | 1351.84 | 0.58 | 0.03 | 123.89 | 2474.54 | 123.9 |

## Whole-run footprint and guest placement

Process RSS and fresh verifier RSS are separate high-water marks. A guest sibling list comes from the VM and does not establish physical ownership.

| Layout | Seed | CPU model | CPU | Guest siblings | In certificates | Blocks | Proof MiB | Disk MiB | Main MiB | Cold MiB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 × 96 | G | INTEL(R) XEON(R) PLATINUM 8573C | 0 | 0-1 | 183 | 6202 | 1079.32 | 831.22 | 82.0 | 82.0 |
| 3 × 64 | G | AMD EPYC 9V74 80-Core Processor | 1 | 0-1 | 184 | 6524 | 1235.29 | 951.14 | 90.6 | 90.6 |
| 4 × 48 | G | Intel(R) Xeon(R) 6975P-C | 2 | 0,2 | 188 | 6846 | 1389.66 | 1069.85 | 91.6 | 91.6 |
| 2 × 96 | H | Intel(R) Xeon(R) 6973P-C | 2 | 2-3 | 183 | 6202 | 1078.82 | 830.84 | 81.4 | 81.4 |
| 3 × 64 | H | AMD EPYC 7763 64-Core Processor | 0 | 0-1 | 185 | 6524 | 1234.66 | 950.67 | 88.5 | 88.5 |
| 4 × 48 | H | INTEL(R) XEON(R) PLATINUM 8573C | 1 | 0-1 | 187 | 6846 | 1389.34 | 1069.59 | 96.8 | 96.8 |
| 2 × 96 | I | AMD EPYC 9V74 80-Core Processor | 1 | 0-1 | 187 | 6202 | 1078.4 | 830.51 | 82.4 | 82.4 |
| 3 × 64 | I | INTEL(R) XEON(R) PLATINUM 8573C | 2 | 2-3 | 185 | 6524 | 1235.74 | 951.5 | 91.1 | 91.1 |
| 4 × 48 | I | AMD EPYC 9V74 80-Core Processor | 0 | 0-1 | 184 | 6846 | 1389.46 | 1069.67 | 96.3 | 96.3 |


## Verified outcomes per service CPU-hour

Each entry is a median of three repeat ratios. Each route uses the same whole-service CPU denominator, so these are contributions to the observed mix. The separate medians may not sum exactly. The table includes the four common passing offers and the two additional steps where only 2 × 96 met the repeat rule. The maximum-block veto on 3 × 64 at mixed 1.50 still applies.

| Cross | Offers/s | Layout | All | Local | Cross-pool |
| --- | --- | --- | --- | --- | --- |
| 25% | 1.75 | 2 × 96 | 9,003 | 6,769 | 2,234 |
| 25% | 1.75 | 3 × 64 | 7,680 | 5,755 | 1,925 |
| 25% | 1.75 | 4 × 48 | 9,199 | 6,916 | 2,282 |
| 25% | 2.0 | 2 × 96 | 8,167 | 6,120 | 2,047 |
| 50% | 1.25 | 2 × 96 | 6,834 | 3,417 | 3,408 |
| 50% | 1.25 | 3 × 64 | 5,799 | 2,914 | 2,885 |
| 50% | 1.25 | 4 × 48 | 6,946 | 3,473 | 3,473 |
| 50% | 1.5 | 2 × 96 | 6,187 | 3,109 | 3,078 |
| 50% | 1.5 | 3 × 64 | 5,515 | 2,771 | 2,744 |
| 50% | 1.5 | 4 × 48 | 6,610 | 3,322 | 3,288 |
| 75% | 1.125 | 2 × 96 | 5,203 | 1,301 | 3,902 |
| 75% | 1.125 | 3 × 64 | 4,503 | 1,126 | 3,377 |
| 75% | 1.125 | 4 × 48 | 5,437 | 1,359 | 4,078 |
| 75% | 1.25 | 2 × 96 | 4,798 | 1,203 | 3,595 |

## How the comparison was run

**Offline execution PASS.** All nine isolated histories passed lifecycle and cold replay. 50 of 63 service windows passed the registered rules. The 13 failed windows, both individual maximum breaches, all 360 late payments and the concurrent control remain visible. 756 warmup payments are excluded. 21,240 timed settlements earned credit. All 21,600 eventually closed. See [individual windows](isolated/windows.csv), [per-step ranges and repeat decisions](isolated/steps.csv), [histories](isolated/histories.csv) and [job inventories](isolated/transport.json).

- **Control.** One serial, single-administrator installed TEST application per arm. Each has one pinned logical CPU, 1,536 MiB address-space cap, the same signing, proof and relay code and a fresh 120,000 TEST origin split across its pools. After the local executor disconnected before scoring, the measurements used standard public Ubuntu VMs at C$0 incremental. The three ordered arm lists were 2/3/4, 3/4/2, 4/2/3 pools on CPUs 0/1/2. In isolation this is submission order. Scheduler start order and host models were outside our control. No other benchmark ran in that VM. No physical-core or network reservation is implied.
- **Lifecycle.** Each history verified all 192 distinct duty performers, 1,578 votes per pool over 316 duty heights in 160 epochs, 42,606 votes and 58,716 total certified blocks across the isolated histories. Certificate inclusion is counted separately. Rotation precedes measurement. Membership progressed from four to five to a disjoint four then five, using 4-of-5 during service. Both ML-DSA-65 and SLH-DSA-SHA2-128f were retained. Checks included short quorum refusal with unchanged tip, handoff and joins, 17 and 3 TEST pending per isolated link, one settlement and a separate certified refund, duplicate refusals, paid retirement and credential fencing. Each fresh signer-free process replayed the native history and matched the ledger digest, certified checkpoints, state and exact supply. Private credentials and journals stayed local to each disposable worker. The experiment has zero independently live operators.
- **Arrival process.** Seeds `sustained192-v1-G`, `-H`, `-I` with separate duty draws and fresh credentials. Every arm received the same route classes and scheduled offsets per seed. Origins rotate within each route. Each history followed mixed 1.25, mostly local 1.75, cross-heavy 1.125, mixed 1.50, mostly local 2.00, cross-heavy 1.25, then cross-heavy 1.375. Every arm entered each step after the same number and mix of fully drained prior offers. Heights and per-pool history depths necessarily differ by layout. No branching or resetting signer state.
- **Boundaries.** For each step, first serve 12 warmups of that mix back-to-back and reconcile. Then offer 200 mixed or 400 other payments open-loop at the fixed aggregate rate, starting at offset zero. Score completions at or before the end of N/rate seconds rounded up to nanoseconds (133.33–355.56 s). Finish and charge all remaining work. Use nearest-rank tails on all payments including drain. With 100–300 observations per route the p99 has limited resolution. Inspect maxima and individual traces as well.
- **Thresholds.** Pass each repeat only with at most one payment pending at cutoff, no queue increase over both halves, CPU through drain and reconciliation within the window budget, block p99 ≤750 ms and cross-pool p99 ≤2 s. Promotion also vetoed by any individual block over 750 ms. Each lower tested step must pass on all three traces. On-time service counts use the exact monotonic timestamp. The CPU timer callback lagged by up to 16.24 ms in isolation. The paired comparison allows the entire lag as uncertainty, plus rounding. No cost preference survived.
- **Accounting.** Payment service includes all in-process signing, checks, file writes and syncs, relay, proof retrieval and verification. The charge with drain adds the rest of service and reconciliation. Full application CPU runs from pool preparation through retirement and cold replay including the verifier child. Installer, provisioning, post-run analysis and archive packing are outside it. Proof traffic is the uncompressed relay payload. Disk is compressed public history. Neither measures bytes on a physical link. The cold process starts without signer state but no host cache flush or site outage occurred.
- **Inspection.** Within each ZIP, use `*/plan.json` for event and leg field order and `*/w0.json` through `*/w6.json` for raw nanoseconds. Arrival-to-start measures queueing. Thread scheduling delay comes from Linux schedstat. Each local or reserve/claim/close leg records finality, signing, verification, component reads and publication, file and directory sync, relay, proof read, append verification and resolution. These nested intervals overlap. Do not add them as independent costs. See `legs.csv` and, where present, `over750.csv`. The retained high-level records permit arithmetic and integrity checks. Temporary native histories were replayed on the worker, so independent cryptographic reproduction requires a fresh signed run.

## Identities and replay

| Material | Commit or SHA-256 |
| --- | --- |
| Installed application source | `dd3a02d47cf9264dace8f2a4a88e4410a4f03cb1` |
| Installed wheel, 922 matching files | `c09137962b68832db7b1df7fdb341433a07aa14a9cdca9826e9a9bd4a6cd1bc9` |
| OpenSSL libcrypto | `95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab` |
| [Isolated run source](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49001982460) | `fa2a7f77ba872d48eefc4c1e9c2d015fa163cc94` |
| [Concurrent run source](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/48996037551) | `be0d82829617378a32eb5496b6dc9049e2f68318` |
| Shared sustained_192.py | `cb9c12b804cc7f229fea8e0cd51bd5183c6250a668c47abd49d2a64ca6471b6d` |
| Python 3.14.10 container | `f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604` |
| Unmodified short sweep | `74c12c9b3db02c43b54bb858408e58f5135c45d325b7ab5123f7b10d6e910865` |

[Isolated SHA-256](isolated/SHA256SUMS)

```text
a12a110eb7d28f69d96e9dfdb0bdc470a425118cc91f257faa58d3b66cce0103  G.zip
5600c298d48664a12d4c93c43109c33251a2b1aa68b2ec41e98254c13a3e0f13  H.zip
ff5a733dd3ea076d97269f535e454d980d191f09fd82038f7c550e7dad8042b9  I.zip
```

[Concurrent SHA-256](concurrent/SHA256SUMS)

```text
b822f19a5843914d3b59e05742e075718ed546c435fbbd18190960a0f337ba96  G.zip
092139f4204e6916b3cb99f8f9dd333c9a805d5047730773cf8e68d66a3ef21c  H.zip
00d3acea130cd9d85e63f57c689a22a5d0717d9424db8cb1c97dff35eadf8db9  I.zip
```

From this evidence commit at the repository root, Python 3.12+ standard library is sufficient to recompute both sets and compare the tables byte for byte. No keys or dispatch required.

```bash
set -euo pipefail
base=scripts/scale_test/receipts/sustained192
work=$(mktemp -d)
for placement in concurrent isolated; do
  (cd "$base/$placement" && sha256sum -c SHA256SUMS)
  python -IB scripts/scale_test/sustained_compare.py "$base/$placement" "$work/$placement"
  for table in windows histories steps; do
    cmp "$base/$placement/$table.csv" "$work/$placement/$table.csv"
  done
done
```

To also regenerate the internal archive tables and exercise the application checks, continue in the same Bash session. Use Linux x86-64 with libsodium, the pinned libcrypto and local setuptools 84.2.1. The offline verification was tested with Python 3.12.16. Keep the wheel check even when rebuilding on a different system.

```bash
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export MALLOC_ARENA_MAX=2 SOURCE_DATE_EPOCH=1797021921
echo "95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab  $CRYPTOGENESIS_BUNDLED_LIBCRYPTO" | sha256sum -c -
python -m venv "$work/env"
(umask 022 && python -I -m pip wheel --no-index --no-deps --no-build-isolation -w "$work" .)
py=$work/env/bin/python
wheel=$work/cryptogenesis_omega-1.1.0-py3-none-any.whl
echo "c09137962b68832db7b1df7fdb341433a07aa14a9cdca9826e9a9bd4a6cd1bc9  $wheel" | sha256sum -c -
"$py" -I -m pip install --no-index --no-deps "$wheel"
"$py" -B -m unittest tests.test_busy_archive tests.test_busy_192 tests.test_pool_benchmark tests.test_sustained_192 tests.test_sustained_compare
for placement in concurrent isolated; do
  for k in G H I; do
    file="$base/$placement/$k.zip"
    pin=$(awk -v f="$k.zip" '$2==f{print $1}' "$base/$placement/SHA256SUMS")
    "$py" -IB scripts/scale_test/sustained_audit.py "$file" --sha256 "$pin" | tail -1
  done
done
```

For reassembly from the original nine job downloads, name each transport `standalone-RA.zip`, with R and A the zero-based repeat and arm digits in [transport.json](isolated/transport.json). Run `"$py" -IB scripts/scale_test/sustained_import.py "$transports" "$base/isolated/transport.json" "$work/repacked"` and compare the resulting SHA256SUMS. This step is optional. The ZIPs in this directory include the per-arm measurement JSON.

For a new signed comparison on authorized offline capacity, use the [exact isolated environment](https://github.com/MontrealAI/CRYPTOGENESIS/blob/fa2a7f77ba872d48eefc4c1e9c2d015fa163cc94/.github/workflows/docket-184-sustained-192.yml) and a fresh empty directory and private tmpfs on each VM. Recreate all nine assignments using the same wheel and provider. Example for repeat G, 2 × 96 follows. Change the last two integers for the other repeats (0/1/2 for G/H/I) and arms (0/1/2 for 2/3/4 pools). CPU number is (arm − repeat) modulo 3. Use the full workflow's metadata capture to record host and source, and fresh run identifiers for a new study. Fresh key generation and machine timing will change new receipt hashes.

```bash
umask 077
mkdir "$work/raw"
"$py" -IB scripts/scale_test/sustained_192.py "$wheel" "$work/raw" "$work" 0 --arm 0
```

## Live qualification HOLD

[Independent 2 × 49](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7653286420) must pass first. For [independent 2 × 96](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7654119737), site leads must authenticate dedicated overlapping C$0 reservations through recovery, independent administration and directed link measurements. Each custodian must attest exclusive control of local signing material and journals. A separately administered witness must accept both domains and verify the loss and restoration evidence. These records were not established in this comparison. No WAN, funded-Job, independent duty, physical recovery or launch credit. The 100-validator pair, frozen specification, protected releases and both signature families remain unchanged. At least 10,000 independently qualified, concurrently active TEST validators performing real duties remain mandatory before real SOV. No publication of a release, activation or production change.
