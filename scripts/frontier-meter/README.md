# FRONTIER Ω · Review a meter export / Vérifier un relevé condensé

[English](#english) · [Français](#français) · [Meter audit / Audit du compteur](../../docs/FRONTIER-UNCERTAIN.md)

## English

**How long did demand exceed a different limit?** Use the summary CSV saved
by Meter audit. This offline tool rejects contradictory records and gives
the narrowest possible ranges for minutes above a new limit and total excess
in watt-minutes, assuming the original one-minute averages were recorded in
whole microwatts. If both ends agree, the result is exact for those records.

From the repository root, use Node.js 24 with no additional packages.

```sh
node scripts/frontier-meter/audit.cjs qualification/frontier_uncertain/envelope/envelope.csv 2350
node scripts/frontier-meter/test.cjs
```

The archived example covers 38 complete days. At **2,350 W** it establishes
**2,028 to 2,138 minutes** above the limit. Only 45 of 5,472 blocks have
ambiguity in duration or excess. The original readings give 2,069 minutes.
Retaining just each block's exact mean and maximum leaves 1,897 minutes
between the duration bounds. Using the two stored thresholds narrows that
difference to 110 minutes. At either stored threshold, both totals are exact.

Replace the CSV path with your local summary and use an integer limit from
1 to 1,000,000 W. The input must be an ASCII export with one or two distinct
limits and 1–42 complete days starting at midnight, one row every ten minutes.
The file limit is 2,500,000 bytes. The tool writes JSON to standard output.
If an interval is missing or impossible, the command exits with an error
without printing a partial report. Keep private meter records off GitHub.

| Field | Interpretation |
| --- | --- |
| `affected_blocks` | Count of blocks whose one-minute maximum strictly exceeds the query limit |
| `ambiguous_blocks` | Count of blocks where at least one range has positive width |
| `minutes_over` | Minimum and maximum possible number of one-minute readings strictly above the limit |
| `excess_wmin` | Bounds on the sum of positive differences from the limit in W·min, expressed as exact decimal strings. Divide by 60 for Wh. |

**Read each range separately.** The extreme duration and extreme energy may
require different reconstructions. The summary cannot recover the sequence of
events. A feasible record can still be inaccurate. Authenticate the source and
keep the raw readings for verification. Subminute peaks, future capacity,
economic gains and operational authorization are outside this check.

### Why the bounds are attainable

For every stored limit, multiply its exceedance count by the limit and add
its excess to obtain the sum above that limit. Differences between these
counts and sums partition the block into disjoint power ranges. Set aside
one actual observation at the reported maximum. Check that the remaining
count and sum fit each range, including ranges with no readings.

For a range of `n` integer readings between `lo` and `hi` with sum `s`,
consider an interior limit `t` with `lo <= t < hi`. The minimum count above
it is the ceiling of `max(0, s - n*t) / (hi - t)`. The maximum count is the
smaller of `n` and the floor of `(s - n*lo) / (t + 1 - lo)`. Start all readings
at the limit or the lower endpoint respectively, then distribute the remaining
integer units. Minimum excess is `max(0, s - n*t)`. To maximize excess, start
at the lower endpoint and concentrate spare units into as few readings as
possible up to the upper endpoint. Independent ranges and blocks add.

## Français

**Combien de minutes ont dépassé un autre seuil de puissance ?** Utilisez le
CSV condensé que vous avez exporté depuis Audit du compteur. L’outil vérifie
la cohérence des données et donne les bornes les plus serrées possibles pour
la durée du dépassement et l’excès total en watts-minutes. Les moyennes à la
minute sont exprimées en microwatts entiers. Deux bornes égales indiquent un
résultat exact pour les données conservées.

Depuis la racine du dépôt, avec Node.js 24 sans autre dépendance, exécutez
les deux commandes ci-dessus. La première analyse le fichier d’exemple, la
seconde vérifie le calcul. Remplacez le chemin par celui de votre fichier
local et indiquez un seuil entier de 1 à 1 000 000 W. Gardez vos relevés privés.

Sur les 38 jours complets de l’exemple, le seuil de **2 350 W** a été dépassé
pendant **2 028 à 2 138 minutes**. Les relevés originaux donnent 2 069 minutes.
En conservant seulement la moyenne et le maximum de chaque bloc, l’écart
entre les bornes atteint 1 897 minutes. Les deux seuils archivés ramènent
cet écart à 110 minutes. À chacun des seuils archivés, les totaux sont exacts.

Le fichier ASCII doit contenir un ou deux seuils distincts et de 1 à 42 jours
complets à partir de minuit, par blocs de dix minutes, dans la limite de
2 500 000 octets. Un bloc absent ou incohérent interrompt la vérification
sans produire de résultat partiel. La sortie JSON indique les blocs touchés
(`affected_blocks`), ceux dont la durée ou l’excès reste incertain
(`ambiguous_blocks`), les minutes strictement au-dessus du seuil
(`minutes_over`) et l’excès en W·min (`excess_wmin`). Divisez par 60 pour
obtenir des Wh.

Pour chaque seuil enregistré, le nombre de minutes multiplié par le seuil,
plus l’excès, donne la somme des mesures au-dessus du seuil. Par différence,
on obtient le nombre et la somme des mesures dans chaque plage de puissance.
Une mesure doit atteindre le maximum indiqué. L’outil vérifie que le reste
est réalisable et calcule les extrêmes dans chaque plage.

**Lisez les intervalles séparément.** Les extrêmes de durée et d’énergie
peuvent correspondre à des séries distinctes. La cohérence arithmétique ne
garantit ni la provenance, ni la séquence des événements, ni la capacité future.
Conservez les relevés originaux. Aucune conclusion sur les pointes de moins
d’une minute, la rentabilité ou l’autorisation d’exploitation.
