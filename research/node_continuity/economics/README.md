# NODE Ω · The cost of continuity | Le coût de la continuité

**Research only · Recherche seulement.** Historical TEST data, measured local lookups and conditional models are separate below. Aucun changement de protocole, aucun droit à une rémunération, aucune activation.

## Reproduce | Reproduire

From this directory, use Python 3.12 with its standard library. The last, optional command requires Node 24 and the [pinned TEST-Y directory][main]. It emits fresh measurements to standard output. Timing varies. The saved lookup file remains the source for the deterministic report. Retain original LF endings to reproduce exact byte pins.

Dans ce dossier, utilisez Python 3.12 et sa bibliothèque standard. La dernière commande, facultative, exige Node 24 et le [dossier TEST-Y de référence][main]. Elle produit de nouvelles mesures sans remplacer le relevé conservé. Les temps varient. Conservez les fins de ligne d’origine (LF) pour reproduire les empreintes.

```sh
python3 -B -m unittest -v test_study
python3 -B study.py | cmp - results.json
node lookup.mjs ../../../docs/test-y
```

- [Study / Étude](study.py) · [Results / Résultats](results.json) · [Checks / Contrôles](test_study.py)
- [Matched protocol / Protocole comparatif](protocol.md) · [Offline trial / Essai hors ligne](lookup.mjs) · [All samples / Relevé intégral](lookup.json)
- [Expense calculator / Calcul des coûts](costs.py) · [Three original aggregate inputs / Trois relevés d’origine](inputs)

## 1 · Six lookups of the same historical checkpoint | Six consultations du même point de contrôle

Two waves each request H13, H14 and H15 by their original transfer IDs. All four strategies returned the same six answers. Each full pass checks 180 signatures and links. No balance execution, new finality or live status. Fresh Linux x86-64 processes, three samples per strategy, Node 24, shared host. Each figure is a median except the fixed byte and pass counts. CPU combines user and system time. The input byte count excludes code and the post-run refusal control.

Deux séries de consultations portent sur les virements des blocs 13, 14 et 15. Les quatre méthodes retrouvent les mêmes six réponses par identifiant. Chaque vérification complète contrôle 180 signatures et l’enchaînement des blocs. On ne recalcule ni les soldes ni l’état courant du réseau. Trois processus distincts par méthode sur un même hôte Linux x86-64, avec Node 24. Les temps et le maximum de mémoire résidente sont les médianes des trois essais. Les octets lus excluent le code et le contrôle de refus final.

| Strategy / Méthode | Passes / Vérifications | Ledger bytes / Octets lus | Elapsed / Durée (s) | CPU (s) | Peak / Pic (KiB) |
|---|---:|---:|---:|---:|---:|
| Per request / À chaque demande | 6 | 15,355,440 | 43.518 | 42.795 | 138,764 |
| Per wave / Une fois par série | 2 | 5,118,480 | 13.095 | 13.683 | 95,228 |
| Rehash / Nouvelle empreinte par série | 1 | 5,118,480 | 7.992 | 8.665 | 76,896 |
| Snapshot / Instantané en mémoire | 1 | 2,559,240 | 7.992 | 8.801 | 75,844 |

When media integrity must be checked again, rehash the entire ordered set before returning the retained result. Reuse requires an identical verifier, scope and immutable bytes. The snapshot option is suitable only for a question about the already verified copy. It would not notice media loss. Archived software, mutable tips, policy expiry and reloads require their own verification. Three observations are too few to rank close timings.

Pour vérifier de nouveau le support, recalculez les empreintes de toutes les pièces dans l’ordre convenu. La réutilisation exige le même vérificateur, le même périmètre et les mêmes octets. Une copie en mémoire suffit pour consulter l’instantané déjà vérifié. Elle ne révèle aucune défaillance ultérieure du support. Reprenez la vérification après un redémarrage, un changement de logiciel ou de politique, ou l’arrivée d’un nouveau bloc. Trois essais ne départagent pas des temps voisins.

## 2 · Why twenty is a choice | Pourquoi vingt sièges ne s’imposent pas

Uniform draw without replacement from **one million modeled equal seats**. Holders of 10% or 20% of seats always withhold. Other seats reply unless the outage column applies. A shortfall means fewer than q eligible replies, even if the rest of the protocol works. These are conditional probabilities per draw, without confidence claims about actual operators.

Tirage uniforme sans remise parmi **un million de sièges simulés de poids égal**. Les titulaires de 10 % ou de 20 % des sièges refusent toujours de voter. Les autres répondent, sauf dans la colonne des pannes. On calcule la probabilité par tirage de manquer de voix, même si le reste du protocole fonctionne. La répartition réelle du contrôle demeure inconnue.

| Seats / Sièges | q | Minimum overlap / Intersection minimale | 10% | 10% + 2% independent downtime of other seats / pannes indépendantes des autres sièges | 20% |
|---:|---:|---:|---:|---:|---:|
| 4 | 3 | 2 | 5.2300% | 7.0981% | 18.0800% |
| 19 | 13 | 7 | 0.1696% | 0.4405% | 6.7598% |
| 20 | 14 | 8 | 0.2386% | 0.6094% | 8.6690% |
| 22 | 15 | 8 | 0.0879% | 0.2591% | 5.6143% |
| 31 | 21 | 11 | 0.0126% | 0.0541% | 3.2708% |
| 64 | 43 | 22 | 0.000012% | 0.000021% | 0.5084% |
| 115 | 77 | 39 | 3.19 × 10⁻¹⁰% | 4.62 × 10⁻¹⁰% | 0.0334% |

**EN.** For q = ⌊2n/3⌋ + 1, two quorums on the same parent intersect in at least 2q − n seats. Losing the guaranteed honest intersection and losing progress differ. At 20 seats, seven withholding seats halt progress. Eight effectively compromised seats remove the intersection guarantee. No fork probability follows. The 20th seat adds one to the overlap but leaves the same six-seat outage allowance as 19. Moving to 22 retains eight in the intersection and tolerates seven absent. Larger committees increase per-round traffic. A 20-seat phase takes 380 directed sends for all-to-all versus 38 for one collector receiving and returning to everyone else. This counts envelopes only. The collector can delay or censor and must redistribute evidence. Compare independently reachable collectors and full-path fallback before adoption.

**FR.** Si q = ⌊2n/3⌋ + 1, deux quorums portant sur le même bloc parent ont au moins 2q − n sièges en commun. À 20 sièges, sept refus de voter suffisent à bloquer la progression. Avec huit sièges compromis, la présence d’une voix honnête dans l’intersection n’est plus garantie. On ne peut en déduire la probabilité d’une divergence. Le vingtième siège accroît l’intersection d’une voix, sans augmenter la marge de six absences. Avec 22 sièges, l’intersection reste de huit et sept absences sont tolérées. Si les 20 membres communiquent tous entre eux, une phase exige 380 envois. Un collecteur qui reçoit puis redistribue en effectue 38 avec les autres membres. Ce décompte ignore la taille des preuves. Le collecteur peut aussi retarder ou censurer les échanges. Avant toute adoption, comparez des collecteurs indépendants et un chemin de repli direct.

| Conditional stress at 20 / Scénario à 20 sièges | Probability of shortfall / Probabilité de manquer de voix |
|---|---:|
| Fixed 10% with one extra honest member absent or successfully bribed / 10 % et une défection de plus | 1.1252% |
| At least one shortfall over 100 independent redraws at 10% / Au moins un échec sur 100 tirages indépendants à 10 % | 21.2479% |
| One of five equal domains offline, 10% withholding within each / Un des cinq domaines de même taille en panne, 10 % de refus par domaine | 31.6891% |
| Same outage with exactly four seats per domain / Même panne avec quatre sièges par domaine | 21.0750% |
| Different scenario, every withholding identity counted five times, no outage / Scénario distinct, chaque identité qui refuse obtient cinq sièges, aucune panne | 60.9434% |

**EN.** A fixed roster retains the same draw risk under fixed behavior. Redraws spread exposure while offering escape from a poor draw. A random replacement cannot be presumed authorized during a halt. Ticket weighting with replacement is a separate model. A 20% controller share of stake gives about 8.67% shortfall at 20 if it withholds, even when its address count is small. Audited beneficial control and correlated infrastructure matter. If seven seats share a failed dependency, a 20-seat committee stalls with certainty. Retain certified membership handoff, parent-bound locks, exclusive signers, valid authority and independent witnesses. Count effective compromise across all eligible routes. This calculation is neither a protocol proof nor a proposed threshold.

**FR.** Avec un groupe fixe et des comportements constants, le risque initial persiste. Un nouveau tirage peut dénouer une mauvaise configuration, mais multiplie les occasions de tomber sur un groupe défaillant. Une panne ne permet jamais de remplacer un validateur de sa propre initiative. Le tirage avec remise pondéré par la mise constitue un autre modèle. Un seul groupe détenant 20 % de la mise peut, en refusant de voter, porter le risque à environ 8,67 % pour 20 sièges. Vérifiez le contrôle effectif et les dépendances communes. Sept sièges privés du même fournisseur bloquent à coup sûr un comité de 20. Conservez la relève certifiée, les verrous liés au bloc parent, l’exclusivité de la signature, les autorisations et les témoins indépendants. Tenez compte de toutes les voies admises. Ce calcul ne valide aucun nouveau seuil.

## 3 · Useful work and recovery | Travail utile et reprise

The [#439 records][batch] are separate research aggregates, preserved byte for byte and checked by SHA-256. The script recalculates the following arithmetic. It does not rerun the original 77-process campaign.

Les [relevés du nº 439][batch] proviennent d’essais de recherche distincts. Le programme vérifie leurs empreintes SHA-256 et refait les calculs. Il ne relance pas l’essai initial à 77 processus.

| Experiment / Essai | Observed denominator / Résultat rapporté au travail effectué |
|---|---|
| Same 12 logical transfers on two separate TEST origins / 12 virements équivalents sur deux réseaux TEST distincts | 25,520,871 → 4,529,798 bytes per complete direct-certificate copy. Savings of 82.25% / Économie de 82,25 % par copie des blocs certifiés directement |
| Two complete peer rounds, first proposer missing at H1 / Deux rondes complètes, premier proposant absent au bloc 1 | 8,675,981 + 6,407,626 = 15,083,607 bytes / octets. Nine frames / Neuf trames. 12 transfers / virements |
| Later recovery by 38 keyless replicas under common administration / Reprise ultérieure par 38 répliques sans clés sous une même administration | 573,177,066 raw seal bytes for 38 copies / octets bruts pour 38 copies. 826,523,370 HTTP response bytes with manifests and failures / octets de réponses HTTP, manifestes et échecs compris |

The gap includes refused responses and metadata. Treating all of it as removable overhead would exaggerate savings. No matched unbatched full-round baseline was reported. A useful next comparison preserves FIFO, closes a batch when the next eligible request cannot fit, and keeps the signed deadline for a sparse queue. Check queue delay, inclusion by sender, and refusal evidence as well as bytes.

L’écart comprend les réponses refusées et les métadonnées. Rien n’établit qu’on puisse l’éliminer entièrement. La comparaison des rondes complètes sans regroupement manque. Pour le prochain essai, conservez l’ordre d’arrivée et fermez le lot dès que la prochaine demande admissible dépasse le budget. Si la file est courte, gardez l’échéance prévue. Mesurez aussi l’attente, l’inclusion par expéditeur et les motifs de refus.

**CENTURY Ω × MILLENNIUM Ω × FAST TAKEOFF Ω.** [H5][h5] models 64 instructions per block. In the actual #439 matched workload, nine signed transfers occupy 248,689 bytes and ten require 276,321 against 262,144 available. At 576 ready instructions of comparable size, nine per block requires 64 blocks against nine at the modeled 64. This sensitivity assumes uniform eligibility and no timing constraints. It does not revise the 1,200-month history or its 12,000-month extension. Carry unpaid obligations across the boundary. Charge future capacity against actual admitted demand, recovery and storage rather than projected users.

Le scénario [H5][h5] retient 64 instructions par bloc. Lors de l’essai du nº 439, neuf virements signés occupent 248 689 octets. Dix en exigent 276 321 alors que le budget est de 262 144. Pour 576 instructions semblables déjà admissibles, il faudrait 64 blocs à neuf virements, contre neuf blocs à 64. Cette hypothèse simplifie les délais et l’admissibilité. Les 1 200 premiers mois et le prolongement à 12 000 mois demeurent inchangés. Reportez les engagements impayés d’une période à l’autre. Dimensionnez la capacité selon le travail effectivement admis, la reprise et la conservation.

## 4 · Protect work before commissioning more | Protéger les droits acquis

**TOKENOGENESIS Ω.** In the historical [R6 example][cash], four jobs pay 207 TEST. Twenty actions at three TEST require 60 in fees. The sponsor needs 231, the reviewer 12, and four workers six each. That is 267 in liquidity, with the fees transferred inside the same system. The sponsor lacks 26 and the reviewer 10 to repeat. No automatic cross-subsidy. [#452][continuity] also reports only two of 384 modeled flexible markets covered by fees alone. Its H5 reviewer shortfall of one belongs to a separate test.

Dans l’[exemple R6][cash], quatre mandats rapportent 207 TEST. Les vingt opérations coûtent 60 TEST en frais. Le commanditaire doit disposer de 231 TEST, le réviseur de 12 et chacun des quatre prestataires de six. Les 267 TEST requis représentent des liquidités. Les frais restent dans le système. Il manque 26 TEST au commanditaire et 10 au réviseur pour recommencer. Aucun transfert entre comptes ne va de soi. Le [nº 452][continuity] indique que les frais seuls couvrent deux des 384 marchés simulés où les participants ont le libre choix. Le déficit d’un TEST au bloc 5 appartient à un autre essai.

**A limited incentive test.** A provider may skip work costing c and accept a side payment b. Detection probability is d. Honest work has a final false-refusal risk e. A sponsor can block a fraction h of otherwise valid payments, independently in either case. Risk-neutral providers strictly prefer work if the fee P satisfies **P(d − e)(1 − h) > c + b**. With c = 30, b = 10, d = 90% and e = 2%, the lowest integer fee is 46 with no blockage and 57 at 20% blockage. These are unpriced model units. If d ≤ e, more money alone fails. Hidden collusion and unobservable service quality can invalidate the assumptions.

**Une incitation sous conditions.** En omettant le travail, un prestataire économise c et touche un paiement occulte b. La probabilité de détecter l’omission est d. Le risque de refuser à tort un travail valable est e. Le commanditaire peut bloquer une fraction h des paiements autrement acceptés, dans les deux cas. Pour un prestataire neutre au risque, exécuter le travail est strictement préférable si **P(d − e)(1 − h) > c + b**. Avec c = 30, b = 10, d = 90 % et e = 2 %, la rémunération entière minimale passe de 46 à 57 unités fictives si le taux de blocage passe de 0 à 20 %. Lorsque d ≤ e, augmenter la rémunération ne suffit plus. La collusion cachée ou la difficulté à mesurer le service peuvent invalider ces hypothèses.

**Design implication.** Before a new order, fund each party’s fees and reserve the price. Identify one service by its purpose, object, interval and independently needed copy. Reject duplicate claims even under new aliases. Test retrieval from a separate failure domain and preserve the original receipts. A successful read proves delivery at one instant. Allow a funded independent appeal for a [disputed claim][claims]. Keep earned claims through replacement. Do not auto-pay on silence, punish an outage as fraud, or assume future fees. No authorization to issue currency follows.

**Conséquence pratique.** Avant chaque nouveau mandat, prévoyez les frais de chaque partie et réservez le prix. Identifiez le service par sa finalité, son objet, sa période et le besoin d’une copie indépendante. Écartez les doubles réclamations, même sous un autre nom. Testez la récupération depuis un domaine de défaillance distinct et conservez les reçus d’origine. Une lecture réussie établit uniquement la livraison à cet instant. Prévoyez un recours indépendant et financé en cas de [contestation][claims]. Préservez les droits acquis lors d’une relève. Le silence n’autorise aucun paiement, une panne ne prouve aucune fraude et des frais futurs n’assurent aucun financement. Aucune émission monétaire n’est autorisée.

### Cost boundary | Périmètre des coûts

Pipe an object containing `useful` and `expenses` into `python3 -B costs.py`. Count each useful safely finalized operation once across retries. Use all keys from `LINES` in a common minor unit over the same period. Give each cost exactly one line, including combined service invoices. Enter null for unknowns, zero only for a measured zero. The tool withholds a ratio if any cost is missing or no work completed. No field prices or complete operating costs were established.

Transmettez à `python3 -B costs.py` un objet contenant `useful` et `expenses`. Comptez chaque opération utile et définitivement validée une seule fois, même après plusieurs tentatives. Utilisez toutes les rubriques de `LINES`, une seule période et une même unité monétaire indivisible. Évitez de compter deux fois les dépenses comprises dans un forfait. Inscrivez null si le coût demeure inconnu et zéro si l’absence de coût est établie. Sans données complètes ou sans travail achevé, le coût unitaire demeure indéterminé. Aucun coût total d’exploitation sur le terrain n’a été établi.

[Same-parent bounds / Bornes sur un même parent][bounds] · [Castro & Liskov, 1999](https://www.usenix.org/conference/osdi-99/practical-byzantine-fault-tolerance) · [Douceur, 2002](https://www.microsoft.com/en-us/research/publication/the-sybil-attack/) · [Gilad et al., 2017](https://people.csail.mit.edu/nickolai/papers/gilad-algorand-eprint.pdf)

[main]: https://github.com/MontrealAI/CRYPTOGENESIS/tree/e182f87cda44834c68e74d972fd1a9135703f575/docs/test-y
[bounds]: https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/docs/EMERGENCE-GOVERNED-QUORUM.md
[batch]: https://github.com/MontrealAI/CRYPTOGENESIS/tree/ba85999e427fcdc85337a2f67ceca556648c1ec9/research/r318_mixed_lab/scale115
[h5]: https://github.com/MontrealAI/CRYPTOGENESIS/blob/451461e9c07c62aab4410964b996b640db834525/research/century_fast/framing/README.md
[cash]: https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/research/service_cash/README.md
[continuity]: https://github.com/MontrealAI/CRYPTOGENESIS/blob/3285175da770c731d33ff1344bd26a9a203711f9/research/service_cash/CONTINUITY.md
[claims]: https://github.com/MontrealAI/CRYPTOGENESIS/blob/c6defbd9ab74c35496886ab32f9d74345ca85c1f/research/tokenogenesis_omega/successor/claims/design.md
