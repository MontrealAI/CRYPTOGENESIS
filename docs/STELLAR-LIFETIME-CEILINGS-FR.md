# Limites à long terme et expansion de capacité

[English](STELLAR-LIFETIME-CEILINGS.md) · [Inventaire vérifiable](evidence/stellar-lifetime-inventory.json) · [Sept campagnes initiales](STELLAR-QUALIFICATION.md) · [Reconstitution des sources](STELLAR-SOURCE-REPLAY.md)

Le recensement de la révision `abdaf14e20653b5c0851b255694d9a6163e724fd` couvre 1 330 chemins suivis et examine 854 fichiers source et de configuration. Il relève 2 470 limites possibles, dont 1 828 demandent encore une interprétation. Chaque chemin, y compris les exclusions, conserve son objet Git et sa méthode d’examen. Le comportement des fournisseurs externes, l’infrastructure physique et tous les états possibles à l’exécution dépassent la portée de cette méthode.

La révision `20d71b4250ea843688c04c0eb50a5f6336c4efd4` comptait 2 080 observations sur 1 062 chemins. L’examen RC.4 en comptait 2 350 sur 1 204 chemins. Les sept campagnes archivées à la révision `269004a16f0e64817557adf7693503d78c243107` conservent des reçus individuels. L’archive des sources contient 21 commits sous cinq références. [Dossier RC.4](CIVILIZATION-READINESS-FR.md) · [Registre historique](../evidence/stellar-hosted/269004a16f0e/stellar-register.json)

## RC.6 publiée et révision de travail

| Source | Chemins suivis | Fichiers examinés | Observations candidates | À interpréter |
|---|---:|---:|---:|---:|
| RC.6 publiée, `04df8a947cb398bf7f7e5063e96fb0fa8d15e014` | 1 231 | 814 | 2 397 | 1 770 |
| Révision de travail, `abdaf14e20653b5c0851b255694d9a6163e724fd` | 1 330 | 854 | 2 470 | 1 828 |

Exécutez `python -m qualification.stellar_lifetime_review --compare-release ../stellar-version-comparison` pour reconstruire hors ligne les deux recensements complets. La comparaison conserve les occurrences multiples et ignore la simple renumérotation des lignes lorsque l’expression source demeure identique. [Comparaison des révisions](evidence/stellar-lifetime-release-comparison.json)

## Trois limites et leurs conditions de résolution

| Mécanisme | Admission observée | Refus ou persistance | Essai requis |
|---|---|---|---|
| Mandats ordinaires financés | Quatre commanditaires, 257 mandats et 523 certificats. Chaque ligne close réserve encore 2 048 octets. | À 17 pages et 526 336 octets réservés, le 258e mandat dépasse le budget en octets. Les 257 lignes demeurent après résolution. | Migrer ou compacter les données sous autorisation, préserver les preuves historiques et la protection contre la réutilisation, puis restaurer les engagements. [Essai complet](SPONSOR-BOUND-JOB-CAPACITY-FR.md) |
| Révocation des identifiants de transport | Le lecteur du manifeste accepte 32 identités retirées et 32 empreintes historiques distinctes pour un rôle. | Le 33e rôle et la 33e empreinte ont été refusés séparément. Le redémarrage ultérieur exige la conservation des révocations. L’essai portait sur le lecteur. | Éprouver un répertoire authentifié, le refus de réintroduction et un redémarrage réel au-delà de cette limite. [Protocole](EMERGENCE-ACTIVE-ROSTER-RESTART.md) |
| Horloge civile monétaire | De 1970-01-01 à 9999-12-31T23:59:59Z inclusivement. | Les secondes immédiatement hors des deux bornes ont été refusées. Les droits dépendent de l’heure certifiée du déploiement. | Versionner l’ère et vérifier le calcul en mois civils ainsi que les droits déjà acquis. [Implémentation](../cryptogenesis/monetary_constitution.py) |

## Reproduire dans une copie authentifiée

Conservez l’identité de la révision de référence par un canal de confiance. Dans la copie contenant le guide, exécutez les commandes ci-dessous. La première crée temporairement une copie locale exacte et utilise uniquement Git et la bibliothèque standard Python. Elle vérifie les empreintes, les cinq références historiques, les reçus des sept campagnes et le résultat des 257 mandats. La seconde expérience exécute les lecteurs de formats de la révision d’origine.

```sh
python -m qualification.stellar_lifetime_review --rebuild-census ../stellar-census
git worktree add --detach ../stellar-frozen abdaf14e20653b5c0851b255694d9a6163e724fd
python qualification/stellar_lifetime_boundaries.py ../stellar-frozen
```

Le répertoire produit contient `source-coverage.json` et `source-limits.csv`. Pour contrôler des fichiers déjà conservés, exécutez `python -m qualification.stellar_lifetime_review --census-directory ../stellar-census`. La vérification de l’attestation du diffuseur et la reproduction opérationnelle des campagnes ont leurs propres procédures. [Procédures](STELLAR-QUALIFICATION.md) · [Reçu des formats](evidence/stellar-lifetime-format-boundaries.json)

## Examen par mécanisme

Chaque ligne de l’inventaire indique les fichiers, leurs objets Git, leurs empreintes SHA-256, les preuves obtenues et les conditions de résolution. Les liens ouvrent directement le composant principal.

| ID | Observation et épreuve restante | Source |
|---|---|---|
| LC-01 | Réserve institutionnelle: seize positions par page, au plus 256 pages. Migrer les engagements en cours avec leurs preuves et leurs droits. | [cryptogenesis/active_commissions.py](../cryptogenesis/active_commissions.py) |
| LC-02 | Mandats ordinaires: le 258e est refusé par le budget en octets; les 257 lignes closes restent présentes. Tester la compaction et la non-réutilisation. | [sovereign_compute/native_jobs.py](../sovereign_compute/native_jobs.py) |
| LC-03 | Le financement Prague possède ses propres droits de dépense. Une migration entre réserves doit reconnaître un engagement une seule fois. | [qualification/commission_pool.py](../qualification/commission_pool.py) |
| LC-04 | Le registre a certifié 32 776 comptes. L’expansion, la disponibilité et la restauration sous forte asymétrie exigent un nouvel essai. | [cryptogenesis/native_accounts.py](../cryptogenesis/native_accounts.py) |
| LC-05 | Les pages réservées couvrent aussi la croissance future des enregistrements. Migrer un contrat vivant avec ses fonds et son état. | [cryptogenesis/application_storage.py](../cryptogenesis/application_storage.py) |
| LC-06 | Huit cadres Wasm et douze cadres Prague ont été exercés dans des profils distincts. Les budgets de calcul et les contrôles de mutation restent indispensables. | [sovereign_compute/runtime.py](../sovereign_compute/runtime.py) |
| LC-07 | Les sessions bornées se reprennent sous mandat; vérifier la révocation, les sous-délégations et les dépenses concurrentes. | [sovereign_compute/mandate_resume.py](../sovereign_compute/mandate_resume.py) |
| LC-08 | Huit réponses par page. Vérifier la complétude des index indépendants et la validité des droits à la hauteur choisie. | [sovereign_compute/capability_index.py](../sovereign_compute/capability_index.py) |
| LC-09 | Les 65 renouvellements mesurent le journal. Une nouvelle implémentation requiert ses propres preuves et une restauration des engagements historiques. | [cryptogenesis/evolution_registry.py](../cryptogenesis/evolution_registry.py) |
| LC-10 | Les tailles de message et le budget par bloc limitent une opération. Une nouvelle représentation doit préserver les octets déjà signés. | [cryptogenesis/codec.py](../cryptogenesis/codec.py) |
| LC-11 | La conservation et les autorisations monétaires restent exécutoires. Une hausse de capacité ne crée aucun droit d’émission. | [cryptogenesis/monetary_constitution.py](../cryptogenesis/monetary_constitution.py) |
| LC-12 | Les profils à quatre ou sept validateurs ont des seuils distincts. Tester la relève et les pannes entre sites administrativement indépendants. | [qualification/roster_restart.py](../qualification/roster_restart.py) |
| LC-13 | L’énumération des contrôles et l’archive de cinq références identifient précisément les sources. Faire signer l’acceptation opérationnelle séparément. | [qualification/testnet_release_roster.py](../qualification/testnet_release_roster.py) |
| LC-14 | La conservation exacte des données et les comparateurs gelés n’établissent pas à eux seuls la véracité scientifique ni une amélioration générale. | [cryptogenesis/research_storage.py](../cryptogenesis/research_storage.py) |
| LC-15 | Un engagement cryptographique ne garantit pas la disponibilité des octets. Restaurer après la perte d’un fournisseur indépendant. | [cryptogenesis/commission_archive.py](../cryptogenesis/commission_archive.py) |
| LC-16 | Les mesures locales dépendent de la machine. Instrumenter mémoire, réseau, énergie et coûts aux sites réellement admis. | [qualification/populated_performance.py](../qualification/populated_performance.py) |
| LC-17 | Une partition d’index ne possède pas d’autorité monétaire. L’admission de domaines indépendants exige des réservations et un rapprochement vérifiables. | [qualification/partitioned_checkpoint.py](../qualification/partitioned_checkpoint.py) |
| LC-18 | Une signature sur un actif ne mesure pas une livraison. Obtenir les droits, l’étalonnage, l’inspection indépendante et la décision de règlement. | [sovereign_compute/omega_assets.py](../sovereign_compute/omega_assets.py) |
| LC-19 | Le recensement indique aussi les exclusions. Affecter chaque observation ouverte à un responsable et éprouver l’épuisement sur le composant faisant autorité. | [qualification/stellar_limits.py](../qualification/stellar_limits.py) |
| LC-20 | Le manifeste de redémarrage conserve au plus 32 rôles retirés et 32 empreintes par rôle. Un nouveau format doit préserver toutes les révocations. | [qualification/roster_restart.py](../qualification/roster_restart.py) |
| LC-21 | La réserve admet deux à quatre évaluateurs distincts. Vérifier l’indépendance institutionnelle et la relève sans effacer les décisions antérieures. | [cryptogenesis/omega_reserve.py](../cryptogenesis/omega_reserve.py) |
| LC-22 | Le format d’horloge civile s’arrête fin 9999. Une nouvelle ère devra conserver ordre, échéances et droits acquis. | [cryptogenesis/monetary_constitution.py](../cryptogenesis/monetary_constitution.py) |
| LC-23 | Qualifier les fournisseurs, adaptateurs et appareils séparément, puis vérifier les anciennes signatures après un remplacement autorisé. | [qualification/provider_compatibility.py](../qualification/provider_compatibility.py) |

Le tableau couvre les quinze disciplines constitutionnelles et les quatorze catégories de capacité. Une mise en exploitation ou un usage financier exige la décision appropriée au profil considéré.
