# One economic state for two horizons
## Un même état économique pour deux horizons

### Scope

The living engine is a conditional extension of the frozen economic simulation. It starts in January 2027 with the same five modeled balances, operating capital and customer budget. It projects monthly activity through December 3026. The 1,200-month and 12,000-month views use the same start state, evidence schedule, event order and rules. January 2127 and January 3027 are boundary dates. Neither adds production.

The separate MILLENNIUM signed history establishes a distinct laboratory result. This economic path creates no signed history, authorizes no actual transaction, and confers no rights on an account. Evidence events are external inputs. Every numerical transfer from an observation to a market assumption must be justified separately. The engine itself cannot authenticate a source or establish that a technical improvement creates buyers.

### Calling the engine

Load `long.js` directly in a browser or use the CommonJS exports with Node.js. The example checks the neutral reference. Run each scenario separately to conserve memory.

```js
const {runLong, verifyPrefix, closeLong, csv} = require('./long.js')
const century = runLong({}, [], 1200)
const millennium = runLong({}, [], 12000)
verifyPrefix(century, millennium)
console.log(closeLong(century), closeLong(millennium))
```

The browser equivalents are `runLong(...)`, `runLong.verifyPrefix(short,long)`, `runLong.close(rows)` and `runLong.csv(rows)`. CSV formatting, field order and the 1,200-month neutral snapshot match v1. The v1 FAST file digest is `cd4dce7ea32d4b851cf07127d1f68946b98b7d0b26cf7a405c3f1e9dbf335b8f`. The inherited no-ASI preset uses month 12,000 as the new horizon sentinel. An explicit transition at 1,200 means January 2127.

The effects list is ordered. Each unique ID designates one deterministic event or service. The caller must pass the same list to both views, including any later events. Set `track:1` to show the extra monitoring fields even for an empty list. Inputs are integral. Month zero is January 2027. Each window includes its start month and excludes its end month. Omitted durations last to the end of the simulation.

| Field | Interpretation |
| --- | --- |
| `id`, `start`, `months` | Unique source or scenario ID, first eligible month, duration |
| `setupUSD`, `monthlyUSD` | Initial outlay and optional monthly service expense, paid from available opening cash |
| `agiDelta`, `asiDelta` | Signed calendar shifts on first activation, in months. Negative values accelerate unresolved milestones |
| `lagDelta` | Signed change in lead time for new purchases only. The minimum is one month |
| `costBps`, `priceBps` | Multipliers on unit operating expense and offered price |
| `computeBps`, `energyBps`, `materialsBps` | Multipliers on distinct productive constraints |
| `reviewBps`, `rightsBps` | Multipliers on evaluable and lawfully serviceable capacity |
| `demandBps`, `qualityBps` | Multipliers on initial opportunity volume and acceptance quality, before buyer choice |

Multipliers use 10,000 basis points for identity. Increases and decreases compound in source order with downward rounding to basis points at each step. Effects start only when qualified by the external evidence mapping. A technical signal need not affect demand or legal rights. No multiplier moves currency by itself.

### Timing and accounting

1. Refund the prior dispute escrow, then commission previously funded projects when due. Determine service coverage from the prior controller count, current resources and existing storage.
2. Pay required service and restoration costs first. A paid effect can operate only with service and sufficient remaining opening cash. Its setup expense is charged once. Its recurring expense buys that month only. If a month is unaffordable the effect is deferred, without debt or automatic renewal beyond its window. Free evidence can be observed during interruptions.
3. Apply milestone changes prospectively on first activation. The current month is the earliest possible arrival and ASI must follow AGI. Earlier months never change. Calendar revisions persist after the temporary operating effects expire.
4. Apply capacity changes and voluntary buyer tests. Attempts are bounded by available operating cash, physical production, energy, materials, policy rights, verification and settlement. A missed contract creates no revenue. Expenses from evidence enter operating costs once and reduce the capital allowance.
5. Settle accepted orders and retain disputed buyer funds in escrow. Preserve exact atom balances independently of dollars. Prior sales never return to buyer balances as new demand. A closure refunds only the final dispute balance. For the longer path the same first-century refund occurs at the opening of month 1,200.
6. Reinvest from qualified surplus after costs and shares. Capacity orders use effective resource needs and their own lead times. A later delay does not change orders already placed. To reproduce the v1 first-century boundary exactly, contracts whose delivery would reach or cross month 1,200 are deferred during that first century. New orders can resume in month 1,200. The final cutoff is month 12,000. No new ledger, funding refill or equipment grant occurs at the seam.

### Interpretation of the long tail

The input opportunity ramp saturates. After the prior 408-month interval for FAST, growth follows a bounded multiplier with age in months, `1 + a × age / (age + 240)`, subject to the original basis-point rounding. The tail parameter is 0.25 for renewal, 0 for flat demand, −0.80 for contraction and 0.90 for abundance. In later scenarios the tail starts after the later of month 407 and 371 months after ASI. Opportunity volume sets no claim to the Earth’s GDP. The competitor quote approaches its existing floor. The model assumes no physical depreciation, population replenishment or spontaneous redistribution of earnings. These omissions make it a stress test of fixed liquidity, not a forecast of economic life in 3027.

The US$6 × 10¹⁵ customer endowment is finite. Costs, reinvestment, retained surplus and refunds reconcile to opening funds every month. Monetary balances and ordinary dollar flows must be safe integers. Token atoms, archival storage and network traffic are represented with arbitrary-precision integers and exported as decimal strings. Use arbitrary precision when summing gross opportunity and traffic across the entire horizon. Percentages and probabilities are display ratios. Neither is a monetary entry.

At very low liquidity, integer cohort rounding can leave a few attempted orders, none accepted, and repeated refunds. This is exhaustion of economically useful demand under the stated rules. It cannot establish the permanent extinction of real commerce. Fees do not replenish dollars. Infrastructure costs continue while service is affordable.

The inherited committee policy retains its **per-century** 1,200-draw budget. The tracked `riskBound` sums the analytical per-draw upper estimates for months with verified service. Across ten centuries the sum can approach 10⁻⁵. A 10⁻⁶ millennium ceiling would require a new policy comparison and would not preserve the same first-century rule. These are hypothetical probabilities under the declared control model.

The optional `frame` setting reproduces the isolated signature-map sensitivity. The default `v1` is unconstrained. Under `monthly`, a threshold of 77 or more disables modeled service for that month. Under `persistent`, the first such month disables the rest of the path by assumption. The 77-signature map with short labels exceeds the 2 MiB limit by 474 bytes. A smaller signature map alone cannot prove that a complete block fits. The gate is recorded separately as `frameBlocked`. The inherited reason field may say security even when the size gate caused the interruption.

### Lecture en français

Le moteur prolonge la simulation économique de janvier 2027 à décembre 3026. Le siècle et le millénaire suivent le même chemin pendant les 1 200 premiers mois. L’essai MILLENNIUM sur l’historique signé demeure une expérience distincte. Les résultats économiques ne constituent aucune autorisation financière ou opérationnelle.

Le mois zéro correspond à janvier 2027. Une observation peut modifier la trajectoire à partir du mois où elle devient utilisable. Un changement de date s’applique une seule fois aux étapes encore à venir. Il ne peut réécrire le passé. Une valeur négative avance la date prévue. L’ASI doit suivre l’AGI. Chaque multiplicateur vaut 10 000 au point neutre. La capacité de calcul, l’énergie, les matières, les droits, l’évaluation, les coûts, les prix et la demande demeurent distincts. Les valeurs numériques attribuées aux observations sont des hypothèses à justifier séparément.

Le modèle rembourse d’abord les sommes en litige, met en service les commandes arrivées à échéance et réserve les dépenses de sécurité et de rétablissement. La trésorerie d’ouverture finance ensuite chaque service payant admissible. Les frais initiaux sont imputés une seule fois. Si les fonds manquent, l’utilisation est reportée sans dette. Les délais révisés s’appliquent uniquement aux nouvelles commandes. Les engagements qui franchiraient la première clôture sont différés pour reproduire exactement la version initiale. Les commandes peuvent reprendre en janvier 2127 sans remise à zéro des comptes.

Après la période de référence, les débouchés évoluent selon une courbe bornée. Le modèle suppose que les équipements ne se déprécient pas et que la clientèle ne reçoit aucun apport automatique. Le budget initial finit donc par limiter les achats. L’arrondissement des petites cohortes peut empêcher toute nouvelle prestation acceptée malgré un faible solde résiduel. Les dépenses de sécurité se poursuivent tant que la trésorerie le permet. La clôture rembourse le dernier solde en litige, sans ajouter de mois de production.

Le seuil de risque d’un millionième demeure propre à chaque siècle. Le cumul analytique sur dix siècles peut atteindre un cent-millième. Le test facultatif de taille suspend le service lorsque la carte de signatures dépasse la limite de 2 Mio. La suspension peut être réévaluée chaque mois ou maintenue jusqu’au terme selon l’hypothèse choisie. Une carte de taille admissible ne suffit pas à démontrer qu’un bloc complet peut être transmis.
