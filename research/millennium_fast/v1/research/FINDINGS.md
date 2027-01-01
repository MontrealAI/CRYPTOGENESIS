# What would change the result? · Qu’est-ce qui changerait le résultat?

[Model / Modèle](METHODS.md) · [Alternatives](data/challenge.csv) · [Interventions](data/interventions.csv) · [Capital](data/capital.csv)

## A thousand years can reverse a design choice

Every comparison here preserves the unmodified FAST first century. Changes begin in January 2127. Each design is run through December 3026. Results are conditional on the model’s cost structure, consent, available buyers and physical assumptions. Dollar amounts are simulated US dollars.

| Change after 2126 / Changement après 2126 | Δ net USD | Δ accepted / acceptés |
| --- | ---: | ---: |
| No investment / Aucun investissement | −2,519,214,320,989,613 | −398,338,951,973 |
| No research / Aucune recherche | −1,528,595,775,498,726 | −89,560,365,798 |
| No orbital modules / Aucun module en orbite | −113,150,010,841,377 | −747,258,228 |
| No archive repair / Archives non rétablies | −1,925,631,791,800,420 | −334,412,339,300 |
| Reduce grid to 45% / Réseau électrique à 45 % | −2,571,525,830,882,666 | −403,721,938,027 |
| No new buyer funding / Aucun nouvel achat financé | −2,624,059,235,444,637 | −408,350,421,666 |
| No specified shocks / Sans les chocs prévus | +18,694,849,247,579 | +1,607,605,810 |
| One instruction / Une instruction | +1,997,150,559,065 | +1,180,130,306 |

These are paired differences, never additive. Loss of research also delays efficiency gains and removes the path to new solar modules. Withdrawal of archive restoration stops production after December 2286 and strands US$64,395,779,725 of already paid work. A common failure that overwhelms the assumed committee budget stops all post-century sales. With no customers across the entire millennium, readiness and two modeled repairs consume US$407,704,760. These results depend on finite budgets, real costs inside the scenario and no automatic replenishment.

### The speed–security tradeoff

[First comparison](data/tournament.csv) covers eight designs crossed with three training worlds and three held-out worlds. [Parameters](data/tournament.json) specify every change. The objective minimizes the largest difference in cumulative net against the best design in each world. Each frontier maximizes net, acceptance and verified months and minimizes readiness spending, requiring at least one strict improvement for domination. A low-spending design can sit on this frontier even if it often refuses service. The frontier is descriptive.

The adaptive choice uses 512 instructions per transaction if waiting costs zero, otherwise 64, keeping the 85% reinvestment rule. The waiting surcharge is an explicit stress assumption in dollars per attempted outcome for each extra group of 64 beyond the first. No measured network delay is inferred. The adaptive rule initially ties the best net in all six worlds. That claim fails in the enlarged design set.

The single-instruction intervention beats the 64-instruction reference on the primary path. The first-century cash register and obligations are identical. From 2127, capacity pressure changes the timing of admissions, procurement, trust and future demand. Over the entire run, collections **fall** by US$3,797,207,086,391. Operating outlays fall by US$6,016,343,933,321 and investment rises by US$221,986,287,865. The resulting net gain comes with 210,287,062 rejected proposals compared with 89,374, plus US$452,375,848,806 of security spending compared with US$111,136,256,653. It cannot establish that single instructions are operationally preferable.

[Reopening the comparison](data/reopened.csv) adds batches of 1, 2, 8, 16 and 32. On the six now-reused worlds, batches of two have the smallest worst shortfall of US$1,568,133,453,977 without winning any world. In [three new worlds](data/challenge.json), adaptive ties for best each time. Batches of eight minimize the largest shortfall across all nine after the fact, US$2,355,551,868,677. This is a finite, exploratory result. The retained FAST reference remains unchanged. No policy is certified for deployment.

## Quand mille ans changent le choix de conception

Toutes les comparaisons conservent à l’identique le premier siècle du scénario FAST. Les changements commencent en janvier 2127 et chaque essai se poursuit jusqu’en décembre 3026. Les résultats dépendent des coûts, des consentements, de la clientèle potentielle et des ressources physiques supposés. Les montants du tableau sont exprimés en dollars américains simulés.

Les écarts du tableau sont mesurés séparément. On ne peut pas les additionner. L’arrêt de la recherche empêche aussi l’amélioration de l’efficacité et ferme l’accès aux nouvelles installations solaires. L’absence de rétablissement des archives met fin à la production après décembre 2286 et immobilise 64 395 779 725 $ US de travaux déjà payés. Une panne commune qui dépasse la tolérance du comité supprime toutes les ventes après le premier siècle. Même sans clientèle pendant tout le millénaire, la disponibilité du service et deux réparations coûtent 407 704 760 $ US. Les budgets sont finis, les coûts sont déduits et les réserves ne se reconstituent pas automatiquement.

### Débit et sécurité

La [première comparaison](data/tournament.csv) croise huit stratégies avec trois situations de conception et trois situations réservées à la validation. Le [fichier de paramètres](data/tournament.json) précise les écarts. L’objectif est de minimiser le plus grand manque à gagner par rapport au meilleur résultat net de chaque situation. Le front de Pareto privilégie le résultat net, les acceptations et les mois vérifiés tout en réduisant les dépenses de disponibilité. La domination exige une amélioration stricte sur au moins une dimension, sans recul sur les autres. Une solution souvent indisponible peut figurer sur ce front si elle coûte très peu. La comparaison reste descriptive.

La règle adaptative regroupe 512 instructions par transaction quand l’attente est gratuite et 64 dans le cas contraire. Elle conserve le plafond de réinvestissement de 85 %. Le coût hypothétique de l’attente s’applique à chaque tentative pour chaque groupe de 64 au-delà du premier. Aucun délai réel du réseau n’est déduit de ce calcul. La règle adaptative égale d’abord le meilleur résultat net dans les six situations. L’élargissement de l’ensemble des stratégies change cette conclusion.

Le règlement individuel dépasse la référence de 64 instructions dans le scénario principal. Les liquidités et obligations du premier siècle sont identiques. Dès 2127, la limite de capacité modifie le calendrier des admissions, les achats, la confiance et la demande future. Sur le millénaire entier, les encaissements **diminuent** de 3 797 207 086 391 $ US. Les dépenses d’exploitation diminuent de 6 016 343 933 321 $ US et les investissements augmentent de 221 986 287 865 $ US. Le gain net s’accompagne de 210 287 062 offres refusées contre 89 374 et de 452 375 848 806 $ US de dépenses de sécurité contre 111 136 256 653 $ US. Cet écart ne suffit pas à privilégier le règlement individuel en exploitation.

La [comparaison élargie](data/reopened.csv) ajoute des lots de 1, 2, 8, 16 et 32 instructions. Dans les six situations réutilisées, les lots de deux limitent le manque à gagner maximal à 1 568 133 453 977 $ US sans gagner une seule fois. Dans [trois situations inédites](data/challenge.json), la règle adaptative égale chaque fois le meilleur résultat. Après coup, sur les neuf situations réunies, les lots de huit limitent le manque à gagner maximal à 2 355 551 868 677 $ US. La portée de cette comparaison exploratoire est finie. La trajectoire FAST demeure inchangée. Aucune stratégie n’est autorisée pour la mise en exploitation.

## A portfolio can pass when its next plant fails

[Successor source](../audit/successor/capital/policy.py) · [Integrated experiment](capital.js) · [Independent replay](capital_check.py) · [Decision records](../Archive.md#capital-evidence)

The recent TOKENOGENESIS capital rules evaluate a single ten-slot plant using current or trailing resource and margin assumptions. A [diagnostic on the original FAST path](../audit/successor-check.json) found that only 338 of 4,256 months with plant purchases also clear the trailing test for an isolated plant. That observation alone does not tell us what would have happened under those rules.

We therefore reran the full cash, investment and service trajectory. The proposed plant count uses current demand minus existing and pending capacity. Before the portfolio decision, the alternative first screens marginal ten-slot units using the observed information available at that month. Each additional unit consumes US$150,000 of available cash and earnings, one staff slot, one 20 kg material lot, and ten units of unmet capacity. A single site is reused in sequence. Each plan must repay its cost within the lesser of 60 months and remaining operating life after installation. The trailing rule uses the least of today’s and the two preceding months’ energy, computing capacity, orders and margin. Original installation, bid and budget screens can subsequently reduce purchases. The alternative changes the operating path from then on.

All six alternative decision streams reconcile with the original Python function over 64,800 months. Marginal eligibility is nonincreasing. The verifier tests the first and last accepted candidates and the first refused candidate when present. For all three tested worlds, the original bundled plan has higher cumulative modeled net.

| Environment / Contexte | Δ payback USD | Δ trailing USD |
| --- | ---: | ---: |
| FAST | −9,383,333,097,764 | −12,415,298,731,252 |
| Rationed resources / Ressources rationnées | −6,023,936,109,809 | −7,970,460,945,546 |
| Longer construction and softer prices / Délais accrus et prix réduits | −17,900,388,871 | −18,394,643,644 |

A screen for independent expansions can reject valuable replacement or complementary equipment. A pooled plan can also hide unprofitable units. Neither the comparisons nor the simulated acceptance records prove actual external impact. The published rules concern prospective research, without creating rights or granting spending authority.

## Un portefeuille rentable peut comprendre une installation refusée

Les règles de TOKENOGENESIS évaluent une installation de dix unités de capacité à partir des ressources et des marges courantes ou récentes. Dans la simulation FAST d’origine, le [contrôle distinct](../audit/successor-check.json) constate que seuls 338 des 4 256 mois d’achat satisfont aussi au critère rétrospectif pour une installation isolée. Ce diagnostic ne permet pas à lui seul de prévoir les résultats de l’application de la règle.

Nous avons donc recalculé toute la trajectoire des liquidités, des investissements et des services. La quantité proposée dépend de la demande et de la capacité existante ou commandée. Avant la décision sur le portefeuille, le nouveau critère évalue chaque installation de dix unités à partir des renseignements alors disponibles. Chaque installation mobilise 150 000 $ US de liquidités et de gains disponibles, une place de travail, un lot de 20 kg de matières et dix unités de demande non satisfaite. Le même site est réutilisé en séquence. L’investissement doit être rentabilisé en soixante mois au plus, dans la limite de la durée d’exploitation restante après installation. La règle rétrospective retient, pour l’énergie, le calcul, les commandes et la marge, le minimum du mois courant et des deux mois précédents. Les contrôles initiaux sur les installations, les devis et le budget peuvent ensuite réduire les achats. Les décisions influent sur toute la trajectoire ultérieure.

Les six séries de décisions concordent avec la fonction Python originale sur 64 800 mois. À mesure que le nombre d’installations augmente, l’admissibilité ne peut que diminuer. Le vérificateur contrôle les première et dernière demandes admises et la première demande refusée, lorsqu’elles existent. Dans chacun des trois contextes étudiés, la décision groupée d’origine produit le résultat net cumulé le plus élevé.

Un critère conçu pour les ajouts autonomes peut écarter du matériel de remplacement ou des équipements complémentaires utiles. À l’inverse, un examen global peut masquer des unités déficitaires. Ni ces comparaisons ni les acceptations simulées ne prouvent un avantage économique externe réel. Ces règles prospectives ne confèrent aucun droit ni pouvoir de dépenser.
