# Reading the three watches · Lire les trois veilles

[Seven snapshots / Sept instantanés](history.json) · [Reader / Lecteur](history.py) · [Checks / Essais](history_test.py)

The seven source revisions run from 26 December 2026 at 06:54:48 UTC through 31 December at 06:59:34 UTC. Each timestamp is the Git committer time of the public inbox file. It does not date a paper or its independent replication. The seven revisions contain nine distinct eligible paper versions across the period. The first six have identical selections for these three streams. The seventh changes two selections in Possible Now.

Les sept révisions vont du 26 décembre 2026 à 6 h 54 min 48 s UTC au 31 décembre à 6 h 59 min 34 s UTC. L’horodatage correspond à l’enregistrement de la révision du fichier public dans Git. Il ne date ni l’article ni la reproduction indépendante du résultat. La période couvre neuf versions distinctes admissibles. Les six premières révisions présentent les mêmes choix pour ces trois veilles. La septième remplace deux références dans Possible Now.

| Latest stream · Dernière sélection | Public identifier · Identifiant public | References · Références |
| --- | --- | ---: |
| Unseen Advantage · Avantage insoupçonné | living-possibility-watch | 4 |
| Possible Now · Possibilités actuelles | possible-now | 3 |
| Verified Invention · Inventions vérifiées | verified-invention-watch | 0 |

All seven current references have the original watch status. An empty list means the inbox supplied no qualifying paper for that stream after filtering. A stream name alone establishes neither a verified effect nor a calibration change. Omission from a later selection does not refute an earlier paper.

Les sept références actuelles ont le statut de veille. Une liste vide signifie qu’aucun article de ce volet ne demeure admissible dans ce fichier après filtrage. Le nom de la veille n’établit ni effet vérifié ni modification des paramètres. L’absence d’un article dans une sélection ultérieure ne réfute pas ses résultats.

## Evidence boundary · Portée des preuves

The [reference parser](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/ee2d08580578eef0b6042d8393e8376df99952f6/scripts/frontier_public_watch.py) and the public release policy at the same revision were checked by SHA-256. The original parse_holds and parse_inbox functions and the selected declarations embedded in this reader yielded identical results. GitHub confirmed the seven commit timestamps and file blob identities, with the [last source revision](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/commit/cda2056fb948b9a0917577593b343310579344ad) at the head of the public feed. The reader drops held paper identities across all versions before output, deduplicates by unversioned identity in the table’s priority order, and retains exact version identifiers and source decisions only. Other streams, software tags, raw inbox entries and individual hold values are excluded. Each observation carries the full source file SHA-256, even when the selected subset did not change.

Les empreintes SHA-256 du [lecteur de référence](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/ee2d08580578eef0b6042d8393e8376df99952f6/scripts/frontier_public_watch.py) et de la politique de diffusion de cette révision ont été vérifiées. Les fonctions originales parse_holds et parse_inbox et les déclarations reprises dans ce lecteur ont donné les mêmes résultats. GitHub a confirmé les sept horodatages et les identifiants des fichiers. Le lecteur écarte toutes les versions des articles dont la diffusion est suspendue, élimine les doublons selon l’ordre du tableau et conserve les versions exactes et les décisions de la source. Les autres volets, les versions de logiciels, les données brutes et les valeurs individuelles de suspension sont exclus. L’empreinte SHA-256 couvre le fichier source complet, même quand la sélection demeure inchangée.

## Offline verification · Vérification hors ligne

~~~sh
python3 -IB history.py
python3 -IB history_test.py
~~~

The first predecessor is 64 zeroes. Every next predecessor equals the preceding digest. Hash each record without its digest field as compact UTF-8 JSON with sorted keys and no extra spaces. The released final SHA-256 is `1ad98778e4d71273cca4326973a819b797deda6f92a8d7cbceead2e8fb3c8a47`. For provenance use an independently trusted release pin. The offline reader checks structure, ordering and that digest. It cannot determine whether a new hold has since been issued.

Le premier lien contient 64 zéros. Chaque lien suivant reprend l’empreinte précédente. On calcule le SHA-256 de chaque objet sans le champ digest, encodé en JSON UTF-8 compact à clés triées. L’empreinte finale de cette édition figure ci-dessus. Pour contrôler la provenance, obtenez une empreinte de diffusion d’une source de confiance distincte. Le lecteur hors ligne contrôle la structure, l’ordre et l’empreinte. Il ne détecte pas les suspensions ultérieures.

## Optional one-time intake · Importation ponctuelle facultative

~~~sh
python3 -IB history.py --sync --out candidate.json
~~~

This command reads the existing public feed once through the GitHub API. It requires a new destination. For an expected tip, place its full 40-character commit ID after --sync. The reader resolves public branch tips, reads by immutable commit, checks file identities, applies the current public hold policy, finds the trusted predecessor and checks that neither tip moved. It refuses divergent histories and a new hold that would affect an earlier export. A change to the parser requires review. The candidate is separate from published history and from model approvals. There is no scheduler, controller, publication or automatic parameter change. The tests use offline API fixtures. At preparation, reconstructing the seven real snapshots from the first through the last and repeating the read on those same staged responses gave identical results. A live command-line sync was not run.

Cette commande interroge ponctuellement la veille publique existante par l’API GitHub. Choisissez un nouveau fichier de destination. Pour exiger une révision précise, indiquez ses 40 caractères après --sync. Le lecteur repère les têtes de branche, consulte les révisions immuables, vérifie les fichiers, applique la politique de diffusion actuelle, retrouve le prédécesseur de confiance et vérifie que les deux têtes sont restées stables. Il refuse une divergence d’historique ou une nouvelle suspension qui toucherait une publication antérieure. Toute modification du lecteur de référence exige un examen. La nouvelle proposition reste distincte de l’historique publié et des approbations du modèle. Aucune nouvelle veille, publication ou modification automatique de paramètre n’est lancée. Les essais emploient des réponses d’API hors ligne. La reconstitution des sept instantanés réels depuis le premier, puis la seconde lecture des mêmes réponses conservées, ont donné des résultats identiques. La commande de synchronisation en ligne n’a pas été exécutée.
