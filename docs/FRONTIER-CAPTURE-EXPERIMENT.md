# Frontier Capture Ω · Historical flexible-load screening

[Français](#expérience-historique-sur-la-flexibilité-de-charge) · [Existing meter and peak lifecycle](PRODUCTIVE-FRONTIER.md) · [Dispatch a queue from the retained capability](FRONTIER-DISPATCH.md)

The public FRONTIER catalogue asks how flexible power can support dependable computing. The previous native experiment verified quarter-hour energy and rolling-hour peaks and retained both instruments. A planner needs a different answer before investing in a live site trial. A fixed load can run only when every observed minute of its full operating interval leaves enough headroom. We extended the measurement workflow to find the maximum number of complete non-overlapping intervals at declared power limits. This is retrospective screening for one historical household. Live circuit limits, startup current, supply quality, customer demand, operating control, rights to physical equipment and financial value require separate evidence. [Public catalogue record](../qualification/productive_meter_inputs/opportunity.json) · [UCI source and licence](../qualification/frontier_capture_inputs/ATTRIBUTION.md)

## Committed evaluation

The local policy was written and hashed before evaluating the selected source rows. The data are public and an independent custodian did not blind the selected days. Its raw SHA-256 is `313dfb17e875521a7be91cf43d1c157b2155c4af3e9e39011aad39228d3f1a9e`. The canonical policy and planning stage identities are printed by `prospective`. The 20,640,916-byte UCI archive matches the exact digest from the earlier experiment. The source pins authenticate each normalized daily extract. [Policy](../qualification/frontier_capture_inputs/policy.json) · [Extract digests](../qualification/frontier_capture_inputs/source-pins.json)

| Cohort | Civil dates and policy | Result in the local experiment |
| --- | --- | --- |
| Development | 1 October 2010. 15, 30 and 60 minutes | All 27 cases matched the independent calculation and found one or more feasible slots. |
| Transfer | 6 January, 10 July and 20 November 2010. 17, 29, 43 and 75 minutes | All 108 cases matched. 107 yielded at least one historical slot. |
| Structural refusal | Unaltered 16 December 2006. 396 partial-day rows | Both reading lanes refused the incomplete day. The experiment kept the original data and date. |
| Negative controls | A duplicate civil minute, a substituted source digest and one injected unknown power measurement | Both calculation lanes refused the duplicate. The replacement digest was refused before planning. Neither route counted the unknown minute as known headroom. |

The synthetic load levels are 250, 500 and 900 watts, with 1,600, 2,600 and 4,200 watt limits on combined observed and additional loads. For one illustrative 29-minute, 250-watt case with a 1,600-watt cap, the three transfer days allow 20, 31 and 15 non-overlapping candidate slots. The committed report contains every selected start and the corresponding hypothetical added energy in watt-minutes. The source data are observed measurements. The added load and its energy are modeled quantities.

The retained tool groups minute indices by exact integer power and builds an eligibility bitmap for each authorized threshold. Each maximum run of eligible minutes admits the floor of its length divided by the task duration. Dividing each run from its first minute produces the earliest maximum-cardinality schedule and protects missing readings. A separately implemented SQLite window query on original rows enumerates complete feasible starts. Dynamic programming independently chooses an optimal set with the same tie rule. The study compares every returned start with that control. [Implementation](../qualification/frontier_capture_productive.py)

## Measured transfer and independent reproduction

The locally qualified parent became a source-pinned HARNESS and Flywheel record before the transfer evaluation. The source-pinned Successor dispatcher checked the four declared outcomes and Graph linked the capability, alternatives, controls and sources. The functional transfer was retained with its own scope. An adverse outcome is preserved in `successor-comparison.json` and the Graph. These runs used one operator and no external independent commissioning authority.

| Exact 108-case transfer bank | Median wall time with setup amortized | Median process CPU with setup amortized |
| --- | ---: | ---: |
| Retained bitmap route | 1.708 ms | 1.688 ms |
| Established warm threshold-run memo | 0.417 ms | 0.417 ms |
| Established fresh per-query scan from in-memory readings | 5.520 ms | 5.470 ms |

The timing run used 11 repetitions per route with rotating measurement order. Setup costs include generation and authenticated retrieval of the persisted bitmap index, or construction of the conventional memo. The comparison charges each setup over the same 11 batches. Application outputs match all three routes. The successor reward required a gain of at least 10 percent over the warm memo on both metrics. The warm memo won and the criterion failed. The measured process used 26,509 compressed input bytes, 154,446 decoded bytes and a peak process RSS of 29,753,344 bytes. Runtime network data were zero. The numbers describe one Linux x86-64 run. The measurement receipt labels unmeasured expenses. Each new run records its own timings.

From the repository root, select a new evidence directory. The verification command recomputes public-input validity, schedules, HARNESS decisions and retained contents. It checks the preserved timings against the report format and reconstructs their verdict. A fresh build is required to obtain independent performance measurements. An authenticated funding agreement and native certificate provide their own authorization and settlement evidence.

```sh
python -m qualification.frontier_checkout /tmp/public-frontier-harness
python -m qualification.frontier_capture_productive prospective
python -m qualification.frontier_capture_productive build /tmp/frontier-productive --harness /tmp/public-frontier-harness
python -m qualification.frontier_capture_productive verify /tmp/frontier-productive --harness /tmp/public-frontier-harness
python -m qualification.frontier_capture_productive extract /path/to/household_power_consumption.zip /tmp/source-rows
```

The study uses the pinned local runtime. It requires neither paid inference nor access to proprietary data. The stored outcomes are technical fixtures. Actual commercial acceptance, costs and surplus have their own evidence requirements.

## Expérience historique sur la flexibilité de charge

[Ordonnancer une file de travaux à partir de l’index conservé](FRONTIER-DISPATCH.md#ordonnancement-dune-file-de-travaux)

Le catalogue FRONTIER étudie comment une charge informatique flexible peut s’adapter à la puissance disponible. L’expérience native précédente a vérifié et conservé deux instruments pour calculer l’énergie par quart d’heure et la pointe horaire. Ce nouvel instrument répond à une question préalable à un essai réel sur site. Une charge fixe n’est admissible que si chaque minute observée de son intervalle complet laisse la marge demandée. L’instrument calcule le nombre maximal d’intervalles complets qui ne se chevauchent pas. Le jeu décrit un seul foyer historique. L’état d’un circuit, le courant de démarrage, la qualité électrique, la demande commerciale, le droit d’exploiter les équipements et leurs rendements exigent des preuves distinctes. [Catalogue public](../qualification/productive_meter_inputs/opportunity.json) · [Source et licence UCI](../qualification/frontier_capture_inputs/ATTRIBUTION.md)

La politique locale a été écrite et hachée avant d’évaluer les données sélectionnées. Les dates étaient publiques et aucun tiers n’en assurait l’aveuglement. Le tableau ci-dessus décrit les paramètres et les résultats des groupes. Les 27 cas de développement et les 108 cas de transfert concordent intégralement avec le calcul SQLite sur les relevés originaux et l’optimisation indépendante par programmation dynamique. La journée incomplète du 16 décembre 2006 contient 396 lignes authentiques et a été refusée. Le protocole a aussi refusé une minute dupliquée et une empreinte substituée, et exclut une valeur inconnue des intervalles admissibles. Dans le cas illustratif d’une charge de 250 W pendant 29 minutes sous un plafond de 1 600 W, les trois journées de transfert offrent respectivement 20, 31 et 15 intervalles. [Politique](../qualification/frontier_capture_inputs/policy.json) · [Empreintes](../qualification/frontier_capture_inputs/source-pins.json)

La voie retenue représente l’admissibilité de chaque minute pour un seuil donné sous forme de bitmap. Dans une séquence continue de minutes admissibles, la division entière de la longueur par la durée de la tâche donne le nombre maximal d’intervalles. La sélection commence à la première minute. La voie indépendante SQLite énumère les départs valides à partir des relevés originaux avant optimisation. L’évaluation compare tous les départs. HARNESS, Graph, SUCCESSOR et Flywheel lient la comparaison à la version exacte de l’instrument, à ses contrôles et à sa portée. Une même organisation a administré l’essai.

Onze répétitions avec ordre alterné comparent la voie retenue à une mémoire conventionnelle et à un balayage sans mémoire. Le tableau indique les médianes de temps écoulé et CPU, avec le coût de préparation amorti sur onze lots pour chaque voie. Les résultats fonctionnels concordent. La mémoire conventionnelle bat la voie retenue. Celle-ci n’atteint pas le seuil de 10 % pour le gain de temps écoulé et CPU, ce qui exclut la récompense de successeur. Le processus a lu 26 509 octets compressés et 154 446 octets décompressés, avec 29 753 344 octets de mémoire maximale observée. L’exécution ne demande aucun accès réseau. Les mesures proviennent d’une exécution Linux x86-64. Le reçu précise les dépenses qui restent à mesurer.

Les commandes communes ci-dessus reconstruisent les extraits et les résultats, revalidant l’intégrité des entrées, les décisions HARNESS et la portée des enregistrements retenus. Le rejeu recalcule le verdict à partir des mesures conservées. Une nouvelle exécution permet de mesurer les temps indépendamment. Les accords financés et les certificats natifs apportent leurs propres preuves d’autorisation et de règlement. La demande et les résultats commerciaux restent distincts de cet essai technique sans valeur financière.
