# What changed in the century model?
## Independent research note · Note de recherche indépendante

**Scope of the pass** — A separate analyst reproduced the economic predecessor and audited the successor with a second implementation of key tests. The linked model, its synthetic authorizations and its estimates remain research. This was an internal review without third-party certification. No constitutional qualification case is released.

**Portée du résultat favorable** — Une analyse distincte a reproduit le modèle économique antérieur et vérifié le nouveau modèle au moyen d’une deuxième mise en œuvre des principaux contrôles. Les autorisations simulées et les estimations demeurent des hypothèses de recherche. Il s’agit d’un examen interne, sans certification externe. Les 163 cas de qualification constitutionnelle demeurent en suspens.

## 1 · Why the numbers changed

The most informative comparison holds capability dates constant. The original model prices a hypothetical AGI lot at US$10 million and rapidly scales cells to deliver up to 100 lots each month. The new economy prices a job against a competing offer, requires a funded buyer and waits for production and verification resources. Its gross collections enter once. Its net measure subtracts operating costs **and committed capital**. Since both the unit of work and the financing rules changed, a difference between versions does not identify the causal effect of settlement technology.

| July 2027 through December 2029 | Frozen V2 | Coupled model |
| --- | ---: | ---: |
| Count used for gross | 700,199,166 recorded lots | 71,963 accepted jobs |
| Gross used in net, US$ | 7,001,991,660,000,000 | 5,799,617,379 |
| Operating costs, US$ | 857,355,442,427,169 | 2,390,678,637 |
| Investment, US$ | 4,999,435,000,000 | 180,843,441 |
| After investment, US$ | 6,139,636,782,572,831 | 3,228,095,301 |
| Fraction of AGI reference, % | 40.930912 | 0.000021521 |

The familiar 40.964241% in V2 is **before** reinvestment. Comparing this directly with the successor would change the numerator twice. The same distinction applies in 2030. The first twelve ASI months produce 41.776872% before investment in V2, 41.776521% after it and 0.000000003318% in the coupled case. A run rate for December is a separate calculation.

[bridge.csv](bridge.csv) gives six windows in integer cents. Each month, split the gross difference exactly into (average quantity × price change) and (average price × quantity change), then subtract changes in operating and capital spending. This symmetric accounting identity uses each model’s declared work unit. Altering the size of a lot changes the split even when gross is unchanged. These six windows overlap and cannot be added together.

### Pourquoi les résultats changent

Les dates d’arrivée hypothétiques de l’AGI et de l’ASI demeurent les mêmes. L’ancienne simulation attribuait une valeur de 10 M$ US à chaque lot de la phase AGI. Une cellule de production pouvait traiter jusqu’à 100 lots par mois. Le nouveau modèle compare le prix de chaque prestation à celui d’une offre concurrente. Il vérifie le budget du client ainsi que la capacité de production et d’évaluation avant d’engager les fonds.

De juillet 2027 à décembre 2029, les 700 199 166 lots inscrits de l’ancien modèle laissent place à 71 963 prestations acceptées. Après déduction des charges et des investissements, la part du montant de référence passe de 40,930912 % à 0,000021521 %. Le chiffre historique de 40,964241 % précédait le réinvestissement. Pour les douze mois de 2030, les parts après investissement atteignent respectivement 41,776521 % et 0,000000003318 %. Un rythme annualisé calculé en décembre répond à une autre question.

Le fichier [bridge.csv](bridge.csv) répartit l’écart brut entre l’effet du prix et celui du volume, puis déduit les écarts de coûts et d’investissements. La décomposition utilise les prix et les quantités moyens des deux modèles pour chaque mois. Comme les unités de travail diffèrent, on ne peut attribuer cet écart au seul réseau de règlement. Les six périodes se chevauchent.

## 2 · What the interventions establish

In the coupled simulation the independent check traces a two-way effect. Reducing the demand input to 8% lowers peak modeled controllers from 1,862,419 to 148,992. Conversely, stopping security service for twelve months beginning in May 2030 changes subsequent productive work. At reopening in May 2031 there are 201 controllers instead of 667 and 7,790 attempts instead of 12,623. Century net falls 1.38%. Losing the verifier has the same output effect over that window but costs more because the network remains funded. The shared failure patterns expose a modeling limitation. Several distinct shocks use the same stop rule.

A 24-month commissioning delay instead of five reduces net by 82.83%. Suppressing research reduces it by 42.60%. Permanent loss of service from January 2067 reduces it by 63.08%. Zero fees leave primary cash flows unchanged because security is separately funded. At zero demand the network spends US$38,099,492 including restoration and collects nothing. This result measures depletion under the assumed endowment. It does not show perpetual solvency.

### Ce que révèlent les essais

Lorsqu’on ramène la demande à 8 % de la valeur de référence, le nombre maximal d’entités de contrôle simulées passe de 1 862 419 à 148 992. L’effet inverse existe aussi. Une interruption de la sécurité de mai 2030 à avril 2031 modifie la reprise de la production. En mai 2031, le modèle compte 201 entités de contrôle au lieu de 667 et 7 790 tentatives de production au lieu de 12 623. Le résultat net du siècle recule de 1,38 %. L’absence d’un évaluateur cause la même perte de production pendant cette période, tout en maintenant les dépenses de sécurité. Plusieurs chocs distincts entraînent le même arrêt par construction.

Porter le délai de mise en service de cinq à vingt-quatre mois réduit le résultat net de 82,83 %. Sans recherche, la baisse atteint 42,60 %. Une interruption définitive en janvier 2067 entraîne une baisse de 63,08 %. La suppression des frais laisse le résultat principal inchangé puisque le financement de la sécurité est distinct. Sans demande, les dépenses, rétablissement compris, atteignent 38 099 492 $ US sans aucune rentrée de fonds. Ce scénario mesure l’érosion de la dotation.

## 3 · Which policy survived a stronger comparison?

The first contest matched nine policies in six training and five withheld environments. The 100% ceiling on allowable reinvestment minimized the largest net shortfall in training. Two configurations tied in all eleven environments because the engine treats 128 operations and 64 pairs as the same effective transaction capacity. Their zero regret in the five withheld environments applies only to that set. The replay computes each loss as (best net − policy net) divided by the larger of one or the absolute best net. This differs from V3’s within-scenario range normalization.

After seeing this outcome, we combined a 100% ceiling with batches of 128 and compared that **post hoc** candidate with six alternatives. We froze the candidate before running six new environments. The design in [extension.json](extension.json) records both partitions. Of 119 trials, 33 repeated controls match the original contest exactly. The candidate beat the original 85% / 64 reference in 14 environments and tied three. Its maximum fractional regret was 0.0000076742 or less on the eleven reused environments and 0.0000001010 or less on the six fresh ones. In this grid 512 operations with a 100% ceiling achieved the best or tied net everywhere. For the Pareto comparison we maximize net and accepted work while minimizing security expense, unavailable months and traffic. Costs omitted from the model can overturn that ranking.

In FAST, 512 operations add US$62,830,070 over a century, about US$0.00306 per on-chain instruction. A second challenge tested up to 4,096 and improved nominal net again. All seven sizes delivered the same monthly instruction counts. A simple delay test explains why the largest nominal result should not determine adoption.

| Operations per transaction | Gross improvement in net vs 64, US$ | Mean wait across instructions, seconds | First month mean wait, hours | Incremental delay break-even vs 64, US$ per instruction-hour |
| ---: | ---: | ---: | ---: | ---: |
| 64 | 0 | 4.76 | 51.66 | — |
| 128 | 36,827,009 | 9.60 | 101.10 | 1.335 |
| 256 | 52,370,296 | 19.26 | 187.12 | 0.633 |
| 512 | 62,830,070 | 38.56 | 359.15 | 0.326 |
| 4,096 | 69,299,452 | 303.48 | 359.15 | 0.041 |

For a month with N evenly spaced instructions over 720 hours, a group of b flushed on its last arrival accumulates 360 × b × (b − 1) / N instruction-hours of waiting. Sum all complete and partial groups. The delay cost that erases the nominal advantage is the incremental net divided by the extra waiting hours. The test leaves demand unchanged, omits processing time and measures no real network. A service that flushes at a maximum wait could change the ranking. That limit should come from a customer agreement and measured performance.

### Quelle stratégie résiste à une comparaison plus exigeante?

Le premier concours compare neuf politiques dans six contextes d’étalonnage et cinq contextes de validation. Le plafond de réinvestissement de 100 % de l’excédent admissible minimise le pire manque à gagner relatif à l’étalonnage. En validation, des lots de 128 opérations ou de 64 paires obtiennent le même résultat. Le moteur leur attribue la même capacité effective. Le regret mesure l’écart au meilleur résultat net, divisé par la valeur absolue de ce dernier avec un dénominateur minimal de un.

Après examen des résultats, nous avons combiné le plafond de 100 % et des lots de 128 opérations. Cette proposition exploratoire a été fixée avant six nouveaux essais de contexte. Les 119 simulations comprennent 33 comparaisons témoins identiques au premier concours. La proposition dépasse le scénario de référence dans 14 contextes et l’égale dans trois. Les lots de 512 opérations avec un plafond de 100 % atteignent le meilleur résultat net de cette grille dans chacun des 17 contextes, parfois à égalité. L’analyse de Pareto tient également compte du travail accepté, des dépenses de sécurité, des mois d’indisponibilité et du trafic.

Le gain de 62 830 070 $ US sur un siècle représente environ 0,00306 $ US par instruction réglée sur la chaîne. Un essai complémentaire à 4 096 opérations améliore encore le résultat nominal, sans changer le nombre mensuel d’instructions. Ce gain repose sur l’absence de coût d’attente. Pour des arrivées régulières sur 720 heures par mois et un envoi dès l’arrivée de la dernière instruction de chaque lot, le délai moyen passe de 4,76 secondes à 303,48 secondes. Au premier mois, il passe de 51,66 heures à 359,15 heures. À 512 opérations, un coût additionnel d’environ 0,326 $ US par heure d’attente et par instruction suffit à effacer le gain par rapport aux lots de 64. Cette estimation analytique exclut le temps de traitement et la réaction des clients. Il reste à tester un délai maximal d’envoi convenu avec les clients.

## 4 · Evidence and limits / Preuves et limites

- [Frozen V2](https://github.com/MontrealAI/CRYPTOGENESIS/tree/6e234491ef69401b584a3e3d1a137d3a99c3f5ef/research/r318_mixed_lab/economic_capture/fast_takeoff) and the [mixed laboratory snapshot](https://github.com/MontrealAI/CRYPTOGENESIS/tree/773610fd190765da81d03cad25b6ef96e398db68/research/r318_mixed_lab) share the same V2 source and manifest. At inspection, [PR 439](https://github.com/MontrealAI/CRYPTOGENESIS/pull/439) was an open draft. The integrated peer source specifies a separate 39-block TEST journey, five retained or new claims and a protected job. Its statutory and signature checks belong to that distinct experiment. This economic review does not claim to have replayed its private records.
- [Flywheel](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/tree/ee2d08580578eef0b6042d8393e8376df99952f6) emphasizes comparing complete alternatives, validating reuse and revisiting unmet needs. Its [operating study](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/ee2d08580578eef0b6042d8393e8376df99952f6/campaign/omega-economy-v4/OPERATING_RESULT.md) found an overcharged bundle and a conventional solver tie. [Trial 417](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/issues/417) separates delivery from settlement. Neither provides customer calibration. In the new model competitor quotes, acquisition, partnerships, invention and ability to pay are simplified decision rules.
- The unchanged V2 source and six-file snapshot in [pins.json](pins.json) support [verified.json](verified.json). Seven regenerated exports matched their historical hashes, including 5,304 scenario-months and a separate 6,528-row arithmetic check. The independent sensitivity archive’s four listed checksums were verified privately. Its regenerated output was byte-identical. [sensitivity.csv](sensitivity.csv) reproduces the 17 tips and signed milestones from the public model without redistributing the archive. Price and acceptance cuts together turn AGI net negative. Bootstrap checks cover 144 configurations. The separate V3 grid covers 270 comparisons.
- The [IMF October 2026 WEO](https://www.imf.org/external/datamapper/NGDPD%40WEO) displays world GDP at current prices rounded to US$128 trillion for 2026. The reference fixes that rounded figure times one million as exactly US$128 × 10¹⁸ per year. [World Bank via FRED](https://fred.stlouisfed.org/series/NYGDPMKTPCDWLD), updated 29 December 2026, reports 2025 world GDP of US$118,618,878,739,043. This annual alternative is also multiplied by one million. V2 retains the earlier vintage of US$118,350,166,039,396. The US$15 × 10¹⁵ AGI measure is cumulative. Neither reference endows an account.
- [coupling.json](coupling.json) covers 34,800 monthly rows and 24 altered-field refusals. The Python verifier reconstructs monetary debits and credits, commission dates, funded refunds, customer gates, eligibility, exact committee-tail risk for reported sizes, the network capacity boundary and stock-flow arithmetic. It reads declared opportunity, frontier, quality and some policy inputs. It does not independently reimplement every decision, establish real custody or validate market assumptions. Early review found overcommitted signature capacity, double-counting risk from incomplete batch sizing and upgrades during unavailable service. The successor counts every instruction, checks partial blocks and conditions upgrades on verified capacity.
- Each row of [ranges.csv](ranges.csv) partitions the primary synthetic claim IDs into half-open ranges. Accepted on-chain work occupies [a,b), disputed on-chain proposals [b,d), accepted outside work [d,e), and disputed outside proposals [e,f). The next a must equal the previous f. The allocation within a cohort is a canonical convention for homogeneous jobs, not observed individual identity. The chained digest covers date, boundaries, price, quality, fee, verification flag, threshold and block count. [boundary.csv](boundary.csv) clears the final fully funded disputes on 1 January 2127. No extra month of production is counted. The primary refund is US$9,324,098,584 and closing customer funds are US$4,921,376,585,210,143.

Le [registre des sources](pins.json) identifie les versions figées. La demande d’intégration 439 était à l’état d’ébauche lors de la lecture. Ses expériences signées demeurent distinctes. L’étude du laboratoire Flywheel justifie la comparaison des offres complètes et la distinction entre prestation livrée et règlement. Elle ne mesure pas la demande commerciale.

Sept fichiers historiques ont été reproduits à l’octet près. Les 17 trajectoires de sensibilité concordent avec les engagements finaux préservés. Les 144 variantes de financement initial et les 270 comparaisons de politiques sont des essais distincts. Le repère annuel est fixé à un million de fois la valeur arrondie du PIB mondial de 2026 selon le FMI. La variante utilise le PIB de 2025 de la Banque mondiale mis à jour le 29 décembre 2026. La version historique conserve sa propre valeur antérieure.

Le contrôle indépendant de 34 800 observations mensuelles a rejeté les 24 altérations soumises. Le vérificateur recalcule les écritures, la mise en service, les remboursements, les seuils de risque et les limites du réseau. Il utilise certaines données d’entrée du modèle et ne constitue ni une validation commerciale ni une preuve de garde indépendante. La prise en compte des signatures par instruction, des blocs partiels et de l’indisponibilité lors des mises à niveau corrige des défauts de la première version de travail.

Le registre [ranges.csv](ranges.csv) répartit les identifiants synthétiques entre les prestations acceptées sur la chaîne [a,b), les demandes contestées [b,d), les prestations acceptées hors chaîne [d,e) et les demandes contestées hors chaîne [e,f). La borne finale d’un mois ouvre le suivant. L’ordre au sein d’une cohorte est une convention comptable. Le [solde de clôture](boundary.csv) rembourse les derniers montants en litige le 1ᵉʳ janvier 2127, sans prolonger la production. Dans le scénario principal, 9 324 098 584 $ US sont remboursés. Le solde des clients atteint 4 921 376 585 210 143 $ US.

## 5 · Offline reproduction / Reproduction hors ligne

Use Linux, Python 3.12 and Node.js 24 with standard libraries only. Start in this directory. The first two steps execute the original public sources or rebuild the JavaScript data in temporary directories. The final comparisons write to standard output. A zero exit code and silent comparisons indicate agreement.

Sous Linux, utiliser Python 3.12 et Node.js 24 avec leurs bibliothèques standards. Lancer ces commandes dans ce répertoire. Les deux premières étapes utilisent des répertoires temporaires. La fin normale de chaque commande et l’absence d’écart à la comparaison indiquent la concordance.

```sh
python3 -B replay.py
python3 -B rebuild.py
python3 -B check_coupling.py
python3 -B bridge.py | cmp - bridge.csv
node explore.js | cmp - extension.csv
python3 -B check_extension.py
python3 -B wait_cost.py | cmp - wait.csv
```

The optional command `python3 -B replay.py --out NEW_DIRECTORY` writes the full original 13-scenario monthly export, reports, bootstrap and policy outputs. [reference.csv](reference.csv) preserves its 408 FAST rows with LF line endings. The full regenerated historical CSV uses the original line endings for the published digest. All monetary fields labeled cents must be read with arbitrary-precision integers.

L’option `--out` du programme de reproduction conserve tous les résultats dans un nouveau dossier. L’extrait de 408 mois utilise des fins de ligne LF. Le fichier historique intégral conserve les fins de ligne d’origine. Pour les montants en cents, utiliser des entiers de précision arbitraire.
