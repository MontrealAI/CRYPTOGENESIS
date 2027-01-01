# CENTURY Ω × FAST TAKEOFF Ω

**Strategic audit · Audit stratégique**  
[English](#en) · [Français](#fr) · [Reproduction](#replay)

<a id="en"></a>
## 01   A committee can be too small, even with a million candidates

**Computational verdict — PASS for the stated finite tests.** The cheapest admissible committee at one million modeled controllers has 115 seats and requires 77 signatures. A fixed ceiling of 49 breaches the assumed exposure budget. The finding reverses if the population has fewer independent controllers or if the assumed bad set changes. No operational qualification follows. All 163 dispositions remain HOLD.

Only [policy.js](policy.js) enters the monthly simulation. The contract games below are separate tests of strategic objections. Their prices, incentives, enforcement assumptions and illustrative safeguards do not alter the simulation, existing rights or R3.18.

### Selection and its limits

One candidate per independently controlled group. Freeze eligibility before a fresh, unpredictable, unbiased monthly draw without replacement. The model prices **the distribution of this draw**. It conducts no native election, proves no entropy source and authenticates no real controller. Month t uses the previous controller stock. Service changes next month's pool. Once selected, more seats cost more in readiness and verification. The threshold for n seats is q = floor(2n/3) + 1.

Two conflicting quorums would overlap in at least 2q − n seats. Blocking requires n − q + 1 unavailable seats. At this threshold the former number is at least the latter. All malicious seats count as potentially unavailable. A sample exposed to the former condition is therefore also exposed to the latter. **Count their union once.** Exposure means loss of a sufficient guarantee. It does not predict misconduct.

For N controllers, the bad set B contains max(1, floor(N/10)) potentially malicious plus floor(N/50) other unavailable controllers. Stress 1 adds floor(N/20) controllers in one jointly disrupted domain and a residual systemic probability s of 10⁻¹⁰ per month. Normal s is zero. Stress 2 uses 10⁻⁶, exceeding the horizon budget by itself. These are stress inputs. The small-pool assumption of exactly one possible malicious controller at founding is especially strong.

Let X follow the hypergeometric distribution with population N, bad count B and sample n. With b additional adaptive corruptions and g candidate draws available for strategic choice, the reported bound is

    min(1, draws × [s + g × Pr(X ≥ n − q + 1 − b)]).

In the reader, b = 0, g = 1, draws = 1,200 and the allowed upper bound is 10⁻⁶. This union bound needs no independence across months, provided each conditional exposure is bounded as assumed. The CSV risk column gives the bound for repeating that month's conditions over the full century. A value of 1 with zero seats encodes refusal. Sum risk divided by 1,200 over operating months for the realized path bound. Zero can occur by construction in small pools. It gives no guarantee against unmodeled shocks.

**Optimality proof.** For n = 3a + 1, the next two committee sizes have the same blocking threshold a + 1. Taking longer prefixes of the same uniform permutation can only increase the bad count. Neither longer prefix can beat the first on positive seat cost at the same exposure constraint. Test 4, 7, 10 and onward until feasible. This proves minimality within the native threshold family for costs strictly increasing in n. It establishes neither the risk tolerance nor the spot price of honest participation. The independent integer audit also checks every intervening size in its reference search. Exhaustive comparison for n from 4 through 512 confirms q maximizes the smaller of the two exposure thresholds, allowing ties.

| At 1,000,000 controllers | Smallest admissible n | Bound if 115 retained |
|---|---:|---:|
| Monthly, base case | 115 | 9.04 × 10⁻⁷ |
| Daily, 36,525 draws | 136 | 2.75 × 10⁻⁵ |
| 100 candidate seeds | 145 | 9.04 × 10⁻⁵ |
| One additional corruption | 124 | 3.40 × 10⁻⁶ |
| Correlated disruption | 232 | 0.01012 |
| Severe systemic shock | None | 0.01132 |

Fixed 49 has a 0.03789 upper bound in the base case. A power-of-two menu first qualifies at 128. The 115-seat point needs about 2.10 MB for the certificate alone if 81,724 bytes for three signatures scale linearly. This estimate exceeds 2,097,152 bytes. The earlier research distinguished the managed roster of 13, the 49-peer TEST profile and the 128-entry proof component. Larger committees require qualified transport and handoff. The simulation assumes those services can be commissioned.

At 115 seats, 39 distinct single-seat controllers must withhold to block. If four hidden controllers have 16, 12, 9 and 8 seats, the four together suffice. With a unit price per controller and an eight-unit benefit, the optimal incremental gain rises from zero to four. The cheapest set follows by sorting occupancies. One actor with 120,000 of a million identities reaches the 39-seat exposure with probability 7.53 × 10⁻¹⁰ per uniform identity draw. One authenticated seat per controller excludes that particular avenue. Labels alone establish nothing about actual control.

### A finite service contract

Each buyer can decline for zero or use a comparable competitor. Human, automated and enterprise budgets are 70, 64 and 81. Competitor quotes are 72, 66 and 82. The tested contract must be affordable and strictly cheaper. Each role can decline before commitment. An inventor earns 26 at effort cost 10, a resource provider 14 at cost 4 and each primary evaluator 4 at cost 2. Validator and witness service each earns m at costs 2 and 1. Capital and escrow services charge 2 and 1. All values are abstract units. A prepaid service covers an independent recheck with probability x/4 at actuarial cost 2x. No contingent cash is drawn from the buyer later.

For r = 1–3 evaluators, x = 0–4, m = 3–10 and fee f = 0–3, minimize the quote 40 + 4r + 2x + 2m + 3 + f, retaining at least one willing buyer and no profitable listed deviation. Opportunity costs beyond those listed are zero. Effort is private. Coalitions observe the contract and environment before acting, share side payments and maximize expected incremental payoff. Every active subset up to size k chooses the listed deviations against honest outsiders.

- I and R omit work. V skips the check and certifies. Any honest evaluator catches omitted work. Otherwise detection probability is d × x/4. Joint gain equals saved effort less detection probability times the deviating suppliers' and evaluators' unearned receipts.
- D withholds or selectively delays service and W conceals an omission. They save effort and receive outside inducements b and b − 1. Each loses the prospective service payment plus discounted continuation rent c with probability d. The external inducement budget is at most 2b − 1. No accrued entitlement is seized.
- A diverts a slot, gaining v less f. A single diversion is available. Gains add across these channels. The finite test omits unlimited identities, intertemporal manipulation, adverse selection, litigation, retaliation and unmodeled bribes.

Training tuples (d%, b, v, k, c) are (100,1,0,2,0), (90,2,1,3,0) and (75,3,2,3,0). Of 480 designs and 76,320 subset tests, 39 designs avoid positive gains and 18 require strictly negative gains for every deviation. The least costly weak solution uses (r,x,m,f) = (1,3,7,2) at 69. Human and enterprise buyers participate. A slot diversion ties at zero. A fee of 3 removes the tie and raises the quote to 70. These are finite comparisons. An honest profile need not be the unique equilibrium.

[Holdout](holdout.csv) crosses d% ∈ {40,65,85,95}, b ∈ {1,4,7}, v ∈ {0,1,3}, k ∈ {1,3,5}, c ∈ {0,1}. The last term represents a two-unit prospective rent discounted at 0 or ½. The chosen contract holds in **42 of 216** cells. Some design works in 135. Maximum excess price over the cell optimum when the chosen design holds is 10. At (40,7,3,5,0), I + V1 + D + W + A gain 14.4 jointly. A second algorithm combines provider counts and the best remaining outside gains. It agrees with every training subset maximum and every held-out maximum of the chosen contract. These are synthetic tests with no claim of empirical prediction.

### What the counterexamples change

The [score file](scores.json) also records three small games. Four circular claims paying 4 per new receipt at fee 2 generate 8 despite no outside purchase. Deduplication blocks repeated claims on one receipt while new circular receipts still profit. Conditioning rewards on proven external work removes that payoff only if the evidence is reliable. A revocable sponsor extracts up to 11 from a 12-unit residual after the buyer sinks 6. The buyer anticipates loss and abstains. A protected advance costing 1 leaves 5 if independent review succeeds. Finally, an unnecessary routine gate costs the officeholder 1 and delays work by 2. A hypothetical two-unit payment per intervention makes both a Founder and a Governor gate privately attractive while joint social value falls from 10 to 4. No such reward or extra vote is proposed. Required safeguards remain outside this comparison.

[PR 449](https://github.com/MontrealAI/CRYPTOGENESIS/tree/ad3d11c4138182a0e8a56f9d31ce876d1a53f449/research/tokenogenesis_omega) remains a separate research input. The replayed sealed allocation found no gain in 3,840 unilateral reports but profitable deviations for 68 of 552 pairs. The published funded-choice tables report 428 prospective orders versus 352 fixed, with only two of 384 markets sustaining all periods from fees. This audit checks the tables and cohort sums. It does not regenerate those markets. In the century model, cash pays for readiness separately from SOV fees. Holding collections fixed, removing fees can leave operating cash unchanged. In the zero-demand run, cash still falls by US$38,099,492. A finite reserve with no inflow cannot sustain a positive recurring cost indefinitely.

[PR 439](https://github.com/MontrealAI/CRYPTOGENESIS/tree/773610fd190765da81d03cad25b6ef96e398db68/research/r318_mixed_lab) preserves distinct local trials. The earlier four-process v2 retry observation failed. The v3 summary reconciles 1,739 requests, 4,855,371 response-body bytes and two recoveries on unchanged snapshots. Separately, 33 local Stores at H66 and 16 at H65 reached one H66 tip. These are published historical measurements under common administration. The checks here authenticate reports and recompute aggregates. They do not replay original signatures or establish independent custody.

<a id="fr"></a>
## 02   Un million de candidatures ne suffit pas à assurer la sécurité

**Verdict de calcul — réussite dans les limites des essais définis.** Avec un million de groupes de contrôle présumés indépendants, le comité admissible le moins coûteux compte 115 sièges. Il faut 77 signatures. La limite fixe de 49 sièges dépasse le seuil d’exposition retenu. Un autre profil de contrôle ou de défaillance peut changer ce résultat. Les 163 cas opérationnels demeurent en attente (HOLD).

Seul [policy.js](policy.js) agit sur la simulation mensuelle. Les jeux contractuels qui suivent examinent des objections stratégiques à part. Leurs prix, leurs incitations et leurs garanties hypothétiques ne modifient ni les droits acquis ni la version R3.18.

### Sélection et portée du calcul

On suppose un candidat par groupe de contrôle indépendant. L’admissibilité est arrêtée avant chaque tirage mensuel uniforme, imprévisible et sans remise. On calcule la distribution des résultats possibles. Aucune élection native n’a lieu ici. La qualité de l’aléa et l’indépendance réelle des exploitants restent à démontrer. Le volume de travail influe sur le bassin du mois suivant. Chaque siège supplémentaire augmente le coût de disponibilité et de vérification.

Pour n sièges, le seuil q est la partie entière de 2n/3 plus 1. Deux quorums incompatibles auraient au moins 2q − n sièges en commun. L’indisponibilité de n − q + 1 sièges suffit à bloquer une décision. Le premier seuil est au moins aussi élevé que le second. Comme tout acteur malveillant pourrait s’abstenir, le premier événement est inclus dans le second. On les compte donc une seule fois. Une exposition correspond à la perte d’une garantie suffisante. Elle ne prédit pas un incident.

Sur N groupes, on suppose au plus max(1, ⌊N/10⌋) groupes malveillants et ⌊N/50⌋ autres groupes indisponibles. Le scénario corrélé ajoute ⌊N/20⌋ groupes tributaires d’une même infrastructure en panne et un risque résiduel s de 10⁻¹⁰ par mois. Le scénario de base fixe s à zéro. Dans le scénario grave, s atteint 10⁻⁶ par mois, ce qui suffit à dépasser le plafond séculaire. L’hypothèse d’un seul acteur malveillant possible à la fondation est particulièrement exigeante.

Le nombre X de groupes à risque parmi les n sièges suit une loi hypergéométrique. Avec b compromissions supplémentaires et g tirages parmi lesquels un acteur peut choisir, la borne retenue est le minimum de 1 et du nombre de tirages mensuels multiplié par s + g × Pr(X ≥ n − q + 1 − b). Le lecteur fixe b à zéro et g à un pour 1 200 mois et une borne séculaire de 10⁻⁶. Il suffit que la borne conditionnelle tienne à chaque étape. Les mois peuvent être corrélés. Dans les fichiers CSV, risk représente la borne si les conditions du mois se répétaient pendant un siècle. Une valeur de 1 avec zéro siège signale un refus. Pour le parcours observé, on additionne risk/1 200 pour les seuls mois de service. Une borne nulle demeure conditionnelle aux hypothèses.

**Preuve de minimalité.** Pour n = 3a + 1, le seuil de blocage reste a + 1 aux deux tailles suivantes. Prolonger le même tirage ne peut réduire le nombre de sièges à risque. Si le coût croît strictement avec la taille, il suffit d’examiner 4, 7, 10 sièges et ainsi de suite, jusqu’au premier résultat admissible. L’audit indépendant vérifie aussi les tailles intermédiaires dans sa recherche de référence. Pour chaque taille de 4 à 512, le seuil natif maximise le plus petit des deux seuils d’exposition, avec égalités possibles.

| Un million de groupes | Taille minimale | Borne avec 115 sièges |
|---|---:|---:|
| Tirages mensuels de base | 115 | 9,04 × 10⁻⁷ |
| 36 525 tirages quotidiens | 136 | 2,75 × 10⁻⁵ |
| Choix entre 100 valeurs d’amorçage | 145 | 9,04 × 10⁻⁵ |
| Une compromission de plus | 124 | 3,40 × 10⁻⁶ |
| Panne corrélée | 232 | 0,01012 |
| Choc systémique grave | Aucune | 0,01132 |

La borne atteint 0,03789 avec 49 sièges. Une grille de puissances de deux exige 128 sièges. Si l’on extrapole les 81 724 octets constatés pour trois signatures, le seul certificat à 77 signatures dépasserait les 2 097 152 octets. Les travaux antérieurs distinguent le registre administré de 13 sièges, le profil TEST de 49 pairs et le composant de preuve à 128 entrées. La capacité de transporter et de transmettre l’autorité à plus grande échelle demeure hypothétique.

Sur 115 sièges indépendants, 39 abstentions suffisent à bloquer la décision. Quatre groupes cachés disposant de 16, 12, 9 et 8 sièges y parviennent ensemble. À raison d’une unité par groupe pour un avantage de huit unités, le meilleur gain passe de zéro à quatre. On obtient le minimum en classant les groupes par taille décroissante. Avec 120 000 identités sur un million, un même acteur atteint 39 sièges avec une probabilité de 7,53 × 10⁻¹⁰ par tirage uniforme des identités. La limite d’un siège par groupe ferme cette voie si le contrôle est authentifié. Une simple étiquette ne le prouve pas.

### Un contrat de service à stratégies finies

Chaque client peut s’abstenir sans frais. Les budgets de la personne, de l’agent autonome et de l’entreprise sont de 70, 64 et 81 unités. Un concurrent propose un service comparable à 72, 66 et 82 unités. Le contrat testé doit respecter le budget et coûter strictement moins cher. Avant de s’engager, chacun peut refuser. L’inventeur reçoit 26 pour un effort de 10, le fournisseur de ressources 14 pour un effort de 4 et chaque évaluateur 4 pour un effort de 2. La rémunération m du validateur et du témoin couvre des coûts respectifs de 2 et de 1. Le financement coûte 2 et l’entiercement, 1. Une seconde vérification indépendante, de probabilité x/4, est prépayée au coût actuariel de 2x. Les unités sont abstraites.

Avec r de 1 à 3 évaluateurs, x de 0 à 4, m de 3 à 10 et des frais f de 0 à 3, on minimise le prix 40 + 4r + 2x + 2m + 3 + f. Il faut au moins un acheteur volontaire et aucun écart profitable parmi les stratégies étudiées. Les autres coûts de renonciation sont nuls. L’effort est privé. Chaque coalition d’au plus k membres observe les conditions, peut répartir les gains et maximise son bénéfice espéré face à des tiers honnêtes.

- I et R omettent leur travail. V certifie sans vérifier. Tout évaluateur honnête détecte le travail omis. Sinon, la détection a une probabilité de d × x/4. Le gain correspond à l’effort économisé moins les paiements non mérités pondérés par la probabilité de détection.
- D retarde ou refuse le service. W dissimule une omission. Ils économisent leur effort et reçoivent respectivement b et b − 1 d’un tiers. Avec une probabilité d, chacun perd le paiement envisagé et une rente future actualisée c. Le budget du tiers atteint au plus 2b − 1. Aucun droit acquis n’est saisi.
- A détourne une place et gagne v moins f. Une seule place peut être détournée. Les gains s’additionnent. Le jeu n’épuise pas les possibilités de fausses identités, de représailles, de corruption ou de manipulation sur plusieurs périodes.

Les paramètres (d en %, b, v, k, c) sont (100,1,0,2,0), (90,2,1,3,0) et (75,3,2,3,0). Sur 480 contrats et 76 320 essais de coalition, 39 contrats écartent tout gain positif et 18 rendent chaque écart strictement déficitaire. La solution la moins coûteuse, (r,x,m,f) = (1,3,7,2), coûte 69. La personne et l’entreprise acceptent. L’agent autonome renonce. Détourner une place rapporte alors zéro. Des frais de 3 lèvent cette indifférence et portent le prix à 70. L’unicité de l’équilibre n’est pas démontrée.

Les [essais hors échantillon](holdout.csv) croisent d en % ∈ {40,65,85,95}, b ∈ {1,4,7}, v ∈ {0,1,3}, k ∈ {1,3,5} et c ∈ {0,1}. La rente future de deux unités est pondérée par zéro ou ½. Le contrat retenu résiste dans **42 cas sur 216**. Au moins un contrat convient dans 135 cas. Lorsque le contrat retenu convient, son surcoût maximal atteint 10. Avec (40,7,3,5,0), I + V1 + D + W + A gagnent ensemble 14,4. Un second calcul combine les effectifs des fournisseurs et les meilleurs gains restants. Il reproduit tous les maxima de la phase de conception et ceux du contrat retenu hors échantillon.

### Pourquoi les contre-exemples comptent

Le [bilan chiffré](scores.json) contient trois jeux complémentaires. Quatre échanges circulaires subventionnés à hauteur de 4 par nouveau reçu, avec des frais de 2, rapportent 8 sans achat extérieur. La détection des doublons ne suffit pas quand chaque reçu est nouveau. Une condition de travail externe vérifié ne protège le système que si la preuve est fiable. Un commanditaire pouvant retirer son appui après une dépense irrécupérable de 6 peut exiger 11 des 12 unités résiduelles. L’acheteur anticipe la perte et renonce. Une avance protégée coûtant 1 laisse 5 si la vérification indépendante aboutit. Enfin, une approbation superflue coûte 1 au titulaire et 2 en délai. Une rémunération hypothétique de 2 par intervention incite le Fondateur et un gouverneur à intervenir tous les deux. La valeur collective passe de 10 à 4. Aucune rémunération ni aucun vote supplémentaire n’est proposé. Les garanties obligatoires demeurent intactes.

La [demande d’intégration 449](https://github.com/MontrealAI/CRYPTOGENESIS/tree/ad3d11c4138182a0e8a56f9d31ce876d1a53f449/research/tokenogenesis_omega) demeure distincte. La reprise des enchères sous pli fermé ne révèle aucun gain parmi 3 840 déclarations unilatérales. En revanche, 68 des 552 paires peuvent gagner. Les tableaux publiés font état de 428 commandes envisageables avec choix contre 352 à groupe fixe. Seuls deux marchés sur 384 couvrent toutes les périodes avec les frais seuls. L’audit rapproche les tableaux et les totaux sans recréer les marchés. Dans la simulation séculaire, la trésorerie paie la disponibilité séparément des frais en SOV. Sans demande, elle diminue tout de même de 38 099 492 $ US. Une réserve finie sans apport ne couvre pas à perpétuité un coût récurrent positif.

La [demande d’intégration 439](https://github.com/MontrealAI/CRYPTOGENESIS/tree/773610fd190765da81d03cad25b6ef96e398db68/research/r318_mixed_lab) conserve plusieurs essais locaux distincts. L’observation de la reprise a échoué en version 2. En version 3, les quatre processus ont produit 1 739 requêtes, 4 855 371 octets de contenu de réponse et deux reprises à état observé inchangé. Ailleurs, 33 registres à H66 et 16 à H65 ont convergé vers le même bloc H66. Ces mesures proviennent d’une seule administration. Le présent contrôle authentifie les rapports et recalcule les agrégats. Il ne revérifie pas les signatures originales et n’établit pas l’indépendance de la garde.

<a id="replay"></a>
## 03   Reproduction

From this directory, with Python 3.11+ and Node 18+. Depuis ce dossier, avec Python 3.11 ou une version ultérieure et Node 18 ou une version ultérieure.

```sh
python3 -IB audit.py
python3 -IB paths.py
```

[audit.py](audit.py) compares exact integer counts against 1,530 JavaScript cases and reproduces [design.csv](design.csv), [holdout.csv](holdout.csv) and [scores.json](scores.json). Divide gain ticks by 400. [paths.py](paths.py) independently checks all 34,800 monthly decisions across 29 scenarios, availability charges, reserve payments and controller dynamics. It sums an exposure bound of 8.66817 × 10⁻⁷ over 1,199 operating months in FAST. The fixed ceiling of 49 excludes 1,147 months.

Le premier programme compare 1 530 cas JavaScript à des calculs entiers exacts et reproduit les trois fichiers de résultats. Il faut diviser les gains exprimés en graduations par 400. Le second vérifie de façon indépendante les 34 800 décisions mensuelles de 29 scénarios, les dépenses de disponibilité, les paiements sur réserve et l’évolution des groupes de contrôle. Il obtient une borne cumulée de 8,66817 × 10⁻⁷ sur 1 199 mois de service dans FAST. La limite fixe de 49 exclut 1 147 mois.

To repeat the historical checks, place the 24 exact files listed in [sources.json](sources.json) in two local directories by revision. Use a new empty scratch directory for the two predecessor replays. Pour répéter le contrôle historique, répartir les 24 fichiers exacts par révision dans deux dossiers locaux. Utiliser un nouveau dossier vide pour les deux reprises antérieures.

```sh
mkdir replay
cp lab449/selection.py lab449/batch.py replay/
python3 -IB replay/selection.py
python3 -IB replay/batch.py > replay/batch.json
python3 -IB lineage.py lab439 lab449 --replays replay
```

Source readback and byte comparisons succeeded for both replays. These checks use separate code on one host. Les deux reprises ont reproduit les fichiers à l’octet près. Les contrôles utilisent des programmes distincts sur un même hôte.
