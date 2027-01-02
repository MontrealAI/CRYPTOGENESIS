# FAST TAKEOFF Ω — V3 bounded reinvestment policy comparison

**Research only; no financial advice, valuation, prediction or actual value.**
A matched model-policy experiment extends V2 without replacing its main
FAST TAKEOFF path. All six model years retain exactly the same opportunity,
capacity, cost, legal/evidence gates and modeled SOV supply. Reinvestment
does not generate a second earned claim.

Twenty-seven policy settings (seven fixed reinvestment fractions and twenty
capacity-aware combinations) were crossed with ten scenario assumptions.
The capacity-aware family invests only when the observed qualified activity
is profitable, physical capacity is fully utilized, and actual-in-the-model
reachable opportunity, affordability, custody and token funding support the
work. It reserves a parametrized one-, two-, three- or six-month modeled
operating runway. These are test parameters, not protocol limits or
recommended obligations.

The independent second audit reproduced V2's original 65% main-scenario
72-month economics exactly, and verified all 270 comparisons, win/tie/loss
counts, cumulative net less reinvestment, nonnegative modeled cash and
normalized regret across the tested range of each scenario.

| Policy | W / T / L versus fixed 65% |
|---|---:|
| Fixed 75% | 8 / 1 / 1 |
| Fixed 90% | 8 / 1 / 1 |
| Fixed 100% | 7 / 1 / 2 |
| Capacity-aware up to 100%, one-month runway | 3 / 1 / 6 |

No tested alternative Pareto-dominates the 65% baseline under raw net across
every modeled environment. The fixed 90% path improves eight matches, but
under zero modeled token turnover it loses versus the baseline. Improved
raw net in the extreme main trajectory is minute relative to the assumed
economic scale. The capacity-aware 100% / one-month runway path has the
smallest maximum **range-normalized regret** (0.1845330) among the tested
grid, compared with 0.2100286 for fixed 100%, not a universal optimum.
Its worst-case regret occurs in the delayed transition. This objective
normalizes each scenario against its tested best and worst policy; it does
not express empirical probabilities, real-dollar loss, or a market ranking.

The strategic lesson is not to mandate a fixed universal reinvestment
fraction. It is to guard verified cash, qualification, circulation, real
deployment capacity and economic demand separately, and re-evaluate the
choice as the environment changes.

Reproduce from this directory:
```sh
python -B chronos_policy_lab.py > fast-v3-policy-results.json
python -B audit_policy_results.py > fast-v3-policy-audit.json
```

## Comparaison conditionnelle des politiques

Vingt-sept politiques ont été confrontées à dix hypothèses, sur six années
modélisées, sans modifier les autres règles. La politique à capacité
observée ne réinvestit que lorsque les prestations qualifiées sont
rentables, la capacité physique pleinement utilisée, les débouchés et
les moyens de paiement disponibles. Elle conserve une trésorerie modélisée
de durée paramétrable; aucun plafond opérationnel n'est imposé à SOVEREIGN.

Aucune variante ne domine la référence fixe de 65 % sur l'ensemble des
dix hypothèses. La politique fixe de 90 % améliore huit résultats, mais
échoue à dominer dans le scénario sans circulation monétaire modélisée.
La variante à capacité observée (jusqu'à 100 %, un mois de trésorerie)
minimise le regret maximal normalisé **dans cette grille précise**,
sans constituer un optimum général. La meilleure politique dépend
notamment de la demande, de la capacité, des coûts et de la circulation.
Aucune prévision, représentation financière, émission ou dépense réelle.
