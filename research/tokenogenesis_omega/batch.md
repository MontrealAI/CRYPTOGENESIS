# F02 · Sealed demand for scarce capacity

## Decision contract written before running

Use exactly the 48 one-period batches from terms.py, each with eight available units costing one simulation unit each. A customer can request one immutable job and privately value completion. A fixed provider supplies the units. Each customer is an independent controller in the individual model. A pair may pool utility in the sensitivity test. Use free abstention, quasi-linear utility, no binding credit limits, no outside subsidies and simultaneous sealed reports. Preferences expire at the end of each batch. No observations about real transaction queues follow.

Require maximum welfare in all batches against exhaustive enumeration, truthful ex-post individual rationality, no per-batch resource deficit and zero positive unilateral gain on integer bids 0 through 15. Test every pair over the same bid domain with transferable utility. One positive gain rejects group truthfulness. Compare the same FIFO, adaptive, idle and oracle controls as the source. Report acceptance, small jobs, customer utility, seller residual and welfare separately, retaining every adverse comparison. Never promote economic results to chain acceptance. **Chain F02 NOT RUN.**

### Optional distribution comparison fixed after the base run

The base run revealed a drop in customer utility. Test whether an optional rebate can recover it without reducing cost coverage or unilateral truthfulness. Give each fixed participant an integer share of the smallest seller residual over that participant's 16 possible reports, with all other reports fixed. Require nonnegative residual after all rebates, no change in allocation and at least the metered FIFO aggregate customer utility for a distributional PASS. Keep this separate from the base coalition test.

The integer floor version returned only 97 of the 236 residual units and missed the customer target by eight. An exploratory follow-up uses a predetermined rotating assignment of integer units to avoid discarding each remainder. It is evaluated on the same data with no fresh validation. Retain the floor result.

## Results in simulation units

The source is the synthetic queue in terms.py lines 86–114. The script reconstructs each batch and checks all control totals against terms.json when both files are adjacent or in the sibling lab folder. This is the customer side of a capacity market. The supplier has known cost and takes no strategic action.

| Method | Welfare | Customer utility | Net supplier residual | Gross fees | Jobs | One-unit jobs | Unfunded cost across batches |
|---|---:|---:|---:|---:|---:|---:|---:|
| Idle | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Flat FIFO | 834 | 802 | 32 | 369 | 123 | 33 | 21 |
| Metered FIFO | 870 | 870 | 0 | 318 | 134 | 47 | 0 |
| Adaptive FIFO | 527 | 209 | 318 | 401 | 54 | 32 | 0 |
| Full-information oracle | 1,001 | 1,001 | 0 | 325 | 132 | 42 | 0 |
| VCG | 1,001 | 765 | 236 | 561 | 132 | 42 | 0 |
| VCG with floor rebates | 1,001 | 862 | 139 | 561 | 132 | 42 | 0 |
| VCG with rotating rebates | 1,001 | 921 | 80 | 561 | 132 | 42 | 0 |

VCG reaches the exact upper bound, adding 131 units of welfare (15.06%) over metering. It improves 24 batches and ties 24. Of 240 customers, 30 gain, 39 lose and 171 tie on utility. The oracle charges only cost but needs true values. Flat pricing leaves 13 batches in deficit despite an aggregate surplus. The VCG seller residual is only a margin over the modeled variable resource cost. Any existing overhead, collection failures, auction costs, support and prior entitlements require separate coverage before a residual can be called available.

### Threshold proof and counterexample

Each feasible set S consumes at most eight units. Maximize the sum of reported values less resource costs over S, breaking ties by fewer jobs and then earlier indices fixed before reports. A dynamic program computes this value W. Independent subset enumeration checks each optimum. For a winner i of bid bᵢ, collect W₋ᵢ − (W − bᵢ), where W₋ᵢ is the best score with i absent. Losers pay zero.

Holding others fixed, let H be the best value of other jobs that fit alongside i. The threshold is uᵢ + W₋ᵢ − H, independent of bᵢ, where uᵢ is job size and cost. Since H ≤ W₋ᵢ, the threshold covers cost. A higher report wins, a lower one loses, and a tie is immaterial for a truthful bidder. Truth maximizes utility at every fixed profile of others' reports. Individual rationality follows. Truthful reporting is a weak dominant-strategy equilibrium. Uniqueness is unproved. The finite checks found no profitable unilateral change among 3,840 profiles. Repeating across a free choice of batch time, a manipulable order or private size would require a different proof.

**Group truthfulness fails.** Among 552 pairs, 68 benefit on the enumerated 141,312 joint reports. Maximum gain is 11. In zero-based batch 11, requests 2 and 4 have sizes 3 and 2, values 14 and 13. Under truthful reports, the former pays 14 and the latter is unserved. Joint reports 0 and 3 make the latter win at 2. Both previously earned zero and together now receive 11, while total welfare remains 28. Thus exact welfare can coexist with a large distributional shift. These are finite economic decisions only.

### Returning part of the residual

For each fixed participant i, compute mᵢ as the minimum resource surplus over every possible report of i, with others fixed. For actual residual R, every mᵢ ≤ R. Returning floor(mᵢ / n) conserves funds and does not affect individual incentives, because changing one's own report cannot change that rebate. The floor variant fails the customer target. For the rotating variant label integer residual units 0 through R−1, assign unit k to slot (k + batch) modulo n, and pay each slot only its assigned units below mᵢ. The units are disjoint, the total is bounded by R, and the same independence argument applies. This variant improves aggregate utility by 51 over metering, yet **36 customers still lose**, 89 gain and 115 tie. Neither access nor distribution is Pareto improved.

Both rebate rules pay some unserved participants. A fixed roster, fixed ordering and precommitted resource cost are essential. Entry motivated by rebates, coalitions under rebates, changes in rights, strategic service providers, affordability, delays and actual network operation remain unqualified. There is no authority here to redirect fees. Preserve the simple comparator. The dynamic program uses O(nC) score transitions per optimum at integral capacity C, with extra tie bookkeeping. Each winner requires another optimum and each rebate requires repeated clearing. This exercise contains no latency or scale measurements.

Run `python3 -B batch.py | cmp - batch.json` from this directory. No chain action or formal disposition changes.
