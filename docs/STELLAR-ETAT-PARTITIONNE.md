# État partitionné des comptes et des applications

La commande expérimentale `sovereign-state` reconstruit sur disque les enregistrements d’un point de contrôle natif certifié et sans valeur financière. Elle conserve les comptes, contrats, commandes, délégations, reçus, comptes EVM et commissions actives présents dans l’instantané. Elle rapproche les soldes et les sommes en séquestre de l’offre initiale. La chaîne d’origine conserve l’autorité monétaire et le consensus.

## Installation et importation

Installez le paquet Python du dépôt dans un environnement isolé. Obtenez le fichier de genèse et l’instantané auprès d’un exploitant qualifié. Conservez séparément les champs `chain_id`, `height`, `block_id` et `state_root` provenant de la finalité vérifiée ou de la procédure de témoignage. Accepter ces quatre champs du fournisseur d’un téléchargement non fiable supprime le point d’ancrage indépendant.

```sh
sovereign-state import ./projection --snapshot ./snapshot --genesis ./genesis.json --pins ./trusted-head.json --bits 4 --max-records 64
```

Répétez la commande jusqu’à ce que `cursor.complete` soit vrai. Une interruption permet de reprendre à la dernière écriture validée, même au milieu d’une page. Vérifiez les nombres d’enregistrements et les montants par catégorie de garde. Pour obtenir une racine de confiance, reconstruisez l’état dans un répertoire vierge avec les mêmes entrées authentifiées. Vous pouvez choisir une autre largeur de préfixe physique. Les racines finales doivent être identiques.

```sh
sovereign-state discover ./projection --root "$SOV_PROJECTION_ROOT" --section accounts --limit 16
sovereign-state proof ./projection --root "$SOV_PROJECTION_ROOT" --section accounts --identity "$SOV_ACCOUNT" > preuve.json
sovereign-state verify preuve.json --root "$SOV_PROJECTION_ROOT" --section accounts --identity "$SOV_ACCOUNT"
```

Transmettez `next.slot` et `next.after` avec `--slot` et `--after` à l’appel suivant. L’index fournit des identifiants candidats. La preuve authentifie une valeur ou son absence par rapport à la racine reproduite indépendamment. La vérification de l’exhaustivité du répertoire et la récupération après une perte exigent une reconstruction à partir de l’instantané authentifié.

La même commande accepte les points de contrôle issus du moteur natif à arbre radix. À chaque tranche, l’importateur authentifie le chemin depuis la racine certifiée jusqu’au préfixe enregistré, puis reprend à la ligne conservée du compartiment. Il contrôle le nombre de comptes, termine les pages applicatives et vérifie la conservation de l’offre. Un autre point de contrôle nécessite un nouveau répertoire. Chaque appel lit le manifeste et la genèse. Les objets de l’arbre peuvent arriver à la demande si la source les conserve.

Pour mesurer une campagne publiée d’expansion des comptes, utilisez sa genèse, son instantané, sa preuve de portefeuille et un point de contrôle conservé séparément. Le rapport mesure la durée totale, la latence par tranche, les lectures, les octets transférés et le stockage local. Il compare le compte final à sa preuve native.

```sh
python -m qualification.partitioned_checkpoint --history ./account-campaign --pins ./trusted-head.json --destination ./measured-projection
```

## Limites et récupération

L’arbre logique utilise SHA-256 avec séparation des domaines et au plus 256 nœuds frères par preuve. Seules les feuilles et les bifurcations occupent des lignes. De zéro à huit bits de préfixe sélectionnent les fichiers SQLite. La racine logique demeure identique après repartitionnement. Le disque, les débits d’entrée-sortie et les limites du système demeurent des contraintes réelles.

Chaque appel d’importation accepte au plus 128 enregistrements. Une transaction ouvre au plus huit partitions et admet deux Mio de valeurs encodées, avec 512 Kio au plus par enregistrement. Le journal de restauration multifichier et la synchronisation complète de SQLite couvrent les enregistrements, les index et le curseur. Utilisez un système de fichiers local offrant les garanties de verrouillage et de synchronisation de SQLite. Une partition manquante ou incompatible entraîne un refus. Reconstruisez dans un répertoire vierge à partir de l’instantané authentifié, puis vérifiez la racine.

## Portée de la qualification

Le profil de consensus conserve ses règles d’admission et d’exécution. L’essai de stockage utilise des enregistrements synthétiques à solde nul. L’admission native, l’exécution de contrats, la disponibilité chez des exploitants indépendants et l’adoption d’une nouvelle racine par la gouvernance exigent des qualifications distinctes. L’outil n’accorde aucun pouvoir de signature ou d’activation financière. La migration du moteur canonique exige une autorisation authentifiée, des preuves et des règles de garde compatibles, une comparaison complète des exécutions et une procédure de récupération éprouvée.

```sh
python -m qualification.partitioned_replay --history ./history --pins ./trusted-head.json --destination ./replay-results
python -m qualification.partitioned_state ./benchmark --accounts 33001 --contracts 1009 --bits 3
```

La première commande rejoue une chaîne certifiée et vérifie chaque enregistrement sur deux géométries de stockage. La seconde compare le stockage avec preuve à une lecture SQLite indexée, sans preuve portable, sur le même hôte. Elle mesure séparément les écritures, les lectures, la construction et la vérification des preuves.

[English guide](STELLAR-PARTITIONED-STATE.md)

## Augmentation autorisée de la réservation native

Une genèse sans valeur financière peut inscrire la capacité `application-storage`, son réviseur distinct et une réservation native Compute existante. Une motion signée fixe le prédécesseur, la hauteur, la racine native, la constitution, le code, les dépendances, les preuves et les ressources exactes demandées. Le quorum des gouverneurs, le réviseur désigné et la finalité native autorisent l’augmentation. Les contrats, les séquestres, les soldes et les droits sont conservés. Le profil physique qualifié comprend actuellement 160 pages. Une extension de ce profil nécessite une implantation et une qualification supplémentaires.

```sh
sovereign-state propose-reservation --history ./history --pins ./trusted-head.json --pages "$APP_PAGES" --reserved-bytes "$APP_BYTES" --source "$AUDITED_SOURCE" --dependencies "$DEPENDENCY_COMMITMENT" --evidence "$QUALIFICATION_COMMITMENT"
python -m qualification.storage_reservation ./storage-history
python -m qualification.storage_reservation_replay ./storage-history --pins ./trusted-head.json --source "$AUDITED_SOURCE"
```

La première commande produit une motion à signer. La seconde crée une chaîne d’essai, inscrit 48 contrats, augmente la réservation au moyen de clés de rôles distincts, atteint 64 contrats, règle le travail déjà financé et vérifie deux demandes de paiement concurrentes sur un seul historique natif.
