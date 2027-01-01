# Exact path frontiers · exploratory follow-up

After observing the original four cohorts, compare realized prospective choices with a clairvoyant bound over the identical 384 independent paths. Use the validated primary quote stream, one or no prospective four-provider dispatch per period, no inter-path funding. Keep the same sponsor, reviewer, provider eligibility, owner, area, incentive and strict value constraints. Maximize dispatch count and resource surplus, minimize gross quotes. Also compare funded resource-first choice with a fallback to another affordable group, plus a last-period variant where no later service competes for funding. Keep the observed fixed group, least nominal cost and the original resource-first rules. This follow-up consumes the confirmation cohort and is exploratory.

## Results

Run `python3 -B pareto.py slates.jsonl > pareto.json` on the same primary stream checked by `check_slates.py`. Each row uses the same 384 paths with no cross-funding. Gross and payer outlay are nominal units. Surplus is the modeled service value less resource and outside costs. It assumes a successful outcome. These dispatch decisions are simulations.

| Rule | Count | Gross | Payer | Surplus | Dominated paths¹ |
|---|---:|---:|---:|---:|---:|
| Original group repriced | 352 | 169,583 | 178,031 | 139,710 | 33 |
| Lowest gross | 428 | 207,229 | 217,501 | 167,204 | 16 |
| Least resource cost | 428 | 207,652 | 217,924 | 167,752 | 17 |
| Least resource cost among affordable offers | 428 | 207,652 | 217,924 | 167,752 | 17 |
| Lowest gross until last period, then least resource cost among affordable offers | 428 | 207,302 | 217,574 | 167,267 | 23 |
| Perfect foresight, maximum count then minimum gross | 429 | 207,225 | 217,521 | 167,502 | 0 |
| Perfect foresight, maximum count then maximum surplus | 429 | 208,283 | 218,579 | 168,618 | 0 |

¹ Another feasible schedule strictly improves one objective without worsening count, gross or surplus. The comparison permits foresight and excludes HHI, price uncertainty, contract rights outside these new offers and the cost of obtaining information. All no-dispatch paths remain in the data.

Resource-first earns 548 more modeled surplus at a cost of 423 extra gross units, with no aggregate count change. Filtering for affordability first ties it in these fixtures. There is no common unit price connecting gross to real surplus across shocks. The final-period variant cannot forgo an affordable final dispatch or lower surplus relative to lowest gross, because it uses the identical prefix and optimizes the final feasible menu. It may spend more. This argument needs a genuine final period with no future liabilities. It does not justify draining a rolling reserve.

The maximum-count frontier has **620 distinct gross–surplus combinations** after summing independent feasible path outcomes. The cheapest such point saves four gross units against lowest gross but costs 20 more payer units because the extra dispatch requires a 24-unit payer charge. At 207,229 total gross the maximum-count frontier reaches 167,606 surplus. Every individual path must use its own account. Comparing totals never authorizes a transfer between paths.

## Why one more dispatch needs future information

Seed 2449717842, market index 2 is the only count gap. At period 9 (zero-based), four lowest-gross dispatches leave 887 after that period's receipt. A fifth requires 700 + 24. Buying leaves at most 423 after the next receipt and 683 after the last, short of the respective 654 + 24 and 660 + 24. Skipping period 9 lets both later dispatches clear. Periods 0, 4, 5, 7, 10 and 11 then cost 3,731 gross and generate 1,559 surplus. Conversely, a continuation with no later viable service requires buying all five opportunities through period 9 to reach five. The two paths share that prefix. No causal policy with unknown future availability can always attain the count oracle on both continuations. The second continuation is a thought experiment. A known deterministic test seed is not unknown future demand.

## Exactness and reproduction

Inputs are pinned to the validated primary-stream SHA-256. Keep only positive-value quotes after all 60 charges, including provider fees. Carry 800 starting sponsor units plus realized income, subtract gross + 24 each purchase, and debit 12 separately from 144 reviewer units. A skip always remains available. For equal past count and no larger cumulative gross, every suffix feasible from the other state is feasible from the cheaper state. If surplus is also no smaller, discard the dominated prefix. Apply across-count dominance only after all periods. An independent recursion instead keeps maximum cash at every attainable (count, surplus), including dominated pairs. The two terminal frontiers agree on every path, yielding 2,717 distinct path-specific points across 384 paths.

Aggregate maximum count requires every path to achieve its own maximum. Add these frontiers pairwise, retaining nondominated gross–surplus sums. The JSON preserves all per-path objective triples, the outcomes of five causal policies, the aggregate maximum-count frontier and frequency distributions. It does not enumerate all assignments tied on the same objectives. Prior resource and incentive assumptions, all constitutional constraints and all operational holds remain unchanged.
