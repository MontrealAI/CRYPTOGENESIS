# Who gains when security and production share one economic path?

**Choose according to ownership and objectives.** The more selective 90% financing rule generated 13,575 modeled producer net in the coupled trial versus 13,328 from current payback and 11,459 with no expansion. Payback left greater customer benefit than the 90% rule. The payback advantage in the favorable standalone physical trial did not carry over. The inputs and funding assumptions differ. No causal attribution to coupling alone follows.

**Décision.** Comparer le solde du producteur et le gain des clients séparément. Avec le financement à 90 %, le producteur garde 247 unités de plus, tandis que les clients perdent 39 unités par rapport à la règle de récupération du coût. Préserver les sommes en litige. Les frais seuls ne couvrent pas le coût total de la sécurité. Aucun paiement réel.

[Study design](design.md) · [Policy](coupled.py) · [Observations](results.json) · [Independent implementation](replay.py) · [Readback and sensitivity](verified.json).

| Rule | Attempts | Paid | Producer net | Buyer increment | Installation cost | Service fees | Security cost |
|---|---:|---:|---:|---:|---:|---:|---:|
| Decline new work | 0 | 0 | −2,304 | 0 | 0 | 0 | 8,568 |
| No expansion | 688 | 473 | 11,459 | 4,766 | 0 | 10,320 | 13,252 |
| 90% of free earnings | 775 | 556 | 13,575 | 5,638 | 1,281 | 11,625 | 13,349 |
| Current payback | 774 | 554 | 13,328 | 5,677 | 1,373 | 11,610 | 13,348 |
| Investment hindsight | 775 | 556 | 14,090 | 5,638 | 766 | 11,625 | 13,349 |

## One ledger, separate owners

There are 24 independent eight-period opportunities. Each has a buyer pool of 24,000, a service enterprise with 1,800 and a dedicated security account with 810, all in modeled nominal credits. No cross-path spending. Protect 160 and 70 of old, unrelated obligations at the enterprise and security account respectively. The enterprise must also fund 12 per period of ongoing overhead, including on refusal. A buyer prefers service when the private value less price exceeds the modeled conventional alternative. The outside pool limits actual opportunity. Only already cleared orders can broaden access, by one additional eligible order per two earlier successes from that pool. No sale is forced. Greater deployed capacity, computing throughput, energy, labor and demand are all necessary to serve more customers.

The enterprise pays direct inputs and labor of 21–31 per attempt, with 15 extra in a supply shock. It separately pays 4 per licensed attempt, 8 for review and potential appeal regardless of decision, and 15 for a network service contract. Rejected work incurs the same cost. The amount 15 references the two 3-unit buyer actions, two worker actions and one reviewer action in the [separate ordinary Job history](../settle/README.md). The network bills the enterprise here even for unresolved attempts. This assumption is a hypothetical service tariff. The actual isolated network retains its original payer rules. A direct formula is used for each escrow maturity. No native transaction or cross-chain settlement is executed by this simulation.

Each customer fully locks its price. Cash clears after one, two or three periods. The independent grade is rounded down on the attempted quantity. Only approved, uncontested work without a service interruption settles. Objectively failed quantities refund their full price. Silence and unresolved challenges lock the full batch pending a separate remedy. In every original trading arm, 80 orders leave 8,670 protected in escrow. No income or forfeiture is inferred. Current closure costs are funded through the stated maturity only. Indefinite resolution and actual availability remain open. [recognize](../capital/policy.py) tests each homogeneous successful batch and refuses a second impact credit. The blocked funds are unavailable for all operations. No observed benefit, signing, new claim right, or authorization is implied.

The service quote uses [the four-role model](../cover/duties.py). For the stated probabilities and premium, the strict price is 8 per role. Budget a further 8 per role for checks and appeals, 3 for witnesses and 1 for archival service. This gives 68 real per ready interval. Each admitted order adds one real. The price assumes independent checking, 590/600 honest and 60/600 alternative success, effort 3, outside utility 2, outside premium 2 and joint premium 3. The greatest aggregate deviation is −17/15 under these assumptions. Honest useful duties and paid verification are the modeled operating case. An outage costs the full contracted readiness envelope as an adverse expense bound, without presuming an award to an absent provider. Unmodeled collusion, payer misreporting, willingness to appeal and concentrated control remain open.

[quote](../cover/cover.py) prices a worst nominal multiplier of two. After protecting 70, each new commitment must finance the entire contiguous service period through the latest escrow maturity at 136 per interval plus two additional recovery periods and 2 per new order. This includes existing duties once. The next charge is debited before new fees are usable. The reserve after it still covers the remaining commitment and recovery. No dispatch follows a known loss of service. In the three-period collection regime, 740 available is less than 136 × 6 = 816 even before variable cost. All four delayed markets refuse the order. With no jobs, 108 of 192 intervals have available funded service. Trading raises this to 150. In the 90% arm fees still fall short by 1,724. Opening capital absorbs that gap across separate finite paths. No permanent subsidy is inferred.

## Investment and accounting proofs

Each available installation adds ten slots after a one- or two-period physical delay. Never spend opening principal. Require surplus demand after counting earlier installations and their queues, physical access, enough remaining time to commission and collect, and realized cash after all costs. Compare a whole installation subject to a 90% ceiling on current accumulated free earnings against [plan](../capital/policy.py) with the current estimated contribution and observed reachable market. This is a different ceiling from V3's period-flow rule. If the current market is disputed, avoid new investment. In the exit regime, later lost service strands 515 of investment. A calibrated controller knowing the future would make no such purchases.

Only periods zero through five can initiate a productive build, giving 64 masks per market. Every legal purchase sequence under these common admission conditions appears in this family. The upper bound is exact for ending firm cash under this admission policy. It does not optimize pricing, contracts, markets, the alternative of ceasing all orders, or rights. The 90% policy is 515 short, payback 762 short. Every trace is reconstructed using prior escrows, due receipts, active schedules, production outlays, investment and security funding. At every close, buyer + escrow + enterprise + security + pending fees + outside expenses = 26,610. Outside expenses comprise enterprise outlays net of service fees, committed overhead, investment and the full network resource bill. Royalties and review are included once. Firm net plus the change in the security account removes internal transfers, without creating a right to redistribute. Customer increment is measured separately against another product. This is a model of financial flows rather than a complete social welfare function.

## Resizing the order

[Exploratory extension](resizing.md) · The original policy occasionally buys a positive expected unit margin in a batch too small to have even one whole successful delivery under the stipulated rounding rule. With the same 90% investment constraint, choose the feasible quantity maximizing the current estimated settlement count times price less the entire per-order cost. A zero quantity is eligible. Among quantities predicting the same number of completions, a smaller quantity strictly reduces cost. The challenger tests only the least such quantity per predicted count and verifies it against full enumeration. It has no information about subsequent outages. Historical work and current disputes are protected regardless of selection.

| Cohort | Admission | Paid | Producer net | Buyer increment | Firm plus security change | Available intervals |
|---|---|---:|---:|---:|---:|---:|
| primary | fraction90 | 556 | 13,575 | 5,638 | 11,851 | 150 |
| primary | resized90 | 552 | 13,797 | 5,594 | 11,920 | 150 |
| sensitivity | fraction90 | 547 | 14,526 | 5,479 | 12,320 | 150 |
| sensitivity | resized90 | 529 | 15,131 | 5,270 | 12,316 | 150 |

These changes test forecasts and integer quantities only. Foregone charges can reduce later security funding. Earlier budgets can restrict later work. A one-period maximum cannot guarantee the best repeated result. The extra 24 perturbed paths are sensitivity cases, with the same underlying shocks and different prices, customer values, pool, grading and installation cost. They are not separate field observations. The changes array records market index, regime, units cut relative to that period's affordable maximum, then changes in firm net, customer increment, paid volume and joint firm plus security cash.

## Verify

Run in this directory with Python 3.12, unmodified sibling study directories and assertions enabled.

```sh
set -eo pipefail
sha256sum -c frozen.sha256
sha256sum -c resizing.sha256
(cd .. && sha256sum -c loop/pins.sha256)
python3 -B coupled.py | cmp - results.json
python3 -B replay.py | cmp - verified.json
```

This conditional research cannot authorize a tariff, appointment, reserve withdrawal, investment, claim payment or change of law. Signed native experiments remain separate. No outside operator, independent commercial beneficiary or real security budget has been inferred.
