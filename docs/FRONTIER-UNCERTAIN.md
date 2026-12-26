# FRONTIER Ω · When to wait

**Decision — keep the comparison tool. Do not adopt Guard.** On two separate sets of
42 shifts the strongest alternative by modeled net was Neighbor. Guard kept a
larger buffer at the expense of completed work. It failed both economic tests.
The useful result is a separate, offline way to detect short overloads hidden by
meter averages. [Français](#français) · [Full results](../evidence/frontier-uncertain/summary.json)
· [Prior unfavorable study](FRONTIER-TRACE.md)

## Try it offline

Open **FRONTIER-Omega-Advisor.html** locally. No account, network connection,
model download or machine interface is needed. The packaged example contains
the inputs of the first historical shift. The separate meter example uses a
different week. The examples share no live connection.

1. Select **Risk review**. Check the date, cap, price assumptions and proposed
   stop. Compare **Direct**, **Neighbor** and **Guard** on the same shift.
   Direct and Neighbor keep the proposed time. Guard can move it or decline
   the whole queue. Review the forecast and stress result before the job list.
   The stress case has no assigned probability. Neither it nor the displayed
   margin establishes safe operation.
2. Save the example input files to see the expected columns. For your own
   comparison, replace *all* inputs together. Jobs need unique IDs, requested
   cores and time limits in minutes. History must contain 8–5,000 completed
   observations, oldest first, including failures. Keep outcome fields out
   of the queue. Supply seven consecutive prior days of ten-minute mean W.
   Optional tags must be known beforehand and cover every row of both job
   files. Remove the tags if you cannot justify grouping.
3. Compare simulated admission, postponement and decline. The screen shows
   the mean of hypothetical scenarios **before** planning charges. The study
   below charges elapsed computation and electricity for each policy. The
   selected view controls the schedule, printout and private JSON. Save a JSON
   file to replay it. Its checksum covers the input data and decision. It
   cannot authenticate the author or prove the history was available in time.
4. In **Meter audit**, use one-minute means. Choose one or two limits in whole
   watts. Inspect missed intervals and save the compact CSV. If you only need
   breach detection, keep each block maximum. For total minutes and excess
   energy at specific limits also keep the count and excess at those limits.
   Preserve the original records for minute order or a change of threshold
   that requires new durations. No audit result transfers to a job forecast.

The two earlier views are documented in the [trace](FRONTIER-TRACE.md) and
[known demand](FRONTIER-OPERATIONS.md) guides. Keep private measurements,
tag mappings, schedules and downloads outside public repositories.

## What the test found

Each cell compares Guard with Neighbor, in that order. A clean job finishes
successfully without any modeled time over the limit. Lower active excess can
reflect simply running fewer jobs. The added-seconds measure excludes time
when the background was already over the limit.

| 42 shifts per group | A · 2,500 W | B · 2,200 W |
|---|---:|---:|
| Offers | 1,281 | 1,686 |
| Clean completions | 532 / 626 | 579 / 760 |
| Job energy, kWh | 103.44 / 130.97 | 163.07 / 182.17 |
| Start slip, minutes summed across jobs | 21,079.8 / 38,169.0 | 76,275.1 / 146,357.2 |
| Active seconds above limit | 64,730 / 92,951 | 89,872 / 115,645 |
| Additional seconds above limit | 42,729 / 56,602 | 65,290 / 65,433 |
| Shifts with active excess | 25 / 28 | 27 / 35 |
| Largest modeled shift peak, W | 36,633 / 36,633 | 20,904 / 22,393 |
| Modeled net after planning, CAD | 377.79 / 456.71 | 346.91 / 536.09 |
| Guard's net difference, CAD | −78.92 | −189.18 |
| Weekly wins out of six | 2 | 0 |
| One-sided sign tail | 57/64 | 64/64 |
| Price combinations with a net win | 0/27 | 0/27 |

The gate requires all seven conditions in each group. Guard failed net,
clean completions and weekly consistency in both. Removing the maintenance
fee or planning charges does not change the verdict. In B, the reduction
in newly caused overload was only 143 seconds, even though total active
overload fell by 25,773 seconds. No result establishes physical capacity
protection. The largest modeled powers illustrate the risks of admitting
jobs from a distribution that includes much larger actual allocations.

**Prediction quality matters.** Among the four frozen models, calibrated
90% upper bounds on runtime covered 64.48% in A and 35.94% in B. Their job
power coverage was 80.87% and 72.06%. Background coverage was 83.83% and
89.98%. Even the simple rule missed the runtime target in both groups.
Neighbor gave the lowest job power error in both. A better point forecast
does not make an upper bound reliable. Inspect [model definitions](../qualification/frontier_uncertain/MODEL.md)
and [independent checks](../evidence/frontier-uncertain/diagnostics.json).

### Why the conclusion is limited

The [protocol](../qualification/frontier_uncertain/protocol.json) fixes the
sources, eligibility, cost model and gate. We excluded all 3,304 IDs previously
used and retained empty shifts. The 3,600 fixed training examples finished
before dispatch. Only requests known by the end of their submission day,
group equality and seven preceding complete meter days enter the decision.
Recorded outcomes, execution times, actual power, actual allocations and the
target meter day remain outside the planner. Splitting is by software, with
raw data locally available. Job dates overlap the earlier study. The sources
are the same and submitters can recur. The observations and weekly signs
are dependent. Choosing the highest-net control on each cohort is a demanding
engineering screen and does not establish statistical significance.

Six unchanged #369 policies include an AI-designed yield heuristic and the
locked and flexible scheduling portfolios. Three additional controls use
recent matching jobs, nearest neighbors or cautious upper estimates. Idle
has zero job value and zero decision cost. Guard ranks proposals using
historical success, load and duration, tests a 150 W forecast margin,
and weighs expected value against time spent above capacity in 14 historical
scenarios. It considers a one-hour stop from 10:00 to 14:00 on a half-hour
grid, keeping noon as an option. In the historical test only, job starts
may slip if a predecessor runs late. Work ends at maintenance or 16:00.
Interruptions consume energy. No retry, migration or future demand rescue.

Prices are illustrative Canadian cents. Credit 100 per clean completion,
charge 20 for every other admission, 15 per job kWh, 50 per kW of peak
increase over background per shift, 5 per moved stop, and C$1 per elapsed
planning hour plus 100 W at the scenario tariff. The policy timer covers
parsing through serialized output, including alternative search and validation.
Browser load, private export, engine startup and research overhead are separate.
There is no measured labor, hardware depreciation, maintenance opportunity
cost, real tariff, operating expense ledger or realized return. We cannot
establish after-all-cost savings from this trial.

The [recovery record](../qualification/frontier_uncertain/RECOVERY.md)
preserves the interrupted run and timing limits. The second run uses the
same frozen planner and different timings. Reproduction compares every
forecast, plan, hash and ordering. No new timing replaces the primary sample.
The two groups and all adverse outcomes remain separate.

## A demonstrated use beyond the planner

The [minute audit](../qualification/frontier_uncertain/envelope/README.md)
found that ten-minute averages missed 174 of 361 affected blocks at 2,500 W
and 222 of 451 at 2,200 W on 38 complete days. The two-limit compact CSV
reproduced every block's maximum, duration and excess with 82.10% fewer
uncompressed CSV bytes. Maximum alone is simpler for detection. The last
1,380 minutes available on December 15 are separate. The final 4,380 minutes
of the requested period are unavailable. The initial audit ran before the
planner completed. Its dates never enter the job study.

The [additional test](https://github.com/MontrealAI/CRYPTOGENESIS/commit/7bfafcc683a486d911466cbac03319868cd7c558)
used November 4–5 after the policy trial. We checked 30, 60 and 120 minute
windows aligned to ten-minute boundaries under four constant load additions
at both thresholds. Of 3,312 checks each day, averages falsely cleared 238
and 345 cases. Retained maxima matched all 6,624 answers from one-minute
records. Windows overlap. This identity holds because the maximum of adjacent
block maxima equals the maximum of their union. It requires the same constant
addition throughout and complete, aligned intervals. This rules out a specific
archival error and gives no assurance about instantaneous peaks or a future day.
[Detailed results](../evidence/frontier-uncertain/windows.json)

### Source credit

The PM100 jobs and Home H residential readings come from separate sites and
years. Pairing, capacities, deadlines, prices and energy at job-mean watts
are modeled. The PM100 SWF conversion has 122 more rows than the v3 catalogue.
Equivalence to the original Parquet is unverified. Adaptations under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) retain the creators'
attribution. No endorsement is implied.

- Antici, Ardebili, Bartolini and Kiziltan (2023), [PM100](https://doi.org/10.5281/zenodo.10127767).
  [Conversion, sampling, tags and prior exclusions](../qualification/frontier_uncertain/sources/README.md).
- University of Massachusetts Amherst, Barker et al. (2012), [Smart* Home H](https://traces.cs.umass.edu/docs/traces/smartstar/),
  2017 electrical archive, meter 2. [Original units and sources](../qualification/frontier_trace/data/METERS.md).
  The additional window CSV converts the same channel from kW to W exactly,
  using lines 212,267–215,146 inclusive and retaining nominal times.

## Français

**Décision — conserver l’outil de comparaison. Ne pas déployer Garde.**
Sur deux groupes de 42 quarts, Voisins obtient le meilleur solde simulé.
Garde réduit le temps en activité au-dessus du seuil de 28 221 et 25 773
secondes. En contrepartie, 94 et 181 tâches conformes de moins sont achevées.
Les écarts nets après les coûts modélisés sont de −78,92 et −189,18 CAD.
Aucune des 27 combinaisons de prix par groupe ne donne l’avantage à Garde.
La borne de durée calibrée à 90 % ne couvre que 64,48 % et 35,94 % des tâches.
Les puissances moyennes ne mesurent pas les pointes instantanées.

1. Ouvrez **FRONTIER-Omega-Advisor.html** hors ligne. Choisissez **FR**, puis
   **Analyse du risque**. Comparez Direct, Voisins et Garde. Les deux premiers
   conservent l’heure proposée. Garde peut décaler l’arrêt, reporter ou écarter
   une tâche et laisser le quart inactif. Le solde affiché précède les frais
   de calcul. Consultez le test de charge et les motifs de chaque décision.
2. Remplacez toutes les entrées de démonstration. Fournissez de 8 à 5 000
   observations historiques déjà connues, classées par ordre chronologique,
   les demandes sans leurs résultats et les sept jours complets précédents
   en moyennes de dix minutes. Les étiquettes facultatives doivent être connues
   avant la décision. Gardez privés les fichiers exportés et leurs données.
3. Pour l’audit, importez de 1 à 42 jours complets de mesures à la minute.
   Choisissez un ou deux seuils entiers en watts. Le maximum de chaque bloc
   suffit pour le repérage. Conservez aussi la durée et l’excédent pour
   quantifier les dépassements à ces seuils. Gardez les originaux pour
   retrouver l’ordre des minutes ou réévaluer la durée à un autre seuil.

Sur 38 jours complets, les moyennes ont masqué 174 des 361 blocs touchés à
2 500 W et 222 des 451 blocs à 2 200 W. Le CSV compact occupe 82,10 % moins
d’espace sans compression. La fin de la série est incomplète. Les 4 380
minutes absentes n’ont pas été remplacées. L’audit initial a précédé la fin
de la simulation. Sur deux jours distincts, les maximums ont reproduit les
6 624 vérifications de fenêtres alignées, contre 583 autorisations erronées
avec les moyennes. Les fenêtres se chevauchent. Ces résultats concernent les
archives de moyennes à la minute.

Les identifiants et les dates de mesure sont nouveaux. Les dates de dépôt
recoupent l’étude antérieure. Les mesures résidentielles et les tâches
proviennent de sites distincts. Le coût comprend les échecs, l’énergie,
la pointe supplémentaire, le déplacement de l’arrêt, le temps de calcul et
sa consommation modélisée. Les frais réels du site, la main-d’œuvre et
l’amortissement restent inconnus. Aucune économie réelle démontrée.
Candidature Ω ASSET non signée, non enregistrée, sans commande d’équipement,
droit financier ni changement du réseau. Sources et licence ci-dessus.

## Replay / Vérification

Use a trusted checkout with Python 3.12 and Node 24. The HTML itself needs
neither runtime. Run from the root. Commands are offline. The final two require
Git metadata, including the exact parent files. The PDF is optional and uses
ReportLab 4.4.10 with its supplied Vera fonts. Keep SOURCE_DATE_EPOCH unset.

Utilisez une copie de confiance avec Python 3.12 et Node 24. Le navigateur
seul suffit pour le document HTML. Lancez les commandes depuis la racine.
La création et la vérification du ZIP exigent les métadonnées Git. Le rapport
PDF facultatif utilise ReportLab 4.4.10 et les polices Vera fournies.

```sh
out=$(mktemp -d)
python3 -BS -m qualification.frontier_uncertain.app build "$out/FRONTIER-Omega-Advisor.html"
python3 -BS -m unittest discover -s tests -p 'test_frontier_uncertain*.py' -v
node qualification/frontier_uncertain/check-forecast.cjs
node qualification/frontier_uncertain/meter.check.cjs
python3 -BS -m qualification.frontier_uncertain.experiment reproduce
python3 -BS -m qualification.frontier_uncertain.witness
python3 -BS -m qualification.frontier_uncertain.diagnostics
python3 -BS -m qualification.frontier_uncertain.envelope verify
python3 -BS -m qualification.frontier_uncertain.windows
python3 -B -m qualification.frontier_uncertain.report "$out/FRONTIER-Decision-Report.pdf"
python3 -BS -m qualification.frontier_uncertain.release build "$out/FRONTIER-Advisor-TEST.zip"
python3 -BS -m qualification.frontier_uncertain.release verify "$out/FRONTIER-Advisor-TEST.zip"
```

For a private JSON export or an additional local one-minute CSV run the
following offline commands. Les fichiers restent locaux. La première commande
recalcule la décision. La seconde vérifie les fenêtres de charge historiques.

```sh
python3 -BS -m qualification.frontier_uncertain.replay decision.json
python3 -BS -m qualification.frontier_uncertain.windows --minutes minutes.csv
```

The repeat preserved all 840 calls, including every order and hashed output.
It used 687.06 seconds elapsed, 230.43 seconds child CPU and 77,048 KiB peak
child RSS on this shared host. The interrupted original run lacks aggregate
process accounting. Individual costs are present for all methods. The timing
comparison uses original elapsed, zero, CPU, ten times elapsed and repeat
elapsed. Neighbor wins all five in each cohort. The 5 idle selections in A
correspond to the 5 empty shifts. In B, Guard chose the cautious option 21
times. Partial run timings never replace a completed sample.

**Evidence chain** · [Registration](https://github.com/MontrealAI/CRYPTOGENESIS/commit/3ec7bdf160a6c9a9f9b728fddc45a806b325b5fb)
· [Planner and data](https://github.com/MontrealAI/CRYPTOGENESIS/commit/4fb6e6bcb17e6087b077b514c2250ab5846bdd41)
· [Scoring freeze](https://github.com/MontrealAI/CRYPTOGENESIS/commit/f94eff2d7c07de7eb062809396484a88dd39ef54)
· [Pre-score decisions](https://github.com/MontrealAI/CRYPTOGENESIS/commit/7b803185bde4ff54598cfa10ba03455c2aceb40b)
· [Outcomes](https://github.com/MontrealAI/CRYPTOGENESIS/commit/d75f2990c731fa6dbdb5fff1b12b9181d7805186)

Reproduction success preserves the failed decision gate. Three accounting
implementations use the same inputs. The second Python check expands the grid
to one-second intervals. This is same-host evidence. It confers no outside
attestation, registration, operating authority, economic capture or real SOV.

### Offline browser qualification / Vérification du navigateur

Chromium 158.0.8127.0 and Playwright 1.62.1 ran the offline desktop and
390 px French viewport checks. Import to ready took 28.370 s,
including download 30.221 s. Opening the example took
18.250 s. The 38-day audit through CSV download took
8.688 s. These are single observations on a
busy host. They include automation overhead and give no general latency bound.
Guard, Direct and Neighbor downloaded decisions matched offline recomputation.
All 5,472 compact audit rows matched the Python reference. The test observed
no external requests or page errors. The [earlier attempts](../evidence/frontier-uncertain/browser-attempts.json)
include launch failures, offline-state errors, renderer exits and an interrupted
full-page screenshot. The final test used bounded V8 memory and viewport
screenshots. The harness checked actual downloads. It did not verify a physical
phone, Safari or general browser compatibility.

Les essais locaux sur ordinateur et à une largeur de 390 pixels ont vérifié
les trois décisions exportées et toutes les lignes du CSV compact. Aucune
requête externe ni erreur de page observée lors de l’essai final. Les essais
antérieurs incomplets restent documentés. La compatibilité avec un téléphone
physique et Safari n’est pas établie.

Optional local browser checks with Playwright and a local Chromium binary
available. Pass the first two paths only after building the HTML as above.

```sh
node qualification/frontier_uncertain/browser.cjs "$out/FRONTIER-Omega-Advisor.html" "$out/browser"
```
