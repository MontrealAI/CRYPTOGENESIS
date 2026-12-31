# I03, J05, X01 · Financing a real bottleneck
31 December 2026 · Conditional research in disposable units. No investment, payment, assignment or authority.

**First protect committed costs. Then buy usable, incremental capacity only from realized free earnings.** A good forecast cannot settle an invoice. In the 96 primary cases, even the hindsight buyer could not improve on keeping existing capacity. This null result matters. It does not substantiate the superiority of an adaptive rule.

**Décision.** Protéger les sommes déjà dues et vérifier les ressources physiques avant de financer un agrandissement. Dans les 96 premiers marchés, aucune installation supplémentaire ne s’est réalisée. Dans une seconde série favorable, la règle de récupération du coût dégage 3 873 unités nettes de plus que le taux fixe de 90 %, mais immobilise 1 345 unités supplémentaires et perd dans quatre marchés. Aucune vente ni rentabilité réelle n’est établie.

## What the existing implementation establishes

The [#449 original](https://github.com/MontrealAI/CRYPTOGENESIS/blob/ad3d11c4138182a0e8a56f9d31ce876d1a53f449/research/tokenogenesis_omega/frontier.py#L79-L165) yields ten million reachable year-eight orders, only 700 attempts and 686 simulated acceptances. On the adverse path expansion loses 354.45 in present value while static earns 1,827.36. Its [first 12 unseen inputs](https://github.com/MontrealAI/CRYPTOGENESIS/blob/ad3d11c4138182a0e8a56f9d31ce876d1a53f449/research/tokenogenesis_omega/frontier.md#L19-L36) give worst normalized regret 0.052087 for fixed 90% versus 0.521610 for the frozen mixture. The optional prior check in verify.py binds those results to exact archived hashes.

[Flywheel](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/ee2d08580578eef0b6042d8393e8376df99952f6/enterprise/frontier.py#L129-L184) separates expected avoided rework from available earned cash and checks a stop flag. Its actual replay is outside this study. [Prospective terms](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/ee2d08580578eef0b6042d8393e8376df99952f6/commercial/terms_exact_v2.py#L6-L20) retain unpaid claims. [Metering](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/sovereign_compute/omega_meter.py#L90-L120) can establish usage without incremental customer value. A hundred successful calls costing 1 each with willingness to pay zero destroy 100 units. [R5](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/qualification/tokenogenesis/inventor.py#L1-L65) retains the exact conventional alternative. These source-specific limits remain.

## Can learning beat a fixed rate?

[v3.py](v3.py) invokes the [exact V3 simulator](https://github.com/MontrealAI/CRYPTOGENESIS/blob/a8fa509cda1db7a8cfad606dd8ddb9fe7c7aa367/research/r318_mixed_lab/economic_capture/fast_takeoff/chronos_policy_lab.py#L90-L209) unchanged. The 24 new scenarios × 27 arms have 72 months each. All use the same opportunity assumptions per scenario. This is a test of transfer across repeated, distinct hypothetical planning episodes, separate from a century trajectory. Charge qualified net less all investment and uncovered overhead, no liquidation value. V3 debits operating overhead up to available cash. We record the difference to the scheduled overhead as a shortfall, without inferring a real debt. Fully 189 of 648 outcomes have some uncovered cost. Each of fixed 90%, fixed 100% and capacity-aware 100% with one month of runway has seven such cases. If that overhead is mandatory these paths fail financing even when book cash is nonnegative. Charging the shortfall does not repair financing.

| Prospective rule | Worst normalized regret | Total over 24 | Worst, reversed order |
|---|---:|---:|---:|
| Fixed 90% | 0.066698 | 0.144430 | 0.066698 |
| Fixed 100% | 0.080538 | 0.089233 | 0.080538 |
| Capacity-aware 100%, one month | 0.918650 | 5.918464 | 0.918650 |
| Frozen gross-net mix | 0.558422 | 3.561568 | 0.558422 |
| Frozen after-investment mix | 0.671087 | 4.298715 | 0.671087 |
| Previous episode winner | 1.000000 | 7.101071 | 1.000000 |
| Evidence-weighted update | 0.571317 | 3.035185 | 0.619870 |

For each episode subtract an arm's adjusted outcome from the highest, divide by the observed 27-arm range, and assign zero loss on ties. This makes losses comparable by relative performance while ignoring absolute scale. Lower is better. The controller sees complete, independently confirmed counterfactual results only after each episode. Start with unit weights. Select proportional to weight and multiply each by 1 − loss/2. This is a distribution for one entire episode. No real capital is randomized. For a nonanticipating environment the expected loss is the weighted average. If the environment can observe the realized draw before deciding, this guarantee does not apply.

The sum of weights contracts by exactly 1 − expected loss/2 each round. Since 1 − x/2 ≥ 2^(-x) for x in [0,1] by convexity of the exponential, a fixed expert with total loss L retains weight at least 2^(-L). Using 1 − y ≤ exp(−y), total expected loss is at most 2 ln(27) + 2 ln(2) L. This finite bound is loose. The observed excess over the best fixed expert is 2.945952, or 2.839284 in reverse. Fixed 90% minimizes the largest loss among 27 individual experts, while fixed 100% minimizes total loss. Reject the update as a general replacement. No estimate of externally measured learning or universal dominance follows.

## The separate physical and liquidity decision

[Protocol](protocol.md) and [extension](extension.md) distinguish the original sample and a subsequent explicitly favorable sensitivity. Prior to generation, SHA-256 of protocol.md, policy.py and market.py in that order sets the primary seed. A digest of its hexadecimal form followed by extension.md seeds the second sample. The first sample's scheduling null prompted the extension. There is no independent timestamp or claim of external blindness.

Each market is separate. There are eight periods with ten initial slots. Charge readiness 60 each period from 1,600 opening cash and protect the entire unpaid balance. Reinvest only the excess over the original principal after receipt, wages, processing materials, power, QA, remediation, fees, royalties, unsuccessful attempts, idle readiness and earlier installation costs. No end credit for plant. Planned installation outlays include hardware, end-of-life and commissioning. These are all modeled costs. Inputs exclude unpriced real-world externalities, financing and enforcement expense. Nominal cash is not discounted in this trial.

A buyer's outside option is the independently priced alternative. Customer utility is own value less price less that alternative's net. A provider can decline new business. The owner values residual cash and cannot redirect unpaid obligations. The evaluator and reproducer cannot be beneficiaries in the tested rule. The physical module assumes truthful independent records of commitments and performance. The shared service policy takes business only if expected margin after estimated rejection and dispute fractions is positive, settlement can occur by period eight, and funding and capacity suffice. Realized acceptance and uncontested counts round down separately. Rejected and disputed deliveries retain their expenses but receive no income in this horizon. No existing entitlement is canceled. Collections arrive after one to three periods. No credit before receipt. Reserved disputes are outside incremental investment cash.

Each module has ten slots and a one-to-three-period commissioning lag. There is at most one installation opportunity per period in this experiment. Materials, staffing, site allocation, accessible compute, power and outside orders constrain investment. Enrollment, projected turnover and macro opportunity contribute zero. Existing and queued capacity both count when testing additional need. All policies require positive demand, physical headroom, time to commission and collect, and realized funds. Current payback requires incremental usable slots × estimated unit contribution × remaining productive periods strictly greater than installed cost. Trailing payback takes lower componentwise margins and limits across at most three observed periods. Current observations are estimates, never guaranteed future floors. Fixed rules apply 90% or 100% to current realized net and must finance a whole installation. Capacity-aware also requires full utilization and another current-cost period of cash. Mixed arms are prior probabilities applied to a single whole-path choice between these projected alternatives. These projected rules differ from V3, which allows partial spending.

The first 96 markets collectively clear 2,445 modeled jobs and retain 19,635 units. No installation occurs. In the separate 96-market favorable stress, collection takes one period and prices double with an equal increase in buyer gross value. Neither scenario is a forecast.

| Favorable stress | Total retained | Installed cost | Cleared jobs | Worst gap | Paths at hindsight |
|---|---:|---:|---:|---:|---:|
| Static | 229,411 | 0 | 3,043 | 5,411 | 47 |
| Fixed 90% | 315,065 | 14,539 | 4,406 | 920 | 72 |
| Fixed 100% and capacity-aware | 314,969 | 14,635 | 4,406 | 920 | 72 |
| Original net mixture | 315,008.19 | see component arms | — | 920 | 72 |
| After-investment mixture | 314,995.93 | see component arms | — | 920 | 72 |
| Trailing payback | 296,001 | 11,100 | 4,146 | 2,108 | 60 |
| Current payback | 318,938 | 15,884 | 4,494 | 711 | 78 |
| Exact cash hindsight | 321,933 | 12,997 | 4,475 | 0 | 96 |

For current payback, 628,948 gross less 61,052 royalties, 186,994 variable costs, 46,080 readiness and 15,884 investment leaves 318,938. The 59,168 service and 22,970 review amounts are components, not added costs. Customer incremental benefit totals 67,659 versus 66,678 at fixed 90%. Payback wins nine, loses four and ties 83 against fixed 90%. Its fast subtotal is 86,905 versus 85,172. In margin case 74 it earns 3,845 versus 4,060. Stalled markets favor static over both at aggregate level. Capacity is valuable only where it can actually serve purchases. Different owners cannot pool these totals.

Every admissible binary installation schedule is represented by an eight-bit mask, with infeasible purchases refused under identical rules. Enumerating 256 masks per path therefore gives an exact bound for the shared operating policy and information-relaxed installation choice. A second implementation recursively branches at every feasible installation from reconstructed accrued cash. It checks all 1,344 named traces and verifies the best achievable ending cash on all 192 paths. The first independent checker omitted licence expense at its final comparison and correctly failed to match. Restoring that charge in the checker resolved the discrepancy. No producer output changed. By induction, after each outlay the unpaid readiness balance is covered. Future sales cannot cure an earlier cash deficit. The cash optimum need not maximize accepted volume. No claim of optimal order selection, credible control or exogenous demand is made.

## Handoff without authority

Use [policy.py](policy.py) directly. The exact example in [results.json](results.json) passes recognize(record, set()) with 15 customer increment and 40 free earnings. A missing journal, reused canonical ID, shared controller, nonfinal or contested amount, missing right, or nonpositive increment receives no new impact credit. It passes 175 negative cases. The caller must provide genuine independently established group identities, final receipts, frozen terms, full exposure and a durable atomic per-entitlement journal. This read-only function does not verify strings, settle a claim or reserve money. Truthful revelation by colluding parties is unproved. A shared beneficiary falsely claiming independence could obtain unwarranted credit. Where sources cannot be verified, abstain from attribution. Preserve the original accounting and credit reports separately. J05 commercial proof remains HOLD.

For CENTURY, feed existing per-period balances, energy and compute throughput, usable orders and skilled installation opportunities into plan using the documented keyword names. The 576-case boundary test includes unavailability and refusal. Use existing controller evidence and physical units. Apply any hypothetical installation only in the caller's authorized simulation with its own commissioning delay. Do not add these cross-sectional totals to another ledger. The FIRST PRODUCTIVE ECONOMY lane can use recognize with costed counterfactuals and actual receipts when available. The launch lane receives no operating instruction. X01 field learning and independently controlled evaluation remain HOLD.

### Reproduction

Run in this directory under Python 3.12 with assertions enabled. Set PRIOR to the absolute #449 research directory and FAST to the exact #439 fast_takeoff source folder. The first checks use stored observations. Remaining commands regenerate them.

```sh
set -eo pipefail
sha256sum -c freeze.sha256
sha256sum -c extension.sha256
python3 -B verify.py "$PRIOR" | cmp - verification.json
python3 -B compare.py | cmp - results.json
python3 -B market.py | cmp - market.json
python3 -B extension.py | cmp - extension.json
python3 -B v3.py "$FAST" | cmp - v3.json
```

In both physical JSON files each log row contains installed capacity, attempted, accepted, uncontested, net royalty-adjusted receipts arriving, variable costs, installation, closing cash and remaining readiness. Review and service columns must not be counted twice. Controllers, contracts and prices are synthetic. All verification algorithms were developed under one administration.
