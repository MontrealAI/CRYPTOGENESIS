# Capacité des Jobs liés au commanditaire et vérification des reçus historiques

[English](SPONSOR-BOUND-JOB-CAPACITY.md)

Le versement ou le remboursement d’un Job Frontier Capture ordinaire lié à son commanditaire laisse son identifiant et ses conditions dans l’état natif. Le Job terminé continue d’occuper la réservation signée. Un commanditaire peut financer un nouveau jalon distinct. S’il change uniquement la révision de l’accord d’origine, le droit déjà financé reste occupé. Le commanditaire, l’occasion, la classe et le jalon déterminent cet identifiant stable.

Quatre commanditaires ordinaires, dotés de clés distinctes, ont financé une même occasion sans valeur financière. Chacun a signé son propre financement natif. La première recherche rémunérée a prouvé que le Job initial était ouvert et détenait deux unités lorsque la première page était pleine. Un nouveau jalon financé a ensuite démontré que le même Job était réglé et que son séquestre était nul après l’extension. Chaque recherche a comparé une preuve portable d’appartenance à l’état natif reconstruit. Un seul opérateur d’essai administrait les clés.

| Réservation signée | Comportement natif mesuré |
|---|---|
| Une page et 34 816 octets réservés | Seize Jobs ont rempli la page. Le dix-septième a été refusé, y compris après un paiement et un remboursement. |
| Deux pages et les mêmes 34 816 octets | Un nouveau jalon du premier commanditaire est devenu le dix-septième Job. Le dix-huitième dépassait la réservation en octets. |
| Dix-sept pages et 526 336 octets | La cohorte a atteint 257 Jobs. Le 258ᵉ dépassait la réservation en octets, même après la résolution des 257 Jobs. |
| Recherche historique | La fenêtre courante ne conservait que 32 reçus Compute. Un vérificateur sans clé a retrouvé le financement, le versement et le remboursement d’origine dans les blocs archivés et les a authentifiés au point de contrôle historique et à la racine terminale. |

Le format regroupe 16 fiches de Job par page et réserve 2 048 octets par Job. La taille réelle du JSON canonique, la réservation en octets, le nombre de pages signées et l’espace disque sont des mesures distinctes. L’ancien format sans stockage mutualisé applique un plafond propre de 256 Jobs. Le schéma mutualisé gouverné définit une enveloppe pouvant atteindre 160 pages applicatives. D’autres catégories de fiches peuvent y occuper de la place. L’essai a utilisé 17 pages de Jobs. [Format natif](../cryptogenesis/state_pages.py) · [Enveloppe gouvernée](../cryptogenesis/application_storage.py)

Le fonds de contribution et l’institution de réserve disposent d’un autre mandat natif, d’un compte de garde désigné et d’une archive authentifiée des commissions. La suite de régression institutionnelle a aussi vérifié les tranches dotation/commanditaire ainsi que la reconstruction d’un reçu de retour après élagage. Dans la présente cohorte, quatre comptes ont financé des positions distinctes sous une même administration. La gouvernance de plusieurs institutions indépendantes, la demande réelle et le marché du travail restent à établir. [Archive institutionnelle](COMMISSION-ARCHIVE-INDEX.md) · [Financement du fonds](COMMISSION-POOL.md)

## Cohorte mesurée

La révision `3cd4377bb0c65587df09ceed83e7c65a2759f845` a produit et revérifié à froid 523 blocs certifiés, dont 520 opérations natives de Job avec frais. Les 257 droits distincts ont tous été résolus. Le point de contrôle historique se situait au bloc 22. Le premier travailleur a reçu deux unités au bloc 21, puis deux autres pour le jalon dépendant au bloc 269. Neuf demandes signées refusées ont préservé la tête certifiée et les fonds. Les 22 tests ciblés et connexes ont réussi.

| Commanditaire | Unités financées | Versements au travailleur | Rendues au commanditaire |
|---|---:|---:|---:|
| sponsor-0 | 130 | 4 | 126 |
| sponsor-1 | 192 | 0 | 192 |
| sponsor-2 | 320 | 0 | 320 |
| sponsor-3 | 448 | 0 | 448 |
| **Total** | **1 090** | **4** | **1 086** |

Le collecteur a reçu 1 560 unités de frais, soit trois par opération facturée. Au point de contrôle de la cohorte complète, 255 Jobs détenaient encore 1 085 unités. À la tête terminale, les comptes détenaient la totalité des 260 000 unités de la genèse et le séquestre était nul. Les 257 fiches terminales occupaient 145 952 octets en JSON canonique pour 526 336 octets réservés aux Jobs.

| Mesure sur un hôte | Résultat |
|---|---:|
| Commande complète du producteur, y compris certificats et relecture historique | 84,757 s, soit 3,03 droits financés et résolus/s sur cette charge mixte |
| Commande indépendante de relecture à froid depuis la roue installée | 14,809 s, pic de mémoire résidente de 42 396 Kio par processus |
| Construction de l’index SQLite et vérification des 257 preuves | 1,777 s, 13 832 192 octets sur disque |
| Génération et vérification de la preuve native, médiane / 95ᵉ centile | 5,249 / 7,519 ms |
| Lecture en cache SQLite, décodage et même vérification native, médiane / 95ᵉ centile | 1,261 / 1,888 ms |

Le comparateur a mesuré une recherche par Job et par méthode, à la même racine terminale. L’archive portable contient les 523 certificats de bloc, les deux points de contrôle, les étapes financières signées, les 257 identifiants et financements, le cache public de preuves et la roue installable localement. L’archive occupe 53 280 846 octets. Son SHA-256 est `788e476cd00bcd54abb158461f1d561941f8385f139a95c047d63e0e95b8ba9d`. Les empreintes des sources, des points de contrôle et des résultats figurent dans le [relevé des mesures](evidence/sponsor-bound-capacity-local.json).

## Reproduire l’essai local

Les [commandes de reproduction](SPONSOR-BOUND-JOB-CAPACITY.md#reproduce-on-a-local-valueless-fixture) utilisent exclusivement des fichiers locaux. Le producteur requiert la révision Git choisie, les dépendances Compute épinglées et une libcrypto compatible avec les deux familles postquantiques. Un vérificateur peut ensuite utiliser la roue installée depuis un autre répertoire. Définir `OUT` comme un nouveau répertoire et `CRYPTO` comme le chemin local de la bibliothèque.

La cohorte par défaut compte 257 Jobs. Ajouter `--jobs 33` aux trois commandes pour l’essai réduit. Une vérification par un tiers exige la révision du producteur, la tête terminale et le point de contrôle historique choisis par une voie indépendante. Le comparateur SQLite vérifie les mêmes preuves natives que la génération directe. Il alterne l’ordre des recherches sur un seul hôte, avec caches chauds après construction de l’index, et mesure séparément le coût de construction. Il refuse aussi la substitution d’une racine ou d’un identifiant de Job.
