# Five frames · Cinq trames

**[English](https://montrealai.github.io/CRYPTOGENESIS/century/index.html) · [Français](https://montrealai.github.io/CRYPTOGENESIS/century/fr.html) · [Complete ZIP · Dossier complet](https://montrealai.github.io/CRYPTOGENESIS/century/Century-Millennium-1.1.zip) · [PDF](Framing-EN-FR.pdf)**

Research collection 1.1 · 31 XII 2026. [Earlier edition](../living/README.md) · [Calibration history](../living/history/editions.json) · [Increment](edition.json) · [New TEST](scalecheck/README.md) · [Reconciliation](independent.json)

### Evidence decision

The [later #439 experiment](https://github.com/MontrealAI/CRYPTOGENESIS/tree/2bac0e0f221dd26d85473151534663a4dba4712e/research/r318_mixed_lab/scale115) changes one conclusion in the frozen reports. A complete framed proof with a quorum of 77 has now been exercised for a single payment. The ordinary format still refuses the large aggregate. The historical single-map measurement used shorter identifiers and an isolated message. It exceeded the limit by 474 bytes. The different framed research fixture used a 2,098,405-byte map and a 2,126,730-byte block. Its complete seal occupied 8,454,916 bytes. The figures measure different objects and cannot substitute for one another.

A fresh research origin and an independently implemented reader reproduced the 115-seat case. The replica used the documented experimental hooks, one peer, 76 journals, 38 inactive positions, one local HTTP collection point and two stores under common administration. It preserved the quorum of 77. It used a component TEST supply with zero decimals. The ordinary component profile still refuses that roster. There is no measured sustained rate, production authority, nine-decimal parity, dynamic election, independent operator or commercial qualification. All 163 formal operational cases stay on HOLD.

**Calibration.** F0, F1, F2 and the four earlier hypotheses are preserved. No Atlas lead directly increases cash, demand or capacity. F2 keeps the ordinary format constraint and the common service dependency. H5 and H6 transfer only the measured byte and component counts, as hypotheses. Each assumes that a new transport can be deployed without added fixed costs, repeated and rotated. At exactly 115 seats and 77 approvals, every block consumes the observed seal plus the original payload allowance, with 618 component checks plus two per buyer instruction. Some checks or bytes may overlap in an integrated implementation. The budget is conservative on that point. It omits deployment, migration, network round trips, recovery overhead and changes in proof size. The model charges for storage and lanes and preserves the original capacity limits. Other oversized quorums remain blocked. Both paths use the same selected committee rule, calendar and customer endowment. H5 uses configured batching and 64 transactions per block. H6 disables batching and netting and uses one transaction per block at that threshold.

| FAST · 2027–2127 | F2 | H5 | H6 |
|---|---:|---:|---:|
| Service months · Mois de service | 138 | 1 199 | 1 199 |
| Accepted work · Travaux acceptés | 155 120 875 | 25 676 780 239 | 25 458 938 977 |
| Settled instructions · Instructions réglées | 124 096 694 | 20 541 424 076 | 20 366 698 695 |
| Stored bytes, one copy · Octets, une copie | 78 764 298 282 | 45 185 423 866 390 | 172 184 909 939 315 222 |
| Net USD · Net en dollars US | 3 003 256 306 797 | 578 600 896 981 824 | 569 229 150 780 648 |

H5 and H6 match F2 for 107 months. In December 2035 the committee first requires the larger certificate. H6 then makes many more blocks for fewer instructions. Its cumulative storage is 3,810.63 times H5. The ratio depends on the original workloads, assumptions and feedback. Neither scenario qualifies a batch receipt protocol. Without durable recovery of every right and proof, independent custody and matched performance, neither earns a place in the empirical reference.

### Décision d’étalonnage

Le résultat de la recherche nº 439 précise la portée des rapports antérieurs. Une preuve complète en cinq trames a franchi le seuil de 77 signatures pour un paiement. Le format ordinaire refuse toujours le message agrégé. Les 474 octets excédentaires concernaient des identifiants courts et un message isolé. Dans le nouvel essai, la table occupe 2 098 405 octets, le bloc 2 126 730 et le sceau complet 8 454 916. Ces mesures portent sur des objets distincts.

Nous avons reproduit le cas à 115 sièges à partir d’une nouvelle origine TEST et contrôlé le résultat avec un lecteur distinct. L’expérience utilise un seul pair, 76 journaux, 38 sièges inactifs et deux bases locales sous une administration commune. Elle conserve le seuil de 77 voix. L’unité expérimentale est indivisible. Le débit soutenu, la parité à neuf décimales, la rotation du comité et l’indépendance des exploitants restent à démontrer. Les 163 cas opérationnels demeurent en attente.

Les variantes H5 et H6 modifient uniquement le traitement des comités de 115 sièges dont le quorum est de 77. Elles supposent que le transfert peut se répéter sans frais fixes supplémentaires. Pour chaque bloc, le modèle prévoit 8 454 916 octets, 618 vérifications de composantes ainsi que les données et les contrôles propres aux achats. Certains éléments pourraient se recouper. Les coûts de migration et les délais de communication demeurent inconnus. Les autres comités dont la preuve est trop grande restent bloqués. H5 groupe les opérations. H6 limite chaque bloc visé à une seule instruction.

Les deux variantes reproduisent exactement les 107 premiers mois de F2. À partir de décembre 2035, H6 crée davantage de blocs pour régler moins d’instructions. Sur le siècle, il faut conserver 3 810,63 fois plus d’octets que dans H5. Ce rapport dépend des volumes simulés et de leurs effets sur les investissements. Il ne mesure aucun débit réel. Il faudrait encore démontrer la vérification de chaque reçu, la restauration de tous les droits et l’indépendance de la garde. Les hypothèses de vente et les dates de décollage restent inchangées.

### Rebuild · Reproduire

Keep the earlier packages in sibling directories as described in START.md. From this directory, use Python 3.12 and Node 24 in a disposable copy. No network is required. The older experiments have their own instructions. / Conservez les anciens dossiers au même niveau selon START.md. Dans une copie de travail de ce dossier, utilisez Python 3.12 et Node 24. Aucune connexion requise. Chaque expérience antérieure possède son propre guide.

```sh
sha256sum -c SHA256SUMS.txt
python3 -IB derive.py /tmp/projection.js
cmp /tmp/projection.js projection.js
python3 -B reader.py /tmp/observatory.html
cmp /tmp/observatory.html Frontier-Observatory.html
python3 -IB verify.py | cmp - independent.json
d=$(mktemp -d)
for p in monthly framed single
do
    node --max-old-space-size=300 run.cjs "$d" "$p"
done
for p in framed single
do
    cmp "$d/fast-$p.json" "data/fast-$p.json"
    gzip -dc "$d/fast-$p.csv.gz" | cmp - <(gzip -dc "data/fast-$p.csv.gz")
done
```

The last command uses Bash. Compare decompressed data across versions. The independent verifier checks balances, quantities, authorization conditions and available capacity within this cohort model. It does not infer legal consent from a CSV. / La dernière commande utilise Bash. Comparez les données décompressées. Le contrôle porte sur les soldes, les quantités, les conditions d’autorisation et la capacité disponible dans le modèle par cohortes. Un fichier CSV ne prouve pas le consentement juridique.

### Source cut · Arrêté des sources

**31 December 2026, 16:12 UTC.** The replication above pins the first framed harness. A [subsequent distinct exercise](https://github.com/MontrealAI/CRYPTOGENESIS/tree/25b19fa9ff5507b03fe861298b2287cf796ec2cd/research/r318_mixed_lab/scale115/peer-barrier) reports 77 separate native peer processes on one host in scheduled waves, the same seal size and one cold-restored payment. We inspected the publication only for that separate origin. Its elapsed time includes orchestration. It contributes no throughput or independence credit. The earlier reports and machine-readable histories remain at their own evidence dates.

**31 décembre 2026, 16 h 12 UTC.** Une autre expérience publiée fait état de 77 processus natifs distincts sur un seul hôte, par vagues, d’un sceau de même taille et d’un paiement rétabli à froid. Nous avons consulté le rapport de cette origine distincte. La durée comprend la coordination des processus. Aucun gain de débit ou d’indépendance ne lui est attribué. Les publications antérieures conservent leurs dates de référence.
