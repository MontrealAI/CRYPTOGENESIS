# Proof of Frontier Capture Ω · Settlement assurance

[Français](#français)

## What the evidence supports

The executable model starts with 13 valueless units and a proposed five-unit award. It exhausts the reachable states of one fixed, unmetered Native Job at heights 1 through 5. At each height it compares an independently written transition relation with the Native Jobs implementation at `75fac79ccd18bba49451e3dff907519eced84f32`. The explored inputs include five actor identities, two evidence pins, two verdict pins, rejection, a second challenge, substituted terms, an out-of-range amount and an invalid approval type. Both implementations agreed on **50,160 transition decisions** across **228 reachable states**. There were 332 permitted decisions and 49,828 refusals. [Executable model](../qualification/frontier_capture_model.py) · [Native Jobs rules](../sovereign_compute/native_jobs.py)

| Obligation | Checked property |
| --- | --- |
| Exact funding | Commission moves five units from liquid sponsor funds into escrow. Liquid sponsor funds, liquid worker funds and escrow always add to 13. |
| Prospective terms | Every accepted transition preserves the frozen specification, amount and expiry. A reviewer and sponsor must refer to the exact evidence. Acceptance also binds the exact approved verdict. |
| Review, dispute and refusal | A named reviewer can approve or reject a submission. A single challenge gives the named arbiter authority to issue a fresh verdict. Approvals and disputes leave escrow untouched. |
| Deadline ordering | Submission, review and acceptance may occur at the expiry height. A new challenge must precede it. Expiry refunds require a later height and an unresolved job. Previously accepted work can settle after expiry. |
| Conflicting operations and retries | Every enumerated order of transitions at the same height either leaves the escrow locked or reaches a single terminal resolution. Settled and refunded records refuse a second resolution. |
| Integer allocations | A separate prospective allocation model covered 2,520 sets of small weights and principals. Largest remainder with a lexical contributor-ID tie rule allocated every indivisible unit and gave the same result in reversed input order. Native settlement still funds and pays each recognized obligation under its own terms. |

The accounting relation follows by induction. Commission moves value from one balance to one reserve. Review, submission, dispute and acceptance move no value. Settlement transfers the reserve to the worker, and refund or cancellation returns it to the sponsor. Every resolution zeros the reserve, and the terminal record admits no further resolution. The model treats actor authentication, candidate-state rollback, certified ordering and height as the ledger’s responsibilities. It excludes fees, metering, institutional custody, runtime migration and external attestations. The local experiment covers the stated finite input space.

## Adverse findings

- The same specification accepted under two ordinary Native Job IDs produced two five-unit payments while conserving all 13 units. Uniqueness relies on recognizing the agreed entitlement’s designated Job ID and funding path. The native reserve archive, ordinary Jobs and independently funded Prague procurement contracts each have their own identity rules. An exclusivity agreement across them requires joint recognition of the same entitlement and explicit authority on every participating rail. Distinct licenses or separately funded obligations may legitimately pay for a reusable artifact. [Commission pool and cross-pool boundary](COMMISSION-POOL.md)
- The native route also admits general Job submissions. Its signed negative control shows that another funded sponsor can occupy a known Job ID before the intended commission. The verification policy refuses the substituted sponsor and terms. Availability under this preemption remains a separate native namespace issue. Private commitments protect evidence before authorized disclosure. [Signed preemption test](../tests/test_frontier_capture.py)
- Four correct role keys can share one administrator. That arrangement passes the technical role-separation rules in the model. A two-signature acceptance threshold with three keys under one operator has one administrative failure domain. With verified independent control, the corresponding threshold can require two groups. Organizational affiliation, shared data and shared model dependence require separate verification.
- With two indivisible units and weights of 2 and 1, the modeled split pays one unit to each contributor. The first contributor can take both rounding units by dividing the same weight among two earlier-sorting identities. The test demonstrates a control problem for pooled splits. Prospective contributor and common-control checks matter even when arithmetic conserves supply.
- Reviewer or arbiter unavailability can leave escrow pending until a permitted expiry refund. An accepted Job has a different guarantee. The sponsor cannot use expiry to reverse the accepted entitlement. A partition can delay the certified height used for these decisions.
- The 11-block productive reference compares committed UCI household meter inputs against a capable SQLite calculation and reconstructs identical totals and peak windows. It demonstrates operation and a licensed successor under common administrative control with valueless units. Commercial adoption and a speed advantage remain unestablished. [Existing productive history and custody scope](PRODUCTIVE-FRONTIER.md)

## Conventional comparator

The comparison uses SQLite 3.53.1 with write-ahead logging and `synchronous=FULL` on one host. Foreign-key and unique-entitlement constraints enforce transaction consistency. Each run starts with funded, accepted obligations. A writer verifies the presented actor, commits a payout and atomically journals its idempotency key. One of two separate connections wins a contested payout. An exact retry returns its recorded decision. Reusing the request ID with changed instructions is refused. An injected exception after clearing escrow and before crediting the worker rolls back both changes, including after reopening the database. The injected exception exercises transaction interruption within one process. [SQLite write-ahead logging](https://sqlite.org/wal.html) · [SQLite synchronization modes](https://sqlite.org/pragma.html#pragma_synchronous)

| Settlements per run | Median of run medians | Median of run 95th percentiles | Checkpointed database |
| ---: | ---: | ---: | ---: |
| 32 | 637 µs | 1,119 µs | 32,768 bytes |
| 256 | 561 µs | 861 µs | 61,440 bytes |
| 1,024 | 232 µs | 650 µs | 159,744 bytes |

Each row summarizes five interleaved runs on a single local ext filesystem with Python 3.12.16. Timing begins before entering each settlement transaction and ends after its commit. Setup, input signatures, organizational review, network transport, independent finality and long-term archive costs are outside the sample. The smaller groups had higher observed medians. A scaling trend remains unestablished. The existing separate Prague procurement campaign includes native signatures and compares 17 decisions against SQLite on the same signed requests. Those decisions matched, and the two native reviewer messages for a one-unit payout cost 220,006 valueless units under that profile’s fee schedule. [Exact earlier case and fee schedule](STELLAR-SCALE.md) · [Signed SQL comparator](../qualification/commission_pool_campaign.py)

A conventional database can provide efficient settlement when participants accept its operating authority. A portable proof checked against an independently retained native checkpoint is useful when an outside verifier requires evidence of canonical funding and payment without trusting the sponsor’s database. Conventional signed logs and multi-party escrow remain credible alternatives for that trust arrangement. Cost, verification work, data availability and administrative independence all affect the comparison.

## Established mechanisms and applicable evidence

| Mechanism | Strength and trust boundary |
| --- | --- |
| Performance-based procurement | Predetermined performance standards and measurement are established practice. It supports staged commitments and negotiated operating rights. It relies on contracting authority, assessors and applicable recourse. [FAR 37.601](https://www.acquisition.gov/far/37.601) |
| Scientific or engineering prizes | NASA’s Cube Quest rules set participation and competition requirements and allocate prize payments according to judges’ decisions. Prizes can attract diverse solutions, and participants bear execution costs and uncertainty until an applicable award is earned. [NASA Cube Quest rules](https://www.nasa.gov/wp-content/uploads/2023/06/cqc-rules-revd-final-2020.pdf) |
| Advance market commitments | Gavi’s pneumococcal pilot paired committed donor funding with a legally binding supply commitment and a long-term pricing arrangement. This gives suppliers a demand signal. The signal depends on credible purchasers and enforceable agreements. [Mechanism](https://www.gavi.org/investing-gavi/innovative-financing/pneumococcal-advance-market-commitment-amc/how-it-works) · [Outcomes evaluation](https://www.gavi.org/our-impact/evaluation-studies/pcv-amc-pilot-2nd-outcomes-impact) |
| Useful work and verifiable computation | The cited proof-of-useful-work construction covers specific computational task classes under hardness assumptions. It preserves the distinction between validating a computational relation and proving that a buyer, reviewer or scientist values the result. The settlement model preserves native consensus ordering and uses the Job only for acceptance and payment. [Ball et al.](https://eprint.iacr.org/2017/203) |
| Signed attestations and scientific replication | A verifier can check integrity and issuer according to a trust framework. Scientific reproducibility also requires the data, code and methods. Replication on independent data answers a separate scientific question. [W3C trust model](https://www.w3.org/TR/vc-data-model-2.0/#trust-model) · [National Academies](https://www.nationalacademies.org/read/25303/chapter/2) |
| Peer prediction | The cited original mechanism relates reward to expected reports from peers under a probabilistic model. For correlated reviewers, economic assurance still requires evidence about independence, shared information and equilibrium selection. The current settlement trial makes no claim that signature variety makes truthful reporting dominant. [Miller, Resnick and Zeckhauser](https://doi.org/10.1287/mnsc.1050.0379) |

External acceptance, legitimate rights, complete commercial costs, external demand and realized surplus retain their own evidence requirements. The experiment uses valueless fixtures throughout. A successor reward requires prospectively stated outcomes, matched budgets, a capable incumbent, and the effect of withholding the retained capability. Efficiency and marginal productive value require evidence beyond reuse or authenticated lineage.

## Reproduce

Run from the reviewed repository root with Python assertions enabled. Use a new SQLite directory on the filesystem whose performance you intend to measure. The command emits the executed model and Native Jobs source digests, decision counts, every benchmark run and the recovery outcomes. Exact timings depend on the host and disk. The existing signed campaign can be reproduced separately using the documented command. [Signed campaign reproduction](COMMISSION-POOL.md)

```sh
python -m unittest -v tests.test_frontier_capture_model
python -m qualification.frontier_capture_model --sqlite-directory /path/to/new-database-directory
```

The local measurement report had SHA-256 `e8a52b8bb05a7a1c9f69563eb29e3ac281c2c543d3ed1bed04eeac80aeaf34c9`, and the checked Native Jobs source had SHA-256 `c91138cd311ea28b25be1c92c2debd64c8a2816afeacf798a34c0bc4e3417a3b`.

## Français

### Résultats et périmètre

Le modèle exécutable part de 13 unités d’essai et d’une récompense de cinq unités. Il parcourt les **228 états accessibles** d’un Job natif à montant fixe, sans mesure de consommation, de la hauteur 1 à la hauteur 5. La relation de transition indépendante et le code natif de la révision `75fac79ccd18bba49451e3dff907519eced84f32` concordent pour **50 160 décisions**. Elles comprennent 332 autorisations et 49 828 refus. Les cas couvrent cinq identités, des engagements valides ou substitués, deux verdicts, la contestation, le refus et des entrées invalides. [Modèle exécutable](../qualification/frontier_capture_model.py) · [Règles des Jobs natifs](../sovereign_compute/native_jobs.py)

| Obligation | Propriété vérifiée |
| --- | --- |
| Financement exact | Le commanditaire immobilise cinq unités. Ses liquidités, celles du prestataire et le séquestre totalisent toujours 13. |
| Conditions prospectives | La spécification, le montant et l’échéance restent fixes. L’examen et l’acceptation portent sur la preuve précise. L’acceptation désigne aussi le verdict approuvé. |
| Examen, contestation et refus | L’examinateur autorisé approuve ou refuse la soumission. Une contestation permet à l’arbitre désigné d’émettre un nouveau verdict. Le séquestre reste intact pendant l’examen. |
| Échéance | La soumission, le verdict et l’acceptation peuvent intervenir à la hauteur d’échéance. Une nouvelle contestation doit la précéder. Le remboursement pour expiration intervient après cette hauteur et uniquement sans acceptation. Un travail déjà accepté peut être réglé après l’échéance. |
| Concurrence et reprise | Chaque ordre de transitions exploré à la même hauteur conserve le séquestre ou atteint une seule résolution définitive. Une seconde résolution est refusée. |
| Parts entières | Le modèle prospectif de répartition a couvert 2 520 cas. Les plus forts restes, départagés par l’ordre lexical des identifiants, allouent chaque unité indivisible. Chaque obligation reconnue conserve ses propres modalités de financement et de règlement. |

La conservation se démontre par récurrence. La commande fait passer la valeur d’un solde à un séquestre. Ni l’examen, ni la soumission, ni la contestation, ni l’acceptation ne la déplacent. Le règlement verse le séquestre au prestataire. Le remboursement ou l’annulation le rend au commanditaire. Après résolution, le séquestre est nul et l’enregistrement final bloque un second mouvement. Le modèle suppose que le registre authentifie les acteurs, annule les états provisoires refusés et certifie l’ordre et la hauteur. Les frais, la facturation à l’usage, la garde institutionnelle, la migration et les attestations externes sortent du périmètre de cet essai fini.

### Constats défavorables

- Deux Jobs ordinaires réunissant les mêmes conditions sous deux identifiants ont chacun payé cinq unités, tout en conservant le total initial. L’unicité dépend de la reconnaissance de l’identifiant et du rail prévus pour le droit. La réserve native, les Jobs ordinaires et les pools Prague séparés reconnaissent leurs propres identités. L’exclusivité inter-rails exige une reconnaissance commune et une autorisation applicable à chaque source de financement. Des licences distinctes ou des obligations financées séparément peuvent légitimement concerner le même actif. [Périmètre du pool](COMMISSION-POOL.md)
- La voie native accepte aussi des Jobs ordinaires. L’essai négatif signé montre qu’un autre commanditaire peut occuper un identifiant connu avant la commande prévue. La vérification refuse le commanditaire et les conditions substitués. La disponibilité face à cette préemption demeure une exigence distincte de l’espace de noms natif. Les engagements privés protègent les éléments de preuve avant leur divulgation autorisée. [Essai de préemption signé](../tests/test_frontier_capture.py)
- Quatre clés peuvent relever d’un seul administrateur. Le contrôle technique de séparation des rôles est alors satisfait. Un seuil de deux signatures sur trois clés du même opérateur présente un seul domaine de défaillance administrative. L’indépendance organisationnelle exige ses propres preuves, notamment pour les affiliations et le partage de données ou de modèles.
- Avec deux unités indivisibles et des poids de 2 et 1, le modèle verse une unité à chaque contributeur. Le premier contributeur peut obtenir les deux unités d’arrondi en répartissant son poids sur deux identifiants placés en premier dans l’ordre de départage. La conservation arithmétique laisse subsister un risque de contrôle commun et de fragmentation.
- L’indisponibilité de l’examinateur ou de l’arbitre peut laisser un séquestre en attente jusqu’au remboursement à échéance. Un travail accepté relève d’une garantie différente. L’expiration ne permet pas au commanditaire d’annuler le règlement dû. Une partition peut retarder la hauteur certifiée.
- Le cycle de référence en onze blocs produit les mêmes totaux et pointes que SQLite sur les mesures UCI convenues. Un opérateur commun contrôle les essais. L’exploitation, la licence et le successeur concernent des unités d’essai. La supériorité en vitesse et l’adoption commerciale restent à établir. [Historique productif](PRODUCTIVE-FRONTIER.md)

### Comparateur conventionnel

SQLite 3.53.1 utilise le journal WAL, `synchronous=FULL`, des clés étrangères et un identifiant d’obligation unique. Chaque série commence après financement et acceptation. Chaque écriture vérifie l’acteur, verse la récompense et enregistre une clé de répétition dans la même transaction. Deux connexions concurrentes ne produisent qu’un versement. Une demande identique retrouve sa décision. Une demande modifiée avec la même clé est refusée. Une exception injectée avant le crédit rétablit le séquestre après réouverture. [Journal WAL](https://sqlite.org/wal.html) · [Synchronisation SQLite](https://sqlite.org/pragma.html#pragma_synchronous)

| Règlements par série | Médiane des médianes | Médiane des 95es centiles | Base consolidée |
| ---: | ---: | ---: | ---: |
| 32 | 637 µs | 1 119 µs | 32 768 octets |
| 256 | 561 µs | 861 µs | 61 440 octets |
| 1 024 | 232 µs | 650 µs | 159 744 octets |

Chaque ligne résume cinq séries entrelacées sur un système de fichiers local de la famille ext, sous Python 3.12.16. Les chronos incluent chaque transaction jusqu’à sa validation. Ils excluent la préparation, les signatures, l’examen institutionnel, la finalité indépendante, le réseau et l’archivage. Les résultats ne dégagent pas de tendance de croissance. La campagne Prague distincte a vérifié 17 décisions identiques à partir des mêmes demandes signées avec SQLite. Sous ce profil, deux messages d’examinateurs pour une récompense d’une unité ont coûté 220 006 unités d’essai. [Campagne, tarifs et limites](STELLAR-SCALE.md)

Un registre conventionnel est efficace lorsque les participants en acceptent l’autorité. Une preuve portable vérifiée par rapport à un ancrage natif indépendant aide un tiers à contrôler le financement et le règlement sans dépendre de la base du commanditaire. Un journal signé et un séquestre conventionnel multipartite demeurent des solutions comparables. Le choix dépend des coûts, de la disponibilité des données et de l’indépendance administrative recherchée.

### Mécanismes éprouvés

| Mécanisme | Atout et limite de confiance |
| --- | --- |
| Approvisionnement avec objectifs de performance | Les objectifs et les méthodes de mesure sont prévus à l’avance. La commande échelonnée et les droits d’exploitation reposent sur les autorités contractuelles, les évaluateurs et les recours. [FAR 37.601](https://www.acquisition.gov/far/37.601) |
| Prix scientifiques et techniques | Les règles Cube Quest définissent la participation et le jugement des résultats. Le prix attire des approches variées. Les participants supportent les coûts et l’incertitude avant un verdict ouvrant droit au paiement. [Règlement de la NASA](https://www.nasa.gov/wp-content/uploads/2023/06/cqc-rules-revd-final-2020.pdf) |
| Engagements d’achat anticipés | Le projet Gavi associait un financement engagé, des obligations d’approvisionnement et un prix convenu à long terme. Le signal de demande repose sur de véritables acheteurs et des accords exécutoires. [Mécanisme](https://www.gavi.org/investing-gavi/innovative-financing/pneumococcal-advance-market-commitment-amc/how-it-works) · [Évaluation](https://www.gavi.org/our-impact/evaluation-studies/pcv-amc-pilot-2nd-outcomes-impact) |
| Travail utile et calcul vérifiable | La construction citée couvre certaines classes de calcul sous des hypothèses de difficulté. L’exactitude d’un calcul et la valeur de son résultat répondent à deux critères distincts. L’ordre et la finalité du système de règlement demeurent ceux du consensus natif. [Ball et coll.](https://eprint.iacr.org/2017/203) |
| Attestations signées et réplication | La signature établit l’intégrité et l’émetteur selon le modèle de confiance. La reproduction exige aussi les données, le code et la méthode. La réplication à partir de données indépendantes répond à une autre question scientifique. [W3C](https://www.w3.org/TR/vc-data-model-2.0/#trust-model) · [National Academies](https://www.nationalacademies.org/read/25303/chapter/2) |
| Prédiction par les pairs | Le mécanisme cité relie la récompense aux réponses attendues des pairs selon un modèle probabiliste. Avec des examinateurs corrélés, l’indépendance, l’information commune et les équilibres demeurent des questions à vérifier. La variété des clés ne démontre pas que la sincérité domine. [Miller, Resnick et Zeckhauser](https://doi.org/10.1287/mnsc.1050.0379) |

L’acceptation externe, les droits légitimes, les coûts complets, la demande et le surplus réel exigent des preuves propres. Cet essai ne reconnaît aucun revenu. Une récompense de successeur requiert un objectif préétabli, une référence solide, des budgets équivalents et une comparaison qui écarte la capacité retenue. Sa réutilisation ou sa provenance authentifiée ne suffisent pas à démontrer un gain.

### Reproduction

Depuis la révision examinée, exécuter les deux commandes de la section anglaise avec les assertions Python activées. Choisir un nouveau répertoire sur le système de fichiers dont on mesure le coût. Le rapport contient les empreintes du modèle et des règles natives, les décisions, chaque mesure et les résultats des essais de reprise. Pour la comparaison sur les demandes signées, utiliser la campagne de pool dédiée. [Campagne signée](COMMISSION-POOL.md)

L’empreinte SHA-256 du rapport de mesure local est `e8a52b8bb05a7a1c9f69563eb29e3ac281c2c543d3ed1bed04eeac80aeaf34c9`. Celle des règles natives examinées est `c91138cd311ea28b25be1c92c2debd64c8a2816afeacf798a34c0bc4e3417a3b`.
