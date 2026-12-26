# FRONTIER Ω | Compute and power planner · Offline TEST

[Français](#français) · [Source](../qualification/frontier_resilience/desk/) · [Evidence](../evidence/frontier-resilience/desk/) · [Demand data](../qualification/frontier_resilience/desk/inputs/ATTRIBUTION.md)

## Start with an actual decision

Open **FRONTIER-Omega.html** from the local package in a recent browser with JavaScript enabled. No account, server, installation or model is needed. If a viewer only shows source, save the file and open it from disk. The planner cannot communicate with equipment. No edits survive a reload unless you explicitly save them.

The initial **London · Rendering A** example evaluates a one-hour service interruption. Moving the stop from noon to 13:56 retains seven jobs instead of five, worth 143 instead of 90 priority points. The additional work needs **1.442 kWh** more modeled job energy. The lowest available margin during a job stays at 244 W. Background alone already exceeds 1,550 W for 90 minutes. A site requiring a continuous whole-building limit cannot rely on this plan.

1. Use **Save meter CSV** and **Edit jobs → Save jobs CSV** for filled examples. Both export current data. Use a profile **excluding** jobs in the queue. Double counting work changes the recommendation.
2. Set **Interval & file format** before **Import meter CSV**. Supply one complete 24-hour day, including rows for missing readings. Each timestamp starts an interval of 1, 5, 10, 15, 20, 30 or 60 minutes. A blank watt value blocks the entire interval. The planner repeats averages over minutes and never infers a missing row. Use a regular time scale without repeated or missing clock hours.
3. Set capacity (1–100,000 W) and the desired extra reserve (0 to capacity minus 1 W). Enter a proposed start, duration in whole minutes, earliest start and latest finish. To compare maintenance periods with different durations, save a decision for each. Only one outage is modeled per run.
4. Under **Edit jobs**, enter or import 1–64 jobs. Order matters. Use the arrows to change it. A job runs once, continuously and alone, or is declined. Duration must fit between release and deadline. Power is constant at 1–100,000 W. Assign 1–100 priority points. An admitted job may finish exactly at its deadline. Midnight at the end of the day is 24:00.
5. **Calculate schedule** shows the stop, all admitted and declined jobs, start and finish times, usable margin, energy and reserve sensitivity. Review warnings before comparing plans. A failed import blocks calculation and raw CSV exports until you replace it with a valid file of that kind or load a complete decision or example. The schedule CSV leaves timing and margin empty for declined jobs.
6. **Print / PDF** for a handoff. **Save decision** for replay. **Open decision** checks the checksum and recomputes the entire result, including all possible outage starts. Use the original, unedited JSON. Reopening a decision restores minute data. Keep the source interval and input history separately. The JSON, printout and CSVs may contain private measurements and identifiers. Do not upload private exports or add them to Git. Import identifier columns as text in spreadsheets.

Files use UTF-8 with comma separators, no quoting, no units in numeric cells and these exact headers. Each CSV is at most 128 KiB. The illustrative meter needs the rest of the day. IDs must be unique, using 1–64 ASCII letters, digits, underscores or hyphens.

~~~csv
date,time,watts
2026-01-14,00:00,418
2026-01-14,00:15,
2026-01-14,00:30,409
~~~

~~~csv
id,ready,deadline,duration,load_watts,points
render-01,07:00,09:30,42,475,25
build-02,08:10,11:00,16,350,35
~~~

## What optimal means here

For every permitted minute of outage start, maximize the sum of completed priorities on an ordered queue under the selected reserve. The browser joins forward and backward scheduling tables at each stop. Among tied stops it takes the one nearest the proposal, then the earliest. For that stop it retains the chosen jobs from the deterministic priority solver. The final pass minimizes the peak of background plus job watts **during those jobs**, holding their identities and order fixed. A lower peak yields more minimum headroom. Choosing a different equal-scoring job set could give different margins.

At a fixed peak, taking the earliest feasible placement of each retained job cannot remove a later option. Feasibility is monotone in whole watts. Bisection therefore finds the minimum peak, with independent dynamic programming checks during replay. [Earlier headroom trial](FRONTIER-MARGIN.md) recorded 22 gains and 14 ties with all 439 admitted jobs retained. A job could move up to 63 minutes later. Bisection was faster in both cohorts on aggregate. The dynamic program stays in verification. [Parent qualification](FRONTIER-RESILIENCE.md) recorded minimum reductions of 37.0%, 71.6% and 50.9% for its three solver workloads. Those results do not predict browser speed.

The reserve applies only during admitted work. The sensitivity table **replans jobs** under zero, selected and higher reserve, holding the chosen stop fixed in one column and allowing a new stop in the other. The higher case adds 10% of capacity, rounded up, capped at capacity minus 1 W. Duplicate reserves appear once. A larger allowance can drop high-priority work. Neither forecast accuracy nor the probability of overload is estimated. Constant loads, minute boundaries and a single machine exclude startup spikes, cooling, idle power, tariffs, concurrent queues, equipment dependencies, hard mandatory jobs and multiple simultaneous outages.

## What changed on fresh tasks

[Preregistration](https://github.com/MontrealAI/CRYPTOGENESIS/commit/3b53e7808e79dae795686553828f1c5295780142) preceded the [source and data freeze](https://github.com/MontrealAI/CRYPTOGENESIS/commit/b19e25a81bedbcec170441b561ccdfe9932f17d7). Its first two eight-digit hexadecimal groups determined the new queues. Rendering, training, backup, build, indexing and inference ran on both profiles with two draws each. These 24 queues share only two historical days. They are simulated demands for computation, with no claim of independent site trials.

| Matched choice | Priority total | Cases improved by selected plan | Additional points |
|---|---:|---:|---:|
| Proposed outage, jobs optimized at the same reserve | 5,194 | 16 | 479 |
| Zero-reserve plan held fixed, lose jobs that no longer fit at added demand | 5,465 | 9 | 208 |
| Zero-reserve outage kept, jobs optimized again at the selected reserve | 5,604 | 4 | 69 |
| Outage and jobs optimized at selected reserve | 5,673 | — | — |

The rest tied. With no extra demand or reserve, the nominal plan scored **7,511**. Thus extra margin has a real opportunity cost in the model. At the planned reserve, 271 of 504 jobs were admitted, all on time. Retiming those jobs increased the minimum headroom in four cases by up to 55 W, with a maximum delay of 60 minutes. Background alone exceeded the assumed limit in 12 cases. All 16 gains over the proposal consumed additional job energy. Across the alternative scenarios, the sum rose from **54.88 to 62.98 kWh**. These totals are descriptive sums across scenarios, with no common monetary unit or realized savings.

**Konstanz · Inference A** had the largest priority gain. Moving a two-hour outage 53 minutes earlier to 08:37 kept all 20 originally selected jobs and added two more. It raised priority from 505 to 561, left 285 W of minimum headroom against a 280 W reserve and used an extra 0.154 kWh. At a 415 W reserve the reoptimized score falls to 489.

| Complete computation | Median elapsed (ms) | Median process CPU (ms) |
|---|---:|---:|
| Browser engine under Node | 38.54 | 12.60 |
| Retained Python sparse | 38.22 | 12.48 |
| Conventional Python dense | 81.68 | 33.71 |
| AI-designed Python packed | 48.81 | 16.71 |

Each route processed the same requests seven times per case, including parsing, validation, planning, uncertainty, peak search and serialization. All 672 observations agreed on the results. The conventional and AI-assisted comparators are exact algorithms, with no model service at run time. They share Python validation and the headroom pass. Raw recurrence and placement checks guard against common errors. Python route order rotates. Node always runs first per case. These are pooled observations on one shared Linux x86-64 machine. No speed advantage over sparse Python is established.

Trial wall time was 82.40 s, Python CPU 25.53 s and child CPU 3.88 s. Peak process RSS was 29,836 KiB for Python 3.12.16 and 53,820 KiB for Node 24.24.0. The total includes trial verification and evidence writes up to summary generation. Per-decision measurements exclude startup, disk I/O, display, external verification and human input. The [raw observations](../evidence/frontier-resilience/desk/timings.json) are preserved. Incremental spend was C$0. Hardware electricity, operator time, maintenance disruption, development energy and avoided losses were not measured. Job kWh is watts times minutes divided by 60,000. No monetary return or customer adoption has been established.

The [offline Chromium run](../evidence/frontier-resilience/desk/browser.json) measured user-facing time separately. With Playwright 1.62.1 and Chromium 158.0.8127.0, navigation after launch to the initial decision took 0.97 s. From sample selection through rendering and export readiness, the median was 352 ms and the maximum 19.74 s. Including JSON download and local readback, the median was 694 ms and maximum 20.00 s. All 24 cases matched with zero page errors and no observed external requests in the completed run. The [earlier UI](https://github.com/MontrealAI/CRYPTOGENESIS/commit/1c94375758b5862f8fd08949faacc411800e48be) allowed raw CSV exports while a failed import was unresolved. Its 447 ms median and 10.64 s maximum are preserved separately. Earlier headless runs suffered renderer or GPU process failures. The completed run used single-process headless Chromium with 3D disabled on a contended host. This is one observation per case with automation overhead. A 390 px viewport is not a physical device test. Other browser engines and real-time performance remain unverified.

## Rebuild, verify and inspect the TEST candidate

Use Linux and Python 3.12 from the repository root or the extracted package. The self-contained app itself needs only a browser. Use a fresh directory for outputs. The published [definition of the comparison](../qualification/frontier_resilience/desk/protocol.json) and [source digests](../evidence/frontier-resilience/desk/summary.json) define what to reproduce.

~~~sh
out=$(mktemp -d)
desk=qualification/frontier_resilience/desk
e=evidence/frontier-resilience/desk
python3 -BS -m qualification.frontier_resilience.desk.build "$out/FRONTIER-Omega.html"
python3 -BS "$desk/inputs/convert.py"
python3 -BS -m qualification.frontier_resilience.desk.validate > "$out/validation.json"
cmp "$e/validation.json" "$out/validation.json"
python3 -BS -m unittest -v tests.test_frontier_dispatch tests.test_frontier_oracle \
  tests.test_frontier_alternatives tests.test_frontier_resilience tests.test_frontier_benchmark \
  tests.test_frontier_durations tests.test_frontier_batch_controls tests.test_frontier_resilience_lifecycle \
  tests.test_frontier_successor tests.test_frontier_sparse tests.test_frontier_field tests.test_frontier_report \
  tests.test_frontier_margin tests.test_frontier_desk tests.test_frontier_desk_replay \
  tests.test_frontier_desk_validate tests.test_frontier_desk_release
~~~

To check a local JSON decision with Python, run the following on its private path. This checks the normalized day, recomputes with the parent sparse solver and compares the score curves and placements with raw checks. A self-checksum cannot establish who created the inputs or whether a meter is accurate.

~~~sh
python3 -BS -m qualification.frontier_resilience.desk.replay /path/to/decision.json
~~~

Optional development checks use Node 24. The browser exercise additionally uses Playwright and local Chromium. If necessary, set CHROMIUM to the local executable path. The report generator uses the standard ReportLab 4.4.10 wheel with bundled Vera fonts and SOURCE_DATE_EPOCH unset. None ships in the HTML. Run only with local dependencies. Keep the measured source unchanged. A new host should reproduce decisions exactly, while timing and memory use will differ.

~~~sh
node "$desk/check-engine.cjs" 500
node "$desk/browser.cjs" "$out/FRONTIER-Omega.html" "$e/decisions.json" "$out/browser" > "$out/browser.json"
python3 -BS -m qualification.frontier_resilience.desk.replay "$out/browser/decision.json"
python3 -B -m qualification.frontier_resilience.desk.report "$out/report.pdf"
python3 -BS -m qualification.frontier_resilience.desk.trial "$out/trial" b19e25a81bedbcec170441b561ccdfe9932f17d7
cmp "$out/trial/decisions.json" "$e/decisions.json"
~~~

Build or verify the exact ZIP from a **separate, trusted clean Git checkout** at the release revision. The verifier reconstructs and compares bytes without extracting or executing the supplied ZIP. The extracted distribution contains the source and offline verification subset. It is not a Git checkout or a node installation.

~~~sh
python3 -BS -m qualification.frontier_resilience.desk.release build "$out/release.zip"
python3 -BS -m qualification.frontier_resilience.desk.release verify "$out/release.zip"
python3 -BS -m qualification.frontier_resilience.desk.release candidate
~~~

The release runs the existing [FRONTIER](FRONTIER-RESILIENCE.md) eligibility checks and replays the frozen decisions. It binds the downloaded decision checksums to all 24 requests, the rendered HTML and the archived browser test. INVENTORY.json covers every payload file except itself and the enclosing OMEGA-ASSET.json. That record uses [Ω ASSETS](OMEGA-ASSETS.md) artifact and metadata commitments to bind the inventory, trial freeze, parent description and implementation. The ZIP and the PDF can be reproduced separately. The PDF is a view of the evidence, outside the ZIP, and the ZIP includes its generator.

**Rights and acceptance.** This unsigned candidate inherits the existing TEST gates for offline analysis only. No registration, payment, title, licence transfer, operator authority, financial activation or external acceptance occurs. Independent field replication, validated outcomes, complete costs and rights remain on hold. The [public excerpts](../qualification/frontier_resilience/desk/inputs/ATTRIBUTION.md) retain their Creative Commons Attribution terms and attribution, including the documented transformations. The [wallet MIT notice](WALLET-LICENCE.md) applies only to its enumerated files. No broader software licence or commercial permission is inferred. Keep the notices with the package. A commercial claim would require paired operator records for completed work, metered total energy, actual deadlines and interruption costs under authorized conditions.

## Français

**Ouvrez FRONTIER-Omega.html sur votre appareil**, puis choisissez **FR**. Aucun compte, téléchargement de modèle ou accès à une installation n’est requis. L’outil ne commande aucune machine. Les modifications disparaissent quand vous rechargez la page. Les fichiers exportés peuvent contenir vos mesures et vos identifiants. Gardez-les confidentiels.

1. Essayez **Londres · Rendu A**. En décalant l’arrêt d’une heure de midi à 13 h 56, sept tâches sur dix sont retenues au lieu de cinq. Le score passe de 90 à 143 points. Le supplément d’énergie simulée est de 1,442 kWh. La marge minimale en activité reste de 244 W. La demande de fond dépasse déjà la limite durant 90 minutes. Le plan ne garantit donc pas le respect de la limite pour tout le site.
2. Utilisez **Exporter les mesures** et **Modifier les tâches → Exporter les tâches** pour obtenir des fichiers remplis. Utilisez les en-têtes CSV ci-dessus sans les traduire. Une journée complète de 24 h est requise, sans les tâches à ajouter. Dans **Pas et format du fichier**, précisez le nombre de minutes par mesure avant l’importation. Chaque ligne indique le début d’un intervalle de 1, 5, 10, 15, 20, 30 ou 60 minutes. Une case vide interdit tout calcul durant cet intervalle. Les moyennes répétées à la minute peuvent masquer des pointes.
3. Réglez la puissance disponible de 1 à 100 000 W et la réserve entre zéro et la puissance moins un watt. Entrez le début proposé de l’arrêt, sa durée en minutes, le premier début permis et la dernière fin permise. Comparez des durées différentes en enregistrant des décisions distinctes.
4. Ajoutez ou importez de 1 à 64 tâches. Chaque tâche porte un identifiant unique de 1 à 64 lettres ASCII, chiffres, tirets ou traits de soulignement. Indiquez la disponibilité, l’échéance, la durée en minutes, la puissance constante en watts et de 1 à 100 points. Une tâche peut finir à l’échéance. Utilisez 24:00 pour la fin de journée. Les fichiers CSV sont en UTF-8 sans guillemets, limités à 128 Kio chacun.
5. **Calculer l’horaire** maximise les points sur une seule machine en conservant l’ordre des tâches retenues. Une tâche peut être écartée. Aucune tâche ne peut être interrompue. En cas d’égalité, le début le plus proche de la proposition est retenu, puis le plus tôt. L’outil réduit ensuite la pointe de puissance pour ces mêmes tâches. Il ne minimise ni la facture ni les délais.
6. Vérifiez les tâches refusées, les échéances et l’énergie. La réserve ne s’applique que pendant les tâches. Le tableau de sensibilité recalcule l’horaire sans réserve, avec la réserve choisie et avec 10 % de la puissance en plus, dans la limite permise. Ces calculs ne prédisent pas la demande. L’énergie indiquée exclut notamment le refroidissement et la veille.
7. Utilisez **Imprimer / PDF**, **Horaire CSV** ou **Enregistrer**. **Ouvrir** vérifie le JSON original et refait le calcul. Conservez séparément le pas des données sources. Si un import échoue, le calcul et les exports CSV sont bloqués. Remplacez le fichier concerné ou rechargez une décision ou un exemple complet. Les commandes ci-dessus permettent de reproduire les résultats et de vérifier les empreintes localement.

Sur les 24 scénarios, l’outil améliore 16 propositions et en égale huit. Les 16 gains exigent plus d’énergie simulée. Sur l’ensemble des scénarios, la somme passe de 54,88 à 62,98 kWh. Sur 504 tâches, 271 sont retenues, toutes à temps. Si les tâches sont recalculées avec la réserve mais que l’arrêt initialement choisi sans réserve est maintenu, le choix d’un nouvel arrêt n’améliore que quatre cas et en égale vingt. Les quatre méthodes exactes concordent. L’essai repose sur deux journées historiques et des files simulées.

La candidature Ω ASSET non signée reste limitée à l’analyse TEST hors ligne. Les attributions et les licences propres à chaque source sont conservées. Aucun droit supplémentaire, agrément externe, contrôle d’équipement, enregistrement monétaire ou revenu n’est établi.
