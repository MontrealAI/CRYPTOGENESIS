# FRONTIER Ω ALPHA × FAST TAKEOFF Ω

[English](#english) · [Français](#français) · [Inputs / Entrées](live.json) · [Decisions / Décisions](approvals.json) · [Results / Résultats](results.json)

## Reproduction · Reproduction

Node 24.24.0, standard library only. Run from this folder. For a clean check, direct the rebuilt results to a new file. The two sample input files are empty of admitted changes. Run once on any platform preserving LF. Tests compare the uncompressed UTF-8 bytes.

Node 24.24.0 et sa bibliothèque standard suffisent. À partir de ce dossier, choisissez un nouveau fichier pour les résultats. Les deux fichiers fournis ne contiennent aucune modification admise. Préservez les fins de ligne LF sur toutes les plateformes. Le contrôle porte sur les octets UTF-8 décompressés.

```sh
node build.js
node references.js
node run.js --input live.json --approvals approvals.json --output replay.json
node tests.js replay.json
cmp results.json replay.json
```

To check an independently downloaded copy, point V1 at the extracted v1 research directory or its parent. Optional CSV exports write two compressed traces per case, including the original controls. Preserve earlier versions by choosing a fresh directory for each accepted review.

Pour vérifier une copie téléchargée séparément, définissez V1 comme le dossier de recherche de la version 1 décompressée ou son dossier parent. L’option d’exportation produit deux séries comprimées par cas, y compris les témoins. Conservez les résultats de chaque révision dans un nouveau dossier.

```sh
V1=/path/to/v1 node references.js
V1=/path/to/v1 node run.js --input live.json --approvals approvals.json --output replay.json --export traces
```

## English

### What crosses the boundary

[Three unmodified modules](frozen/) reproduce [the published model](https://github.com/MontrealAI/CRYPTOGENESIS/tree/2c553ece45f5c2dff5143faf92b51e552d0cbd41/research/millennium_fast/v1/research). [build.js](build.js) checks every source digest and every fixed insertion point in the dated [adapters](adapted/). It compares the generated code byte for byte before an experiment can run. No input is interpreted as code. The unmodified FAST reference and a separate replay through the adapters with an empty change set produce the same first-century and millennium CSV digests.

The model runs from January 2027 through December 3026. Months 0–1,199 are computed once per scenario, including procurement and account balances. The millennium consumes those same row objects. Projecting its first 1,200 rows onto the original ordered columns must recover every byte of the century stream. The successor refunds the last dispute once in January 2127. The final refund is provided separately as **refund**, with no extra sale. Every run checks conserved 10¹⁸ atoms, fixed aggregate USD, signed net, allocated and retained shares, sequential sales ranges, disputes, energy, ore and annual totals. There is no exchange rate, actual business income, new native signature or real authorization here.

The dated baseline is **unchanged**. [anchors.json](anchors.json) binds all ten original paths and both FAST encoding controls. [references.js](references.js) reruns all twelve. The two constrained references follow the existing [77-signature measurement](https://github.com/MontrealAI/CRYPTOGENESIS/blob/2af566cc87ff84e1c6da6277ca7d4a9d0d625882/research/century_fast/v1/Verification.md). With short labels, 77 signatures require 2,097,626 bytes, 474 over the 2,097,152-byte object limit. Passing this test alone does not prove an entire block fits. No quorum is weakened.

### Admission contract

Supply a version, asOf in ISO civil dates, mode and a list of changes. Each change carries a unique id, one parameter, an absolute integer value, an effective month in YYYY-MM, an optional exclusive until month and one or more evidence IDs. Overlapping changes to the same parameter are rejected. Outside a stated interval, the reference coefficient resumes. Purchases, outstanding obligations and learning already realized persist. Without until, the change runs to the end. Only use that option when the evidence and applicable decision warrant persistence.

The approvals file must have the exact same version and one individually matching record per change. Every record contains **change** (the entire input object for that change), **reviewed** (ISO date no later than the evidence cut-off or first affected day), **scope** (the same parameter), and four true decisions **direct**, **independent**, **measured**, **authorized**. These assertions are supplied by a trusted upstream review. The engine can reject mismatches and omissions. It cannot authenticate reviewers, infer measurement validity from a link or sign an admission. Protect the review register separately. The example in [tests.js](tests.js) is a synthetic interface test only.

An entry is a **whole-service coefficient**, in basis points relative to 10,000. For a narrow task covering fraction s with throughput multiplier g under comparable conditions, an illustrative transfer is ceil(10,000 × (1 − s + s/g)). A measured g alone gives no authority to assume s. If s is unknown, the released reference makes no change. Changes are supported in the engineering test range 1,000–30,000 basis points. This is an input validation domain, with no statistical significance. Do not enter unmeasured demand, theoretical opportunity as income or a component benchmark as an economy-wide cost reduction.

| Field / Champ | Effect / Effet |
| --- | --- |
| computeBps | Compute burden per service and target stock / Charge de calcul par prestation et capacité cible |
| energyBps | Pre-2127 service energy index, then kWh per attempt / Indice énergétique avant 2127, puis kWh par tentative |
| manufacturingBps | Factory burden per service and plant orders / Charge de fabrication par prestation et commandes d’installations |
| costBps | Paid variable cost and estimated marginal savings / Coût variable payé et économies marginales prévues |
| opportunityBps | Eligible order pool, once per month / Ensemble des commandes admissibles, une fois par mois |
| demandBps | Budget and cohort participation, limited by opportunity and cash / Budget et participation, dans les limites des débouchés et des fonds |
| agiMonth, asiMonth | Explicit conditional milestone offsets, January 2027 = 0 / Mois hypothétique de transition, janvier 2027 = 0 |

**live** only permits approved resource, cost and market coefficients with the original transport assumption. Timeline offsets require an explicitly reviewed **conditional** input, both events in order within the first century and a start no later than either the old or new event. The modeling date is always hypothetical. **stress** is reserved for the separately identified [experiments](stress.json). The file-input interface refuses it as a review mode. The optional **frame** setting is **none**, **monthly** (reassess the encoding each month) or **persistent** (remain stopped after the first refusal). The latter two are counterfactuals. Neither marks a live system as available. Nothing here reads private records or schedules another watch.

### How to read the output

**century** and **millennium** each carry a SHA-256 of the entire uncompressed CSV and cumulative metrics. **delta** subtracts the matched FAST reference. **cash** is a closing stock. **verified** counts months with verification available. **onchain** counts accepted instructions. **transactions** counts bundled transactions. The financial measures use hypothetical integer US dollars. **series** uses every year through 2126 and each tenth year thereafter. Its annual fields describe only that named year. **pairedEffects** isolates timing at a fixed encoding constraint and the encoding constraint at fixed earlier timing. **identity** includes the sorted input digest, review digest and the projected first-century hash.

1. **xeon-offline-transfer** assumes one quarter of computation can transfer the throughput ratio 1,916.74 / 1,229.56 for one year. It rounds the burden up to 9,104 basis points. This is an unverified transfer of a narrow reported benchmark. The first century has 5,489,994 more settled instructions. The millennium has 24,502,253 fewer despite a positive net difference. Earlier spending changes later capacity and remaining funds. Compare the [current-peer alternative](../context/peer.js).
2. **energy-headwind** raises the energy requirement 12% from 2027 through 2039. Capital timing absorbs the shock in this case. Total net is unchanged and the attributed on-chain share shifts by US$1,635. A null effect is retained.
3. **earlier** uses the inherited February 2027 and March 2028 hypotheses. Its first century exactly matches the earlier reference. Its successor retains FAST research pace 100 instead of the original earlier scenario’s 135 to isolate timing. Its full digest therefore differs intentionally.
4. **earlier-monthly** adds the present size veto to those dates. The first overrun moves from December to July 2035. Under the monthly check, earlier timing adds US$50,022,667,324 to cumulative net but loses 12 months of verification. The large modeled contraction depends on verification being shared across delivery channels. It is not a measured economy-wide loss.

## Français

### D’un siècle à l’autre

[Les trois modules d’origine](frozen/) reproduisent le [modèle publié](https://github.com/MontrealAI/CRYPTOGENESIS/tree/2c553ece45f5c2dff5143faf92b51e552d0cbd41/research/millennium_fast/v1/research). Le programme [build.js](build.js) contrôle chaque empreinte et chaque point d’insertion des [adaptateurs](adapted/). Il compare le code produit, octet par octet, avant l’exécution. Les données d’entrée ne sont jamais interprétées comme du code. Le scénario FAST inchangé et son rejeu distinct par les adaptateurs sans modification donnent les mêmes empreintes du siècle et du millénaire.

Le calendrier va de janvier 2027 à décembre 3026. Les mois 0 à 1 199 sont calculés une seule fois par scénario, y compris les achats et les soldes. Le millénaire reçoit les mêmes observations. Les 1 200 premières lignes, projetées sur les colonnes d’origine dans le même ordre, doivent reproduire chaque octet du premier siècle. Le dernier litige est remboursé une seule fois en janvier 2127. À la clôture du millénaire, le champ **refund** indique le remboursement restant, sans vente supplémentaire. Chaque essai vérifie la conservation de 10¹⁸ atomes, le total des dollars US, le résultat net avec son signe, les parts attribuées et conservées, les identifiants de vente, les litiges, l’énergie, les matières et les bilans annuels. Aucun cours de change, revenu commercial réel, pouvoir officiel ou nouvelle signature native n’en découle.

La référence datée **reste inchangée**. Le fichier [anchors.json](anchors.json) associe une empreinte à chacune des dix trajectoires initiales et aux deux variantes d’encodage du scénario FAST. Le programme [references.js](references.js) reconstitue les douze trajectoires. Les deux variantes reprennent la [mesure portant sur 77 signatures](https://github.com/MontrealAI/CRYPTOGENESIS/blob/2af566cc87ff84e1c6da6277ca7d4a9d0d625882/research/century_fast/v1/Verification.md). Même avec des identifiants courts, elles exigent 2 097 626 octets, soit 474 de plus que la limite de 2 097 152 octets par objet. Le respect de cette seule limite ne prouve pas qu’un bloc entier puisse être transmis. Le quorum demeure inchangé.

### Critères d’admission

Le fichier d’entrée précise une version, la date limite **asOf** au format ISO, le mode et une liste de modifications. Chaque modification comprend un identifiant unique, un seul paramètre, une valeur entière absolue, un mois de prise d’effet **effective** au format AAAA-MM, une fin facultative **until** exclue et au moins un identifiant de preuve. Deux modifications du même paramètre ne peuvent se chevaucher. Le coefficient de référence est rétabli hors de la période indiquée. Les achats, les obligations et les acquis antérieurs demeurent. En l’absence de date de fin, la modification se prolonge jusqu’à la clôture. Cette option exige une justification de la persistance de l’effet.

Le fichier des approbations doit porter la même version et contenir une décision distincte par modification. Chaque décision comprend **change** (l’objet complet de la modification), **reviewed** (date ISO au plus tard à la date limite et au premier jour touché), **scope** (le paramètre visé) et les quatre conclusions positives **direct**, **independent**, **measured** et **authorized**. Elles proviennent d’un examen préalable de confiance. Le moteur refuse les incohérences et les omissions. Il ne peut authentifier les évaluateurs, établir la validité d’une mesure à partir d’un lien ou signer une autorisation. Le registre d’examen doit être protégé séparément. L’exemple de [tests.js](tests.js) ne sert qu’à contrôler l’interface avec des données fictives.

La valeur est un **coefficient applicable à l’ensemble du service**, exprimé en points de base par rapport à 10 000. Pour une tâche qui représente une fraction s du calcul et dont le débit est multiplié par g dans des conditions comparables, une projection possible est 10 000 × (1 − s + s/g), arrondie à l’entier supérieur. La seule mesure de g ne justifie aucune hypothèse sur s. Si s est inconnu, la référence publiée demeure inchangée. La plage technique d’entrée de 1 000 à 30 000 points de base ne constitue pas une estimation statistique. Le tableau bilingue ci-dessus définit l’effet de chaque champ. Il ne faut ni assimiler un débouché à une recette, ni attribuer un gain local à toute l’économie, ni inscrire une demande non mesurée.

Le mode **live** n’admet que les coefficients approuvés de ressources, de coûts et de marché, sous l’hypothèse initiale de transport. Les dates de transition exigent une entrée **conditional** examinée explicitement. Les deux événements doivent survenir dans l’ordre pendant le premier siècle. La modification doit prendre effet au plus tard à la première des dates initiale et révisée. La date demeure hypothétique. Le mode **stress** est réservé aux [expériences désignées](stress.json) et ne peut servir de mode d’examen. Le champ **frame** accepte **none**, **monthly** (contrôle chaque mois) ou **persistent** (arrêt maintenu dès le premier refus). Les deux dernières options sont des variantes hypothétiques. Elles ne qualifient aucun service en exploitation. Le programme n’accède à aucun dossier privé et ne crée aucune nouvelle veille.

### Lecture des résultats

Les champs **century** et **millennium** donnent l’empreinte SHA-256 du CSV décompressé et les totaux cumulés. **delta** soustrait la référence FAST. **cash** donne le solde de clôture. **verified** compte les mois où la vérification est disponible. **onchain** dénombre les instructions acceptées et **transactions**, les transactions regroupées. Les montants sont des dollars américains entiers simulés. **series** présente chaque année jusqu’en 2126, puis une année sur dix. Les valeurs annuelles ne concernent que l’année indiquée. **pairedEffects** isole l’effet du calendrier à encodage constant et celui de l’encodage à calendrier accéléré constant. **identity** regroupe les empreintes des entrées triées, de l’examen et du premier siècle reconstruit.

1. **xeon-offline-transfer** suppose que le rapport de débit de 1 916,74 / 1 229,56 puisse s’appliquer à un quart du calcul pendant un an. La charge est arrondie à la hausse à 9 104 points de base. Ce transfert d’un résultat publié pour une tâche précise reste à démontrer. Le premier siècle compte 5 489 994 règlements supplémentaires. Le millénaire en compte 24 502 253 de moins malgré un écart positif de résultat net. Les dépenses précoces modifient les capacités et les fonds ultérieurs. Voir la [comparaison avec un système contemporain](../context/peer.js).
2. **energy-headwind** relève de 12 % le besoin énergétique de 2027 à 2039 inclusivement. Le calendrier des investissements absorbe ici la perturbation. Le résultat net total reste identique. La part attribuée à la chaîne augmente de 1 635 $ US. L’absence d’effet global est conservée.
3. **earlier** reprend les hypothèses de février 2027 et de mars 2028. Le premier siècle reproduit exactement le scénario accéléré antérieur. Pour isoler l’effet du calendrier, la suite conserve la cadence de recherche FAST de 100 au lieu de 135. L’empreinte complète diffère donc volontairement.
4. **earlier-monthly** applique en plus la limite de taille actuelle. Le premier dépassement passe de décembre à juillet 2035. À contrôle mensuel identique, l’accélération relève le résultat net cumulé de 50 022 667 324 $ US, avec douze mois de vérification en moins. L’ampleur de la baisse simulée par rapport au format présumé compatible dépend du service de vérification partagé entre les canaux. Il ne s’agit pas d’une perte économique observée.
