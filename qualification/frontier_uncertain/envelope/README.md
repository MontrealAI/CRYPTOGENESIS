# Minute-level demand audit · Audit de la demande à la minute

[Français](#audit-en-français) · [Source and licence / Source et licence](#source)

## Offline TEST

Use this tool to review how often **recorded one-minute means** exceeded a
limit before discarding the underlying series. It preserves the largest one-minute mean,
number of minutes above the limit and total excess in each ten-minute block.
The compact file cannot recover the timing or order of those minutes, the
duration of a continuous episode, or the answer for a new threshold. Keep the
originals if you need those details. None of these measurements establish
subminute peaks, future capacity or safe operating conditions.

### Findings on 38 complete days

Across **5,472 ten-minute blocks**, checking the mean missed nearly half
the blocks that contained an over-limit minute. Rounding the mean to
whole watts gave the same block classifications here. A block maximum
alone detected every affected block without false alerts. Choose that
simpler summary if detection is the only question.

| Limit | Affected blocks | Missed by mean | Minutes over | Excess (W·min) |
|---|---:|---:|---:|---:|
| 2,500 W | 361 | 174 (48.20%) | 1,921 | 4,161,389.166662 |
| 2,200 W | 451 | 222 (49.22%) | 2,348 | 4,790,373.6 |

The full and compact series agreed on every block’s maximum, duration
and excess at both thresholds. Applying the exact mean to all ten minutes
would understate total excess by 21.62% and 18.87%, respectively. At
2,500 W, that method missed 473 over-limit minutes and incorrectly
flagged 422 others. The net difference of 51 minutes hides both errors.

The compact file uses **82.10% fewer bytes** than the full minute CSV.
Removing timestamps and headers from both reduces this difference to
68.01%. These are representation sizes. The evidence folder intentionally
retains the full source series as well as the compact result.

| Representation | CSV bytes | Values only, bytes |
|---|---:|---:|
| Every minute | 1,450,900 | 520,644 |
| Exact ten-minute mean | 155,523 | 62,482 |
| Ten-minute maximum | 145,906 | 52,866 |
| Envelope for both limits | 259,674 | 166,553 |

**Separate partial-day check.** Among the 138 blocks available on
15 December the mean missed 3 of 4 affected blocks at 2,500 W and
4 of 5 at 2,200 W. The compact file matched all 19 and 29 over-limit
minutes respectively. The last hour and the next three days are unknown.

### Run locally

From the repository root, use Python 3.12 with the standard library. No
credentials or network access are involved.

```sh
python3 -BS -m qualification.frontier_uncertain.envelope verify
python3 -BS -m qualification.frontier_uncertain.envelope verify --home /path/to/HomeH.tar.gz
python3 -BS -m qualification.frontier_uncertain.envelope analyze minutes.csv
python3 -BS -m qualification.frontier_uncertain.envelope analyze minutes.csv --cap 2500 --cap 2200 --output NEWDIR
python3 -BS -m unittest tests.test_frontier_uncertain_envelope
```

`verify` rebuilds the audit from the included CSVs and compares every
output byte. Adding `--home` verifies the archive and selected member first
and checks all original observations. `analyze` prints results to standard
output. It writes files only if you specify a new directory. That directory
will contain `envelope.csv` and `result.json`. Both can reveal demand patterns.
Keep private data and results outside public repositories.

Your CSV must start with `date,time,watts`. A row such as
`2026-03-02,00:00,2299.123456` records a one-minute mean in W. Supply
1–42 consecutive days with 1,440 ordered rows each, from 00:00 through
23:59. Use UTF-8, LF or CRLF, and up to 2,500,000 bytes. Use nonnegative
decimal watts up to 1,000,000 with at most six fractional digits. Gaps,
duplicate times, incomplete days and blank readings are rejected. Use one
or two distinct integer limits in 1–1,000,000 W. Defaults are 2,500 and 2,200 W.

### Measurement and comparison

The window from 7 November through 18 December 2016 was **only partly
available**. The [acquisition note](../SCOPE.md) records the limitation.
The primary result covers all 38 complete days through 14 December.
The partial day of 15 December ends at 22:59 and is reported separately.
The final 4,380 requested minutes are unavailable. Nothing was filled or
substituted. This audit uses no compute jobs and cannot change the result
of either scheduling cohort.

| Part | Source lines, header counted | Minutes | Ten-minute blocks |
|---|---|---:|---:|
| [Complete](envelope.csv) · 7 Nov – 14 Dec | 216,647–271,366 | 54,720 | 5,472 |
| [Partial](partial-envelope.csv) · 15 Dec | 271,367–272,746 | 1,380 | 138 |

In [result.json](result.json), `blocks` counts ten-minute intervals
containing at least one one-minute mean **strictly above** the threshold.
Equality is allowed. For each cap and block, `minutes` counts the readings
above it and `excess_wmin` sums the positive differences in W multiplied by
one minute. A watt-minute measures energy. Divide by 60 for Wh. A block
is not necessarily a separate episode.

* **Full** keeps all readings. The compact **envelope** keeps the exact mean
  and maximum plus the two threshold-specific quantities. A second calculation
  uses decimal arithmetic on the original tokens to check the integer
  microwatt implementation and serialized fields block by block.
* **Mean** assumes all ten minutes equal the exact block mean.
  `mean_rounded_w` uses a whole-watt mean with half watts rounded up, like
  the earlier planner. Both record missed and falsely flagged minutes as well
  as block errors. Opposite minute errors can cancel in the total.
* **Max only** already answers whether any minute crossed a threshold.
  It cannot generally determine how many, or by how much in total.

Storage compares uncompressed ASCII CSV bytes for the same intervals,
with one header per representation and LF line endings. The full series
counts a single joined file before splitting it for distribution.
`values_bytes` removes headers and timestamps for a second comparison on
an implicit fixed clock. Decimal suffix zeros are trimmed in every layout.
Compressed formats may have different rankings. No CPU or economic claim
is attached to the byte counts.

## Audit en français

Cet outil mesure les dépassements des **moyennes enregistrées sur une
minute**. Il conserve, pour chaque bloc de dix minutes, la moyenne exacte,
le maximum et, à chaque seuil choisi, le nombre de minutes de dépassement
et l’excédent cumulé en watts-minutes. Le dépassement est strict. Une
valeur égale au seuil est conforme. Pour obtenir des Wh, diviser les
watts-minutes par 60.

### Utilisation locale

Exécuter les [commandes ci-dessus](#run-locally) à la racine du dépôt avec
Python 3.12. Aucun service externe n’est requis. `verify` compare les
résultats reproduits aux fichiers publiés. Avec `--home`, il contrôle aussi
l’archive et les observations originales. `analyze` affiche le bilan et
n’écrit de fichiers que si `--output` désigne un nouveau dossier.
Garder les données et résultats privés hors de tout dépôt public.

Le fichier UTF-8 doit commencer par `date,time,watts`. Par exemple,
`2026-03-02,00:00,2299.123456` donne une moyenne en W. Fournir de 1 à
42 jours consécutifs de 1 440 minutes, en ordre de 00:00 à 23:59, au plus
2 500 000 octets. Employer le point décimal et au plus six décimales,
entre 0 et 1 000 000 W. Les journées incomplètes, doublons et lacunes sont
refusés. L’option `--cap` accepte un ou deux seuils entiers distincts de
1 à 1 000 000 W. Par défaut, ils sont de 2 500 et 2 200 W.

### Portée et limites

La période prévue du 7 novembre au 18 décembre 2016 est **incomplète**.
L’analyse principale comprend les 38 jours complets jusqu’au 14 décembre,
soit 54 720 minutes et 5 472 blocs. Les 1 380 minutes du 15 décembre
jusqu’à 22:59 forment 138 blocs distincts. Les 4 380 dernières minutes
manquent. Aucune estimation ne les remplace. Cet audit est indépendant
des simulations d’ordonnancement.

Le contrôle par la moyenne suppose une valeur constante sur dix minutes.
Deux variantes utilisent la moyenne exacte et son arrondi au watt, les
demi-watts étant arrondis vers le haut. Le maximum seul détecte déjà tout
bloc touché. Le format compact ajoute la durée cumulée et l’excédent.
Un contrôle décimal indépendant vérifie chaque bloc à partir des mesures
initiales. La comparaison porte sur les CSV non compressés, avec puis
sans horodatage et en-tête. La compression pourrait modifier les écarts.

Un bloc touché ne correspond pas forcément à un incident distinct. Le
fichier compact perd l’ordre des minutes et ne permet pas de recalculer
les durées et excédents pour un nouveau seuil. Conserver les originaux si
ces détails importent. Ces mesures ne déterminent ni les pointes de moins
d’une minute, ni la capacité future, ni la sécurité d’une installation.

### Résultats sur les 38 jours complets

Sur **5 472 blocs**, la moyenne exacte et la moyenne arrondie au watt
ont manqué les mêmes dépassements. Pour savoir seulement quels blocs
sont touchés, le maximum suffit. Il les détecte tous sans fausse alerte.
Le format compact restitue aussi la durée cumulée et l’excédent exacts
de chaque bloc aux deux seuils.

| Seuil | Blocs touchés | Manqués par la moyenne | Minutes au-dessus du seuil | Excédent (W·min) |
|---|---:|---:|---:|---:|
| 2 500 W | 361 | 174 (48,20 %) | 1 921 | 4 161 389,166662 |
| 2 200 W | 451 | 222 (49,22 %) | 2 348 | 4 790 373,6 |

La moyenne exacte sous-estime les excédents de 21,62 % et 18,87 %
respectivement. À 2 500 W, elle manque 473 minutes et en signale
422 à tort. L’écart net de 51 minutes masque ces deux erreurs.
Le format compact utilise **259 674 octets contre 1 450 900**, soit
82,10 % de moins en CSV. Sans horodatages ni en-têtes, l’écart
tombe à 68,01 %. Le dossier de vérification conserve les deux formats.

Sur les **138 blocs du 15 décembre**, traités à part, la moyenne manque
3 des 4 blocs touchés à 2 500 W et 4 des 5 à 2 200 W. Le format compact
restitue les 19 et 29 minutes de dépassement respectives. Aucun résultat
ne porte sur les minutes manquantes.

## Source

University of Massachusetts Amherst, [Smart* Data Set for Sustainability](https://traces.cs.umass.edu/docs/traces/smartstar/),
2017 release, [Home H electrical archive](https://lass.cs.umass.edu/smarttraces/2017/HomeH-electrical.tar.gz).
Sean Barker, Aditya Mishra, David Irwin, Emmanuel Cecchet, Prashant Shenoy
and Jeannie Albrecht (2012), *An Open Data Set and Tools for Enabling Research
in Sustainable Homes*, SustKDD.

Source member `HomeH/2016/HomeH-meter2_2016.csv`, columns `Date & Time`
and `Usage [kW]`. The original clock labels have no UTC offset. Keep
the published labels, convert kW to W exactly and preserve the readings in
`week-01.csv` through `week-06.csv` plus `partial.csv`. The sixth file
contains the final three complete days. See [original archive pins](../sources/provenance.json).

Adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Retain credits, source and licence links, and transformation notes when
redistributing. The source provider does not endorse this study.
Adaptation des relevés du compteur 2 avec conversion exacte des kW en W,
découpage temporel et calcul des indicateurs décrits ci-dessus. Conserver
la mention des auteurs, les liens et la description des modifications.
Aucune approbation du fournisseur n’est impliquée.
