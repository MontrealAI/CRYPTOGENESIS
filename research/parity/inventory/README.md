# Divergence inventory · Inventaire des écarts

**HOLD · EN ATTENTE**
[22 reviewed findings / 22 constats examinés](findings.json) · [Source pins / Empreintes](pins.json)

## Reproduce / Reproduire

From the repository root, with Git and Python 3.12. The local Git history must include
`e7dff542e8914a838584ff612ef77c0d77f77ae0`. Use a fresh output filename.
Exécuter à la racine du dépôt avec Git et Python 3.12. La révision ci-dessus doit
exister localement. Utiliser un nouveau nom de fichier de sortie.

```sh
python3 -B -m unittest research.parity.inventory.test_scan -v
python3 -B research/parity/inventory/scan.py --output ../inventory.json
```

## Read the results

- **findings** separates required network isolation from unresolved differences and qualification gaps. The reviewed sources are pinned by SHA-256, line number and text. A missing or changed source requires renewed review.
- **packages** compares both public RC9 ZIPs, their shared wheel and the files under `cryptogenesis/` and `sovereign_compute/` in the Git revision. Eight files differ or were added in the wheel. Five documentation or dependency files exist only in the tree. The NODE register still covers 158 clauses and 10 schedules.
- **files** covers every tracked file at that commit and every regular ZIP, wheel or gzip member encountered recursively. The separator `!` marks an archive boundary. **excluded** lists binary or non-UTF-8 objects by path. Those objects were hashed only.
- **candidates** lists one-based line numbers by signal. The scanner indexes names, conditional expressions, numeric limits, override sites, fixtures and operational controls. Signals overlap. Documentation, duplicated package contents, examples and comments contribute matches. A match need not affect behavior. Aliases, computed logic, bundled binaries, external configuration and actual installations require further review. No archive contents are executed.

To compare a newer local commit add `--revision HEAD` and select another output path. A changed kit, failed pin or stale reference stops generation. Successful generation means the inventory was produced. It never authorizes a release.

## Lire les résultats

- **findings** distingue l’isolation nécessaire des réseaux, les écarts observés et les preuves manquantes. Chaque source citée est liée à son empreinte SHA-256, à son numéro de ligne et à un extrait. Toute modification exige un nouvel examen.
- **packages** compare les deux archives RC9 publiques, leur paquet Python commun et les fichiers des répertoires `cryptogenesis/` et `sovereign_compute/` de la révision Git. Huit fichiers sont différents ou ajoutés dans le paquet. Cinq fichiers de documentation ou de dépendances ne figurent que dans le dépôt. Le registre NODE couvre encore 158 clauses et 10 annexes.
- **files** recense chaque fichier suivi et les éléments des archives ZIP, wheel et gzip parcourues récursivement. Le signe `!` indique une archive imbriquée. Pour les objets binaires ou non UTF-8 de la section **excluded**, seule l’empreinte a été calculée.
- **candidates** donne les numéros de ligne à partir de 1 pour les noms, conditions, limites numériques, substitutions, jeux d’essai et contrôles d’exploitation. Les catégories se chevauchent. Les commentaires, documents, exemples et copies de fichiers peuvent générer des résultats sans effet fonctionnel. Les alias, règles calculées, binaires, configurations externes et installations réelles restent à examiner. Aucun contenu d’archive n’est exécuté.

Pour comparer une révision locale plus récente, ajouter `--revision HEAD` et choisir une autre destination. La modification d’une archive RC9, d’une empreinte ou d’une référence interrompt le traitement. L’inventaire ne confère aucune autorisation de publication.
