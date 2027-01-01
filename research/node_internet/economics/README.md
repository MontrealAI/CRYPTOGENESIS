# NODE Ω · What survives the outage? | Que reste-t-il après la panne?

**Research only · Recherche seulement.** No changes to authority, consensus, fees or software in use. Aucun changement aux pouvoirs, au consensus, aux frais ou au logiciel en service.

[Inputs / Données](inputs.json) · [Sources](sources.json) · [Results / Résultats](results.json) · [Model / Modèle](study.py) · [Accounting / Comptabilité](service.py) · [Tests / Essais](test_study.py)

## Reproduce | Reproduire

Run from this folder with Python 3.12 and the standard library. The first two commands work offline. To repeat extraction, place the ten exact upstream files in a separate folder under the short names in [sources.json](sources.json). Each entry identifies the pull request, head commit, path, Git blob ID and SHA-256. Preserve original bytes. The last command verifies and projects those files without executing upstream code.

Dans ce dossier, utilisez Python 3.12 et sa bibliothèque standard. Les deux premières commandes fonctionnent hors ligne. Pour refaire l’extraction, placez les dix fichiers d’origine dans un dossier distinct en utilisant les noms courts du registre. Celui-ci précise le numéro de la demande d’intégration, la révision, le chemin, l’identifiant de l’objet Git et l’empreinte SHA-256. Conservez les octets d’origine. La dernière commande vérifie et extrait les données sans exécuter le code source téléchargé.

```sh
python3 -B -m unittest -v test_study
python3 -B study.py | cmp - results.json
python3 -B extract.py /path/to/inputs | cmp - inputs.json
```

[Native TEST · #439][native] · [COMMITTEE Ω · #448][milestone] · [TOKENOGENESIS Ω · #458][cash] · [CENTURY Ω × FAST TAKEOFF Ω · #455][fast]

## 1 · Count the service once | Compter le service une seule fois

**EN.** The #439 public reports describe two rounds at 77 of 115 seats, 15,083,607 proof bytes and 12 distinct transfers. Later, 38 keyless replicas recovered those same receipts. The 798 HTTP attempts, 266 refused responses and 826,523,370 response bytes are recovery work. They create zero additional transfers. The hosts were under common control. These are historical aggregates. We did not rerun the native campaign or obtain new evidence of independent operators.

In the separate matched loopback tests, incremental reads cut body plus request-target bytes by 61.73–96.32%. Reclaiming unreferenced data immediately cost **84.62% more** when old data returned, from 4,327,582 to 7,989,501 bytes. Keep a bounded copy when reuse warrants it. Recheck scope, freshness and integrity separately. These counts exclude other wire costs. Field prices, memory pressure and total cost remain unknown.

**FR.** Les relevés publics du nº 439 portent sur deux tours à 77 voix sur 115, avec 15 083 607 octets de preuves et 12 virements distincts. Plus tard, 38 répliques sans clé ont retrouvé les mêmes reçus. Les 798 tentatives HTTP, les 266 réponses refusées et les 826 523 370 octets reçus relèvent de la reprise. Aucun virement ne s’y ajoute. Les essais relevaient d’une même administration. Nous avons repris les données historiques sans relancer l’essai natif. L’indépendance des exploitants reste à établir.

Dans des essais appariés distincts sur un même hôte, la lecture progressive réduit de 61,73 à 96,32 % le volume des corps de réponse et des cibles de requête. Lorsque les anciens contenus reviennent, les évincer dès qu’ils ne sont plus référencés coûte **84,62 % de plus**, soit 7 989 501 octets au lieu de 4 327 582. Prévoyez un cache limité si la réutilisation le justifie. Vérifiez séparément la portée, l’actualité et l’intégrité. Le trafic hors de ce périmètre, les prix réels, la pression sur la mémoire et le coût complet demeurent inconnus.

## 2 · When to dispatch | Quand former un lot

**EN.** Reuse the 24 eight-period order traces of #458’s deposit case, each in its own queue. Map one attempt to one eligible envelope. This is a new scheduling model. An attempt carries no presumption of payment or finality. One slot per queue per tick can take the oldest nine ready envelopes, a size sensitivity from the #439 workload. Force dispatch after one tick of waiting when a slot is available. Drain the backlog. Score = 8 × batches + sum of waiting ticks, in hypothetical units.

**FR.** On reprend les commandes des 24 marchés sur huit périodes du scénario avec dépôt du nº 458. Chaque marché conserve sa propre file. Une tentative représente une enveloppe admissible dans ce nouveau modèle d’ordonnancement. Elle ne prouve ni paiement ni règlement définitif. À chaque période, chaque file peut traiter les neuf plus anciennes enveloppes prêtes, selon la taille observée au nº 439. Après une période d’attente, le premier créneau disponible est obligatoire. On vide les files jusqu’au bout. Le coût fictif vaut huit fois le nombre de lots, plus l’attente cumulée.

| 800 modeled requests / 800 demandes simulées | Batches / Lots | Wait / Attente | Over one tick / Plus d’une période | Score |
|---|---:|---:|---:|---:|
| Immediate / Dès l’arrivée | 109 | 344 | 74 | 1 216 |
| Deadline / À l’échéance | 106 | 1 046 | 171 | 1 894 |
| Full or due / Lot complet ou échéance | 109 | 355 | 74 | 1 227 |
| Adaptive / Adaptatif | 109 | 348 | 74 | 1 220 |
| Offline minimum / Minimum avec prévision parfaite | 109 | 344 | 74 | 1 216 |

**EN.** The adaptive rule waits only when a repeat of the fresh burst fits and waiting costs less than a batch. Dynamic programming compares dispatch and lawful waiting with all future arrivals known under the same FIFO and full-available-batch restriction. Immediate dispatch ties that bound here. With five sparse arrivals it scores 40 versus 27 adaptive and 26 offline. Doubling the main load and losing ticks 3 and 4 raises immediate p95 delay from 3 to 12. A proposer could distort arrival order or hide demand. Independent ingress receipts are required to evaluate fairness. FIFO alone cannot establish it.

**FR.** La règle adaptative attend seulement si une seconde arrivée de même taille tient dans le lot et si le coût de l’attente reste inférieur à celui du lot. Le calcul par programmation dynamique connaît toutes les arrivées futures. Il compare les choix permis en respectant l’ordre d’arrivée et en prenant toujours le maximum disponible. Ici, l’envoi immédiat atteint le minimum. Pour cinq demandes espacées, il coûte 40 unités, contre 27 en mode adaptatif et 26 avec prévision parfaite. En doublant la charge principale et en supprimant les créneaux 3 et 4, le 95ᵉ centile de l’attente passe de 3 à 12 périodes en mode immédiat. Un proposant pourrait masquer une demande ou en modifier l’ordre. Pour évaluer l’équité, il faut aussi des accusés de réception indépendants à l’entrée.

## 3 · Rotation and dependencies | Rotation et dépendances

Probability of at least one missed quorum in 360 daily trials with 12 independent 30-day draws. Probabilité de manquer au moins un quorum en 360 essais quotidiens avec 12 tirages indépendants de 30 jours.

| Seats / Sièges | q | 5% shared / 5 % en commun | 35% shared / 35 % en commun | 5% + one defection / 5 % et une défection |
|---:|---:|---:|---:|---:|
| 20 | 14 | 44.8825% | 96.6732% | 82.2320% |
| 49 | 33 | 0.7671% | 95.9899% | 2.1754% |
| 115 | 77 | 0.000922% | 97.0658% | 0.002227% |

**EN.** Independent voting tickets with replacement, 10% controlled and withholding. Separate sensitivities double that weight or add one defection per term. Each remaining seat independently relies on one shared provider with probability 5% or 35%. Both assignments stay fixed within the term. Each day the provider fails with probability 1%, and each remaining seat independently fails with probability 2%. For each composition, integrate the binomial tail for fewer than q replies across the two provider states. Raise daily survival to the term length **before** averaging over compositions, then compound across terms.

At 20 seats with 5% shared exposure, a fixed roster and daily redraws both average 2.289 missed days. Given any miss, they average 15.21 and 2.54 missed days respectively. Daily redraws also require 7,200 seat assignments instead of 20. The other risk measure counts draws with at least 2q − n effectively compromised seats, where guaranteed honest intersection on one parent disappears. It gives no fork probability. Redraws presume a valid handoff. A halt grants no authority to replace members. Check beneficial control and common suppliers before counting distinct addresses as independent.

**FR.** Tirage avec remise selon le poids des voix, dont 10 % sous un contrôle qui refuse de voter. Deux variantes distinctes doublent ce poids ou ajoutent une défection par mandat. Chaque autre siège dépend du même fournisseur avec une probabilité de 5 % ou de 35 %, indépendamment des autres. Le contrôle et les dépendances restent fixes durant le mandat. Chaque jour, le fournisseur tombe en panne avec une probabilité de 1 %. Les autres sièges ont chacun un risque de panne indépendant de 2 %. Pour chaque composition, on calcule la probabilité binomiale d’obtenir moins de q réponses selon la disponibilité du fournisseur. On élève la probabilité quotidienne de succès à la durée du mandat **avant** de faire la moyenne des compositions, puis on combine les mandats.

À 20 sièges avec une exposition de 5 %, le comité fixe et le tirage quotidien donnent tous deux 2,289 jours sans quorum en moyenne. Parmi les périodes de 360 jours touchées, les moyennes respectives sont de 15,21 et de 2,54 jours. Le tirage quotidien exige 7 200 attributions de sièges au lieu de 20. L’autre indicateur mesure le risque d’atteindre 2q − n sièges compromis. La présence d’une voix honnête dans l’intersection de deux quorums sur un même parent cesse alors d’être garantie. On ne peut en déduire la probabilité d’une divergence. Toute rotation suppose une relève valide. Un arrêt ne confère aucun pouvoir de remplacement. Vérifiez le contrôle effectif et les fournisseurs communs avant de conclure à l’indépendance.

## 4 · Fund the last duty | Financer le dernier engagement

**EN.** #458’s flat tariff pays 732 orders with 924 units of principal lost across loss accounts. The deposit variant pays 634 with zero such loss and 5,168 held as recovery deposits. Demand responds to terms. These are distinct modeled outcomes. In our separate 70-unit example, three copy requests each reserve 10 for delivery, 3 for appeal and 7 for restoration. The fourth request is underfunded. Two independent deliveries earn 20. One unresolved fee, both reserve categories and 10 free units remain intact. Silence never releases a claim. The model takes a preapproved scope, validated retrieval, unique challenge and independently established control labels as inputs. It cannot establish independence, continued availability or liability. No payout mechanism exists here.

**FR.** Au nº 458, le tarif uniforme rémunère 732 commandes. Les pertes de capital des comptes déficitaires totalisent 924 unités. La formule avec dépôt rémunère 634 commandes sans perte de ce capital et immobilise 5 168 unités pour la reprise. La demande varie selon les conditions. Dans notre exemple distinct de 70 unités, chacune des trois copies commandées réserve 10 unités pour la livraison, 3 pour le recours et 7 pour la restauration. La quatrième demande manque de fonds. Deux livraisons indépendantes donnent droit à 20 unités fictives. Une réclamation reste en suspens, les deux réserves sont intactes et 10 unités restent libres. Le silence n’éteint aucun droit. Le modèle suppose un mandat approuvé, une récupération validée, une épreuve unique et des liens de contrôle établis séparément. Il ne peut prouver ni indépendance, ni disponibilité continue, ni responsabilité. Aucun versement n’est possible.

**FAST TAKEOFF Ω.** #455’s CENTURY continuation through 3026 allows 4,096 instructions per H5 block. If all 144,399,055,575 instructions occupied the same space as the #439 sample, even perfect packing at nine would require **16,044,339,509** blocks against 35,257,003 modeled. This is a size sensitivity across workloads. The first century is already included. The separate physical MILLENNIUM continuation is outside this calculation. All four paths have enough modeled closing-sale cash to cover the remaining quote if fully available. Restrict availability to 1% and H6 falls short by **3,450,685,564,420 simulated US dollars**. F2 has sufficient cash but no verified service for its last 30 months.

Dans le prolongement de CENTURY jusqu’en 3026 au nº 455, H5 permet 4 096 instructions par bloc. Si les 144 399 055 575 instructions occupaient chacune le même espace que dans l’essai du nº 439, même un regroupement parfait à neuf exigerait **16 044 339 509** blocs, contre 35 257 003 dans le modèle. Cette comparaison de taille inclut déjà le premier siècle et exclut le prolongement physique distinct de MILLENNIUM. Dans les quatre scénarios, les liquidités à la dernière vente couvriraient le devis restant si elles étaient entièrement disponibles. Avec seulement 1 % de disponible, il manquerait **3 450 685 564 420 $ US simulés** à H6. Dans F2, les liquidités suffisent, mais les 30 derniers mois restent sans service vérifié.

[native]: https://github.com/MontrealAI/CRYPTOGENESIS/tree/5f2fa090f843f019d67d534a357a99aea3128891/research/r318_mixed_lab/scale115
[milestone]: https://github.com/MontrealAI/CRYPTOGENESIS/blob/93060ce494feffdbee09e5c40ad9ec0b8b410d6b/scripts/committee_milestone.py
[cash]: https://github.com/MontrealAI/CRYPTOGENESIS/tree/ed5b53cc465a068c7e140b0d266c65024683f859/research/tokenogenesis_omega/qualification03
[fast]: https://github.com/MontrealAI/CRYPTOGENESIS/tree/1b2aa4ce0dc525e5ba682e8572c3769ed50ba0cd/research/millennium_fast/v1/frontier
