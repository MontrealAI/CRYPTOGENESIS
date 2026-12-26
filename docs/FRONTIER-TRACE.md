# FRONTIER Ω · Forecasting the next shift / Prévoir le prochain quart

[English](#english) · [Français](#français) · [CSV](#csv) · [Results / Résultats](#results--résultats) · [Reproduce / Reproduire](#reproduce--reproduire)

**TEST · HOLD** — The schedules are reproducible. Allowing the maintenance stop to move increased time above capacity during work in both trials. The productivity criterion failed.

**TEST · EN ATTENTE** — Les horaires sont reproductibles. Dans les deux essais, la possibilité de déplacer l’arrêt a accru le temps passé au-dessus de la limite en activité. Le critère de productivité a échoué.

## English

### Try the example first

Open **FRONTIER-Omega-Trace.html** from disk in a recent browser with JavaScript enabled. No login, server or model download is required. **Forecast from history** opens first. For jobs whose duration and power you already know, choose **Known loads** and follow the [original planner guide](FRONTIER-OPERATIONS.md).

The example for **2016-02-09** illustrates the risk. Both views schedule all 24 jobs with maintenance from 12:00 to 13:00. The model projects **+379.34¢**. Replaying the same appointments against the withheld records yields **−502.25¢** before planning costs. Only three jobs finish successfully. Just one also stays within capacity. The simulation spends 7,417 seconds over capacity during work. You can compare the [sealed forecast for day 28](../evidence/frontier-trace/week-01.json) with the [scored records](../evidence/frontier-trace/rows.json).

1. Under **Local CSV files**, save the three example files as templates. Replace the jobs, history and meter readings with matching inputs. Use only past jobs with known outcomes. Exclude the proposed jobs from background demand. Replacing just one file leaves the other two in place.
2. Set the shift date, capacity from 151 to 100,000 W and a proposed start from 10:00 to 14:00. One job runs at a time from 08:00 to 16:00, with one mandatory 60-minute stop. The forecast reserves 150 W during work. The model can decline jobs or leave the entire shift idle.
3. Enter whole CAD cents from 0 to 10,000 for each assumption. The example credits 100¢ per successful completion within capacity. It subtracts 20¢ per other admitted job, 15¢ per job kWh and 50¢ per kW added to the shift peak above the background peak. Declined jobs earn and cost zero. The displayed estimate excludes planning costs. It cannot predict a bill.
4. Choose **Plan shift**. Compare **FRONTIER** and **Locked control** on the same inputs. The control holds the time selected by the submission-order scheduler and reconsiders which jobs to admit. It can differ from noon. FRONTIER also considers the proposal and flexible times. The highest estimated mean wins, with ties favoring the control and then the proposal. When you change the proposal, noon remains a separate reference.
5. Read the warning and stress counts before the projected net. Review the date, selected method, job margins, declined jobs and past success counts. **Schedule CSV** leaves the time and margin blank for declined jobs. **Save decision** and **Print / PDF** use the displayed method. Save each view separately. Edits clear the result. Replace every failed upload with a valid file of the same kind, then plan again. **Restore example** discards edits and returns to FRONTIER.

**Keep exports private.** Decision JSON contains all three input files. The PDF and CSVs may identify jobs. Use pseudonyms, keep IDs as text in spreadsheets and keep private exports out of Git. Preserve the original JSON bytes for local replay. A checksum can detect a change against an independent copy. It cannot authenticate the person who made a plan.

### Interpret the forecast

The model groups past jobs by requested cores rounded up to a power of two and by requested limit (up to 60, 61–120 or over 120 minutes). With fewer than eight matches it uses the core group alone, then all history. The limit is a matching feature. The common shift cutoff determines when work must end.

The planner compares submission order, shortest predicted runtime first, three variations of predicted yield per minute, and no work. Each uses the same shift constraints. Exact scheduling inside a chosen order does not establish a globally optimal forecast. Two historical draws for each of seven prior meter days give 14 scenarios. Ranking and estimating on those same scenarios can reward chance matches.

The stress test keeps appointments fixed and combines the historical 90th percentiles of duration and job power with the maximum background for each time slot. Durations are capped at 480 minutes. It assumes jobs would otherwise succeed. An overrun delays the next start. Maintenance and 16:00 cut work short without retries. The stress counts have no assigned probability. A positive forecast margin cannot rule out an overload.

This unsigned, valueless TEST is advisory only. It cannot operate equipment, authorize production, issue assets, determine ownership or activate SOV. The study establishes no revenue, tariff savings or entitlement. Protected Genesis and launch authority remain unchanged.

## Français

### Essayer d’abord l’exemple

Ouvrez **FRONTIER-Omega-Trace.html** depuis le disque dans un navigateur récent avec JavaScript activé. Aucun compte, serveur ou téléchargement de modèle n’est nécessaire. Sélectionnez **FR**. L’onglet **Prévisions sur historique** s’ouvre par défaut. Si vous connaissez la durée et la puissance des tâches, choisissez **Charges connues** et consultez le [guide de l’outil d’origine](FRONTIER-OPERATIONS.md#français).

L’exemple du **2016-02-09** illustre le risque. Les deux modes prévoient les 24 tâches et un arrêt de 12:00 à 13:00. Le solde prévu est de **+379,34 ¢**. La simulation des mêmes créneaux avec les données réservées à l’évaluation donne **−502,25 ¢** avant les frais de calcul. Trois tâches réussissent. Une seule respecte aussi la limite de puissance. Le dépassement en activité dure 7 417 secondes. Comparez la [prévision du jour 28](../evidence/frontier-trace/week-01.json) aux [résultats calculés](../evidence/frontier-trace/rows.json).

1. Dans **Fichiers CSV locaux**, exportez les trois exemples comme modèles. Remplacez les tâches, l’historique et les relevés par des données cohérentes. Utilisez uniquement des tâches passées dont le résultat est connu. Excluez les tâches proposées de la demande de fond. Importer un fichier laisse les deux autres en place.
2. Indiquez la date du quart, une puissance de 151 à 100 000 W et un début d’arrêt de 10:00 à 14:00. Une seule tâche s’exécute à la fois de 08:00 à 16:00, avec un arrêt obligatoire de 60 minutes. Le modèle prévoit une réserve de 150 W en activité. Il peut écarter certaines tâches ou n’en retenir aucune.
3. Indiquez des montants fictifs de 0 à 10 000 cents CA entiers. L’exemple crédite 100 ¢ par tâche réussie sans dépassement. Il déduit 20 ¢ par autre tâche admise, 15 ¢ par kWh de tâche et 50 ¢ par kW ajouté à la pointe du quart au-delà de celle du fond. Les tâches écartées ne comptent pas. Le solde affiché exclut les coûts de planification et ne prédit aucune facture.
4. Cliquez sur **Planifier**. Comparez **FRONTIER** et **Témoin à heure fixe** avec les mêmes données. Le témoin conserve l’heure retenue selon l’ordre de soumission et réévalue les admissions. Cette heure peut différer de midi. FRONTIER considère aussi votre proposition et les horaires flexibles. La meilleure moyenne l’emporte. À égalité, priorité au témoin, puis à la proposition. Si vous changez l’heure proposée, midi reste un repère distinct.
5. Lisez l’avertissement et les résultats du test de charge avant le solde prévu. Vérifiez la date, la méthode, les marges, les refus et les réussites passées. **Horaire CSV** laisse les heures et la marge vides pour les tâches écartées. **Enregistrer** et **Imprimer / PDF** utilisent la méthode affichée. Conservez les deux versions séparément. Une modification efface le résultat. Remplacez chaque importation en échec par un fichier valide du même type, puis relancez le calcul. **Réinitialiser** efface les modifications et rétablit l’exemple FRONTIER.

**Gardez les exports confidentiels.** Le JSON contient les trois fichiers d’entrée. Les PDF et CSV peuvent identifier des tâches. Utilisez des pseudonymes, importez les identifiants comme texte dans un tableur et ne versez aucun export privé dans Git. Conservez le JSON original pour la vérification locale. Une empreinte permet la comparaison avec une copie indépendante. Elle ne prouve pas l’identité de l’auteur.

### Interpréter les prévisions

Le modèle regroupe les tâches par nombre de cœurs demandé, arrondi à la puissance de deux supérieure ou égale, et par limite demandée (jusqu’à 60, de 61 à 120 ou plus de 120 minutes). Sous huit observations, il utilise le groupe de cœurs seul, puis tout l’historique. La limite demandée sert au rapprochement. La fin du quart impose l’échéance commune.

Le calcul compare l’ordre de soumission, les durées prévues les plus courtes en premier, trois variantes du rendement prévu par minute et l’option de ne rien exécuter. Chaque règle respecte les mêmes contraintes. Un horaire exact pour un ordre donné ne garantit pas une prévision optimale. Deux tirages par jour sur sept jours de relevés donnent 14 scénarios. Choisir et évaluer sur ces mêmes scénarios peut favoriser un résultat fortuit.

Le test de charge conserve les créneaux et combine les 90es centiles historiques de durée et de puissance avec le maximum de fond de chaque tranche. Les durées sont plafonnées à 480 minutes. Le test suppose la réussite hors interruption. Un retard décale le début suivant. L’entretien et la fin du quart interrompent le travail sans reprise. Aucune probabilité n’est attribuée au scénario. Une marge prévue positive n’exclut pas un dépassement.

Ce TEST non signé, sans valeur financière, sert uniquement à l’analyse. Il ne commande aucun équipement, n’autorise aucune exploitation, n’émet aucun actif, n’établit aucun droit de propriété et n’active aucun SOV. L’étude ne démontre ni revenu ni économie sur facture. La Genèse protégée et les pouvoirs de lancement demeurent inchangés.

## CSV

Use exactly these headers. Each UTF-8 file must be smaller than 512 KiB. Use comma separators, unquoted fields, whole numbers and no blank cells. IDs must be unique across both job files. Use 1–48 ASCII letters, digits, underscores or hyphens, with no initial hyphen.

Respectez exactement ces en-têtes. Chaque fichier UTF-8 doit faire moins de 512 Kio. Utilisez des virgules, des champs sans guillemets, des nombres entiers et aucune case vide. Les identifiants doivent être uniques entre les deux fichiers de tâches. Utilisez de 1 à 48 lettres ASCII, chiffres, tirets bas ou traits d’union, sans trait d’union initial.

| File / Fichier | Exact header / En-tête exact | Rows / Lignes |
| --- | --- | ---: |
| Jobs / Tâches | `id,cores,limit` | 1–64 |
| History / Historique | `id,cores,limit,seconds,watts,status,allocated` | 8–5000 |
| Meter / Compteur | `date,time,watts` | 1008 |

| Field / Champ | Meaning / Sens | Range / Plage |
| --- | --- | --- |
| `cores` | Requested cores / Cœurs demandés | 1–32768 |
| `limit` | Requested minutes / Minutes demandées | 1–1440 |
| `seconds` | Observed runtime / Durée observée en secondes | 1–604800 |
| History `watts` | Mean job W / Puissance moyenne de la tâche en W | 1–100000 |
| `status` | Success / Réussite · Cancelled / Annulée · Other / Autre | 1 · 5 · 0 |
| `allocated` | Allocated cores / Cœurs attribués | 1–65536 |
| Meter `watts` | Mean background W / Puissance moyenne de fond en W | 0–1000000 |

**Meter.** Supply the seven complete dates immediately before the shift, oldest first. Use `YYYY-MM-DD` and `HH:MM`. Each day needs 144 ten-minute interval starts from `00:00` to `23:50`. Missing, duplicate or out-of-order slots fail. For the example use February 2–8, 2016. Exclude February 9.

**Compteur.** Indiquez les sept dates complètes précédant immédiatement le quart, de la plus ancienne à la plus récente. Formats `AAAA-MM-JJ` et `HH:MM`. Chaque jour exige 144 débuts de tranche de dix minutes de `00:00` à `23:50`. Les lacunes, doublons et inversions sont refusés. Pour l’exemple, incluez du 2 au 8 février 2016 et excluez le 9.

## Results / Résultats

[Protocol / Protocole](../qualification/frontier_trace/protocol.json) · [Plans](../evidence/frontier-trace/seal.json) · [Scores](../evidence/frontier-trace/rows.json) · [Summary / Synthèse](../evidence/frontier-trace/summary.json)

Each cell with a pair reads **FRONTIER / locked**. Differences are FRONTIER minus locked, over the entire cohort. The dates identify the background series.

Chaque paire se lit **FRONTIER / témoin**. Les écarts correspondent à FRONTIER moins le témoin sur l’ensemble de la série. Les dates désignent le profil de fond.

| Measure / Mesure | Belgium / Belgique | Home H / Maison H |
| --- | ---: | ---: |
| Dates · YYYY-MM-DD / AAAA-MM-JJ | 2016-02-09 → 2016-05-02 | 2016-06-17 → 2016-07-28 |
| Shifts / Quarts | 84 | 42 |
| Jobs offered / Tâches soumises | 1,735 | 930 |
| Different stops / Arrêts différents | 16 | 3 |
| Admitted / Admises | 1,466 / 1,486 | 828 / 833 |
| Successful within capacity / Réussies sans dépassement | 690 / 692 | 469 / 469 |
| Active overload, seconds / Dépassement en activité, secondes | 164,829 / 159,501 | 74,186 / 72,477 |
| Difference, active overload / Écart en activité | **+5,328 s** | **+1,709 s** |
| Difference, newly caused overload / Écart des dépassements ajoutés | +5,079 s | −98 s |
| Modeled net difference after compute / Écart du solde simulé après calcul | **−C$0.63** | **+C$0.20** |
| Weekly wins / ties / losses · Semaines gagnées / nulles / perdues | 5 / 3 / 4 | 1 / 4 / 1 |
| One-sided sign tail / Probabilité unilatérale du test des signes | 0.50 | 0.75 |
| Higher net across fixed-plan price tests / Solde supérieur à plans fixes | 7 / 27 | 18 / 27 |
| Median planning time / Temps médian de planification | 272.9 / 151.4 ms | 122.7 / 77.5 ms |

**Decision.** Both groups had to beat the locked control, shortest-first, submission order and predicted yield after computation, show no increase in active overload against the control, and reach a weekly sign tail below 0.05. Neither group passed. Active overload includes seconds when background already exceeds capacity. Newly caused overload counts only crossings attributable to the added job. Home H illustrates why the distinction matters.

Keeping noon fixed and reselecting the work beat FRONTIER by C$10.63 in Belgium and trailed by C$3.60 at Home H under the illustrative prices. The weekly sign calculation excludes timing and drops tied weeks. Consecutive weeks share training data and adjacent days use overlapping meter histories. These comparisons cannot establish independent site effects. The 27 price combinations revalue the same schedules. Changing a price in the app can also change the schedule.

**Décision.** Dans les deux groupes, FRONTIER devait dépasser le témoin, les tâches courtes en premier, l’ordre de soumission et le rendement prévu après coût du calcul. Il fallait aussi ne pas augmenter le dépassement en activité par rapport au témoin et obtenir une probabilité unilatérale inférieure à 0,05 sur les semaines. Aucun groupe n’a satisfait à tous les critères. Le dépassement en activité inclut les secondes où le fond dépasse déjà la limite. Le dépassement ajouté compte uniquement les franchissements dus à la tâche. Le cas de la maison H illustre la différence.

Avec les prix fictifs, fixer l’arrêt à midi et réévaluer les admissions devance FRONTIER de 10,63 $ CA en Belgique et lui cède 3,60 $ CA à la maison H. Le test hebdomadaire exclut le coût de calcul et les semaines à égalité. Les semaines partagent les données d’apprentissage et les historiques de demande de jours voisins se chevauchent. Ces comparaisons ne démontrent pas d’effets indépendants entre sites. Les 27 combinaisons de prix réévaluent les mêmes horaires. Dans l’application, un changement de prix peut aussi modifier l’horaire.

### Separate transfer week / Semaine de transfert distincte

[Preregistration / Préenregistrement](https://github.com/MontrealAI/CRYPTOGENESIS/commit/6bca40ab52aace13f8a3e7ba78a3425cb4d044fa) · [42 plans before scoring / 42 plans avant évaluation](https://github.com/MontrealAI/CRYPTOGENESIS/commit/7e115e0ae0f955b2efc3fd8ff499bfe4a7dd944b)

The [follow-up protocol](../qualification/frontier_trace/WEEK.md) asked a different question. Could the **locked control** improve on **submission order** on 130 new offers? Both achieved 50 successful completions within capacity. The locked control scored C$0.51 less after compute, used 1.76 more modeled job kWh and spent 6,847 more seconds over capacity during work. Only one of four criteria passed. The [42 plans and outcomes](../evidence/frontier-trace/transfer/) remain separate from the first study.

Le [protocole de suivi](../qualification/frontier_trace/WEEK.md) pose une autre question. Le **témoin à heure fixe** peut-il faire mieux que **l’ordre de soumission** sur 130 nouvelles demandes ? Les deux obtiennent 50 réussites sans dépassement. Pour le témoin, le solde simulé après calcul baisse de 0,51 $ CA, l’énergie des tâches augmente de 1,76 kWh et le dépassement en activité s’allonge de 6 847 secondes. Un seul des quatre critères est satisfait. Les [42 plans et leurs résultats](../evidence/frontier-trace/transfer/) restent distincts de la première étude.

### Data and limits / Données et limites

- [PM100 records and attribution / Tâches et attribution](../qualification/frontier_trace/data/ATTRIBUTION.md) · [Pinned SWF / Fichier SWF retenu](../qualification/frontier_trace/data/provenance.json)
- [Meter sources and conversions / Sources des relevés et conversions](../qualification/frontier_trace/data/METERS.md) · [SHA-256](../qualification/frontier_trace/data/meters.json)
- [PM100 v3](https://doi.org/10.5281/zenodo.10127767) · [UCI Appliances](https://doi.org/10.24432/C5VC8G) · [UMass Smart*](https://traces.cs.umass.edu/docs/traces/smartstar/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

The data publishers specify CC BY 4.0. When sharing the extracts, preserve the credits, links to the sources and licence, and descriptions of the changes. The [wallet MIT licence](WALLET-LICENCE.md) covers only MONTREAL.AI’s original contributions in the files and directories it lists. This TEST package grants no new software licence.

Les éditeurs des données indiquent la licence CC BY 4.0. Si vous partagez les extraits, conservez les crédits, les liens vers les sources et la licence ainsi que la description des modifications. La [licence MIT du portefeuille](WALLET-LICENCE.md) couvre uniquement les contributions originales de MONTREAL.AI dans les fichiers et répertoires énumérés. Cette archive TEST n’accorde aucune nouvelle licence logicielle.

The SWF conversion cites PM100 v3. Its 231,238 rows differ from the catalogue's 231,116 jobs. Original Parquet equivalence and the requested v1.0 remain unverified. ADRENALIN v1.0 metadata was available, but the archive was inaccessible and none of its readings were used. The study pairs historical HPC jobs with independent household data. There is no claim of co-location or clock alignment. Mean job watts and ten-minute readings can hide peaks.

The fixed history contains 509 earlier jobs. Each evaluation uses up to 24 offers from the preceding relative day and the seven prior meter days. The planner receives no outcomes for those offers or target-day demand. The second cohort uses later jobs and a different meter. Five empty shifts remain in the first cohort. Replaying the study cannot create fresh held-out data.

La conversion SWF cite PM100 v3. Ses 231 238 lignes diffèrent des 231 116 tâches du catalogue. L’équivalence avec le Parquet d’origine et la version 1.0 demandée reste à vérifier. Les métadonnées d’ADRENALIN v1.0 étaient disponibles, mais l’archive était inaccessible. Aucun de ses relevés n’a servi. L’étude associe des calculs haute performance historiques à des profils résidentiels indépendants, sans supposer un lieu ni une horloge communs. Les moyennes par tâche et par dix minutes peuvent masquer des pointes.

L’historique fixe contient 509 tâches antérieures. Chaque évaluation utilise jusqu’à 24 demandes du jour relatif précédent et les sept jours de relevés antérieurs. Le planificateur ne reçoit ni le résultat des demandes ni la consommation du jour visé. Le second groupe utilise des tâches ultérieures et un autre compteur. Les cinq quarts vides du premier groupe sont conservés. Rejouer l’étude ne crée pas de nouvelles données réservées à l’évaluation.

### Cost and scope / Coûts et portée

The [planning receipt](../evidence/frontier-trace/seal.json) records 97.07 s elapsed for the full batch, 39.32 s of child CPU and 1.90 s of Python CPU. [Scoring](../evidence/frontier-trace/cost.json) took another 6.24 s elapsed. The comparison uses each method’s measured time from request parsing through serialization, with an illustrative C$1 per elapsed hour. Runtime startup, source acquisition, operator time and planning electricity are outside that charge. Incremental spending was **C$0**. The figures do not establish a complete operating cost.

Le [relevé de planification](../evidence/frontier-trace/seal.json) indique 97,07 s écoulées pour le lot complet, 39,32 s de processeur pour le processus enfant et 1,90 s pour Python. L’[évaluation](../evidence/frontier-trace/cost.json) a pris 6,24 s de plus. La comparaison applique un tarif fictif de 1 $ CA par heure écoulée, du décodage de la demande à l’encodage du résultat de chaque méthode. Ce coût exclut le démarrage, la collecte, le travail humain et l’électricité du calcul. Dépense supplémentaire de **0 $ CA**. Le coût d’exploitation total demeure inconnu.

## Reproduce / Reproduire

The four Git revisions separate the experimental design, frozen implementation, decisions recorded before scoring and outcomes. The [separate follow-up week](../qualification/frontier_trace/WEEK.md) has its own question and cannot change this study’s result.

Les quatre révisions Git distinguent le protocole, le code figé, les décisions enregistrées avant évaluation et les résultats. La [semaine de suivi distincte](../qualification/frontier_trace/WEEK.md) répond à sa propre question et ne modifie pas ce verdict.

| Stage / Étape | Git commit / Révision Git |
| --- | --- |
| Preregistration / Préenregistrement | [ee3933742e96c054ecf413e417ddefd9e8417b85](https://github.com/MontrealAI/CRYPTOGENESIS/commit/ee3933742e96c054ecf413e417ddefd9e8417b85) |
| Implementation freeze / Gel du code | [3fd2adebfac024ae432719cfaa4477f7bbdf5614](https://github.com/MontrealAI/CRYPTOGENESIS/commit/3fd2adebfac024ae432719cfaa4477f7bbdf5614) |
| Plans before scoring / Plans avant évaluation | [f393dcace2a04b17b3ff4ea85f646ada9dcc2dbc](https://github.com/MontrealAI/CRYPTOGENESIS/commit/f393dcace2a04b17b3ff4ea85f646ada9dcc2dbc) |
| Outcomes / Résultats | [33f15406c95d835d518235f0318c1ef1747be567](https://github.com/MontrealAI/CRYPTOGENESIS/commit/33f15406c95d835d518235f0318c1ef1747be567) |

Use a trusted, clean checkout of the **release revision** for the following commands. Start in the repository root on Linux with Python 3.12 and Node.js 24 available locally. The older study commits precede the application. All steps below are local. No GitHub Actions job, API credential or payment is required.

Exécutez ces commandes depuis la racine d’une copie propre et fiable de la **révision de diffusion**, sous Linux avec Python 3.12 et Node.js 24 déjà disponibles. Les révisions antérieures de l’étude précèdent l’application. Tout s’exécute localement, sans tâche GitHub Actions, identifiant d’API ou paiement.

### Application and private export / Application et export privé

~~~sh
out=$(mktemp -d)
python3 -BS -m qualification.frontier_trace.app build "$out/FRONTIER-Omega-Trace.html"
~~~

Open the generated HTML locally. Save either forecast view and substitute its actual path in the next command. Replay checks the original canonical JSON, its checksum, the full Node decision and an independent Python reconstruction of the selected schedule. It has no future execution data for a private request.

Ouvrez le HTML localement. Enregistrez l’un ou l’autre plan, puis remplacez le chemin ci-dessous par celui du fichier obtenu. La vérification contrôle le JSON canonique original, son empreinte, la décision Node complète et une reconstruction indépendante de l’horaire en Python. Elle ne connaît aucun résultat futur d’une demande privée.

~~~sh
python3 -BS -m qualification.frontier_trace.app replay /path/to/decision.json
~~~

### Frozen study / Étude figée

~~~sh
python3 -BS -m unittest discover -s tests -p 'test_frontier_trace*.py'
node qualification/frontier_trace/check.cjs
python3 -BS -m qualification.frontier_trace.trial verify
python3 -BS -m qualification.frontier_trace.trial reproduce
python3 -BS -m qualification.frontier_trace.verify
python3 -BS -m qualification.frontier_trace.week reproduce
~~~

`trial verify` checks the pinned inputs and rescoring. `trial reproduce` first regenerates the plans, excluding fresh timing observations from the equality check. The published timings stay in the archived cost comparison. The separate `verify` module reconstructs the chosen forecasts, schedules and scenario values in Python. Expected [replay](../evidence/frontier-trace/reproduced.json) and [Python checks](../evidence/frontier-trace/verification.json) cover **756 plans, 14,471 appointments and 10,584 projections**. A successful replay reports `status: PASS` with `gate: false`. The separate `week reproduce` check expects `passed: false` for the transfer criterion.

`trial verify` contrôle les entrées et le recalcul des résultats. `trial reproduce` régénère d’abord les plans, sans exiger les mêmes temps d’exécution. La comparaison archivée conserve les temps publiés. Le module distinct `verify` reconstitue en Python les prévisions, horaires et valeurs des scénarios retenus. Les contrôles portent sur **756 plans, 14 471 créneaux et 10 584 projections**. Une reproduction réussie indique `status: PASS` et `gate: false`. Le contrôle distinct `week reproduce` doit indiquer `passed: false` pour le critère de transfert.

For fresh measurements in a new folder, use the same shell and output directory as above. Each run keeps the original split. For source-level checks, see [PM100](../qualification/frontier_trace/data/ATTRIBUTION.md#reproduction) and [meters](../qualification/frontier_trace/data/METERS.md#verify-the-conversion).

Pour refaire les mesures, conservez le terminal et le dossier temporaire créés ci-dessus. Le découpage initial reste inchangé. Les contrôles des fichiers d’origine sont décrits pour [PM100](../qualification/frontier_trace/data/ATTRIBUTION.md#reproduction) et les [compteurs](../qualification/frontier_trace/data/METERS.md#verify-the-conversion).

~~~sh
python3 -BS -m qualification.frontier_trace.trial plan "$out/plans" "$(git rev-parse HEAD)"
python3 -BS -m qualification.frontier_trace.trial score "$out/scores" --folder "$out/plans"
~~~

### Browser and PDF / Navigateur et PDF

The optional browser test uses local Playwright and Chromium. Set `CHROMIUM` to the executable path if necessary. The [recorded run](../evidence/frontier-trace/browser.json) saw no external requests or page errors. Importing three CSVs through display and export readiness took 1.09 s on that host. The eight-page bilingual PDF uses ReportLab 4.4.10 with its Vera fonts and `SOURCE_DATE_EPOCH` unset.

Le test facultatif utilise Playwright et Chromium locaux. Au besoin, définissez `CHROMIUM` avec le chemin de l’exécutable. L’[essai enregistré](../evidence/frontier-trace/browser.json) ne relève aucune requête externe ni erreur de page. L’importation des trois CSV jusqu’à l’affichage et à la disponibilité de l’export a pris 1,09 s sur cet hôte. Le rapport bilingue de huit pages utilise ReportLab 4.4.10 et ses polices Vera, sans définir `SOURCE_DATE_EPOCH`.

~~~sh
node qualification/frontier_trace/browser.cjs "$out/FRONTIER-Omega-Trace.html" "$out/browser"
python3 -BS -m qualification.frontier_trace.app replay "$out/browser/decision.json"
python3 -BS -m qualification.frontier_trace.app replay "$out/browser/control.json"
python3 -B -m qualification.frontier_trace.report "$out/study.pdf"
~~~

### Unsigned TEST archive / Archive TEST non signée

`INVENTORY.json` records the packaged source and evidence hashes. `OMEGA-ASSET.json` describes an unregistered candidate linked to the preceding release. Its productivity gate remains on HOLD and it grants no operational authority. Use `build` for a new ZIP. To check an existing ZIP, run only `verify` from a separate trusted checkout of the same revision. Compare the reported digest to an independently obtained record. A match proves reproducibility against that checkout and leaves the productivity decision on **HOLD**.

`INVENTORY.json` répertorie les empreintes des sources et des preuves. `OMEGA-ASSET.json` décrit une candidature non enregistrée liée à la version précédente. Sa qualification de productivité reste en attente et ne confère aucun pouvoir d’exploitation. Utilisez `build` pour une nouvelle archive. Pour vérifier une archive existante, exécutez uniquement `verify` depuis une autre copie fiable de la même révision. Comparez l’empreinte à un relevé obtenu indépendamment. La concordance démontre la reproductibilité depuis cette révision. La décision de productivité reste **EN ATTENTE**.

~~~sh
python3 -BS -m qualification.frontier_trace.release build FRONTIER-Trace-TEST.zip
python3 -BS -m qualification.frontier_trace.release verify FRONTIER-Trace-TEST.zip
~~~

### Verify the separate week and the two outputs / Vérifier la semaine distincte et les deux fichiers

With the original SWF and Home H archives, the following optional check recreates the 130 offers, execution labels and 1,008 new intervals (Home H source lines 71,147–81,226). It uses the same notice and transformation as the earlier Home H excerpt. The [output manifest](../evidence/frontier-trace/outputs.json) pins the offline application, the generated PDF and its generator. Regenerate the PDF with the recorded dependency to check the original bytes.

Avec le SWF et l’archive de la maison H d’origine, ce contrôle facultatif reconstitue les 130 demandes, les résultats et les 1 008 intervalles supplémentaires (lignes 71 147 à 81 226 du fichier de la maison H). Les mêmes crédits et transformations s’appliquent. Le [manifeste des fichiers](../evidence/frontier-trace/outputs.json) identifie l’application, le PDF et son générateur. Pour vérifier les octets d’origine, régénérez le PDF avec la version indiquée de la bibliothèque.

~~~sh
python3 -BS -m qualification.frontier_trace.week sources --swf /path/to/PM100.swf --home /path/to/HomeH.tar.gz
sha256sum "$out/FRONTIER-Omega-Trace.html" "$out/study.pdf"
~~~
