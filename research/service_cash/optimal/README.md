# R6 fixed-provider price comparison

**Exploratory only. Keep the H37 repeat on HOLD.** This optional study prices the same four providers as the original adaptive R6 slate. Each prospective price stays at or above that provider's original bid schedule. No bond, slashing, replacement, payment, new supply or change to accrued rights. No authority to adopt the rule. The cohort seeds and outcomes were already visible.

From the repository root, run with Node 24. No additional packages are needed.

```sh
node research/service_cash/optimal/check.cjs > optimal.json
```

The default uses the deterministic [native stress](../../../qualification/tokenogenesis/evolution_native.py) account snapshots as illustrations. To check a retained run, first follow the [cash review](../README.md) and verify the native history with its independently retained checkpoint digest. Save the review output as `coverage.json` alongside `pin.json`. The following command checks the digest, H37 balances, amounts, charges and matching tip. Native authentication remains the preceding review's responsibility.

```sh
node research/service_cash/optimal/check.cjs pin.json "$PIN_SHA256" coverage.json > optimal.json
```

## What is optimal

Use the [frozen game](../../../docs/tokenogenesis/engine.js) with prices in whole nominal credits, gains in hundredths of a real credit and no fixed payment. Let P be purchasing power, d the audit percentage, b the bribe, X the external premium and a the cartel premium. The generated values give integer D = P × d / 100, including the inflation and reduced-detection cases. With cost Cᵢ and outside option Oᵢ, write Fᵢ = 100(Cᵢ + Oᵢ) and Rᵢ = 20Cᵢ + 100(Oᵢ + b). Fabrication gains Fᵢ − Dpᵢ and censorship gains Rᵢ − Dpᵢ at price pᵢ.

Exit and reduced effort are no better than fabrication. A split identity loses 100. For a required loss g between 1 and 100, test each individual, every fabrication pair with bonus 100a, every censorship pair with bonus 100b and every censorship triple with bonus 100(b + X). Other deviators only add losses. Two fabricators and two censors split into disjoint pairs. The bonuses each apply once. Thus these bounds suffice for the stated additive game. A separate forward pass through the engine scores all 1,296 profiles, including the honest profile, for every compared vector.

For each triple excluding i require a price sum of at least Tᵢ = ceil((sum of the three R values + 100(b + X) + g) / D). Each price appears three times. The first slate gives T = [252, 254, 254, 252], so the total is at least ceil(1012 / 3) = 338. The solver also uses individual floors and each omitted provider's floor plus its triple bound. It always checks that one less is infeasible. For fixed total S each price is bounded above by S − Tᵢ. Enumerate two prices and intersect the exact integer intervals for the remaining two. Feasibility is monotone in S. Among minimum totals maximize the loss floor, then choose the lexicographically first vector. No floating-point tolerance is used.

## Comparable quotes

The first market values service at 369. The example maps one nominal credit to one TEST solely for sensitivity. Fees total 60 across accounts, including 24 paid by the sponsor, 12 by the reviewer and 6 by each worker. The joint value screen requires a strictly positive margin after all 60. They are internal transfers and must never be counted again as welfare losses.

| Premium bound | Method | Prospective gross prices | Gross | Gross + charges | Worst gain |
|---:|---|---|---:|---:|---:|
| 150 | [Uniform increase](../../../docs/tokenogenesis/fixed-slate.cjs) | 88, 91, 86, 82 | 347 | 407 | −1.00 |
| 150 | Strict minimum | 85, 83, 84, 86 | 338 | 398 | −0.80 |
| 150 | Require one credit of loss | 85, 84, 84, 86 | 339 | 399 | −1.00 |
| 153 | Strict minimum | 86, 84, 85, 87 | 342 | 402 | −0.50 |
| 153 | Require one credit of loss | 85, 85, 86, 88 | 344 | 404 | −1.00 |

The 338 price ties the earlier [equal-risk](../../../docs/tokenogenesis/coalition.cjs) result on this case. The 344 vector remains strictly safe in the stated game through 153, where the original 347 quote allows a gain of 1. None clears the first value screen. The actual 207 gross settled at H37 is unchanged. At 338 a repeat leaves the sponsor 157 short and the reviewer 10 short. An unused balance in another account cannot pay either obligation.

## Reading the comparison

Every period uses the original adaptive provider selection. Compare a uniform increase, equal per-provider risk bounds restricted to that slate, exact strict minimum and a one-credit loss floor. The first three rows of `rows` use X = 150, then three use X = 153. The last three test X = 150 with six avoided nominal fees added to each exit, fabrication, reduced-effort or censorship gain. A split identity still incurs the same fees. If splitting could save six units too, its fixed one-credit loss would no longer deter it. The fee stress increases the first optimum to 364. At 30% detection alone the first strict minimum is 1,011. Unknown control, delivery failures, external rewards above the bound and real verification costs remain unresolved.

- `originalGrossOnly` reproduces the original uniform 435 / 450 / 420 periods and compares exact 455 / 471 / 447. Each market starts with 800, receives only current income and deducts paid offers.
- `feeScreen` also debits the sponsor's 24, checks worker capital and net utility after 6 each, and requires value to cover gross plus all 60 at the period's power. Conditional counts are 155 / 183 / 155 versus 187 / 211 / 183. The synthetic paths lack an independent reviewer balance. These are affordability screens. No full path survives.
- `oneOffH17` compares mutually exclusive historical snapshots with the original four worker IDs, exact role balances, no other reserves and no future funding. At 150 the optimum clears 9 more individual cases than uniform and 2 more than equal risk. For example seed 470598196, market 67, period 0 has value 380 against 383 uniform, 381 equal risk and 379 exact. The 1-unit margin and 0.10 worst deviation loss are fragile. These scenarios cannot be funded simultaneously. H17 could fund only one review tranche. `oneOffH37` clears zero. No demand or a zero joint margin always holds.

**FR** · Prix entiers à prestataires constants. Au premier marché, le minimum de 338 exige 398 unités pour une valeur de 369. Les soldes après le bloc 37 ne permettent aucune reprise. Les simulations ne modifient aucun droit acquis et ne déclenchent aucun paiement.
