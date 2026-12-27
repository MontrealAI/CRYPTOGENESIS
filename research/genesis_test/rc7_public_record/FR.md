# SOVEREIGN Ω · 8.8.8rc7

[English](README.md)  ·  [Version TEST hors ligne](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-omega-8.8.8rc7-offline-test-desktop)  ·  [Compte rendu](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8128816462)

**27 décembre 2026 · Les 28 contrôles principaux ont réussi. Les transactions publiques restent suspendues.**

| Réseau | État |
| --- | --- |
| [LIGHT 00001](https://montrealai.github.io/CRYPTOGENESIS/fr.html#light-testnet) | Dernière relecture documentée au bloc 5, avec 10 000 TEST. Le paiement de 7 TEST et les frais de 9 TEST sont distincts de la demande de 25 TEST en attente. Ne pas la renvoyer. Conserver l’état initial du navigateur, les journaux, les réservations et la restauration déjà utilisée. |
| [Constitutionnel](https://montrealai.github.io/CRYPTOGENESIS/fr.html#constitutional-testnet) | Aucun des 29 contrôles de terrain validé. Aucune des 72 heures d’autonomie attestée. Confirmer le texte adopté et l’identité distincte, quatre validateurs indépendants hors AWS, trois témoins et des réviseurs indépendants. |

[Reçu historique](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8098266367) · [Relève du contrôleur unique](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-8128600028) · [Appel aux bénévoles](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-8094245789)

## Version de bureau actuelle

Utilisez le ZIP de bureau ci-dessous dans un nouveau dossier privé. Vérifiez son empreinte et la preuve de compilation fournie séparément. La trousse de reprise Linux est facultative. Gardez les dossiers et les blocages antérieurs. Le bilan Linux fix1 ci-dessous concerne la version précédente.

[Téléchargement](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-omega-8.8.8rc7-offline-test-desktop) · [28/28](https://github.com/MontrealAI/CRYPTOGENESIS/commit/4a00e385e5cbab752546a9a5a5f81bd63c74bdc5/checks) · [État sur le terrain](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8127633272)

**Desktop SHA-256** `4c6b32d0b9af1c77908b4de2d8eaae454982a656cf7575cf29d89b8a160461a5`

## Linux fix1 · TEST hors ligne non signé

Utilisez le ZIP corrigé dans un nouveau dossier privé. Le premier installateur Linux perdait son lien vers Python après le nettoyage. Conservez les dossiers et les paiements en attente. Sous Linux x86-64, le nœud corrigé a relu une archive distincte de six blocs. Sur Windows x64, Mac Intel et Mac à puce Apple, le portefeuille a redémarré deux fois avec les bibliothèques natives fournies séparément. Aucun profil de réseau actif.

[Logiciel · 28/28](https://github.com/MontrealAI/CRYPTOGENESIS/commit/629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136/checks) · [Installation · 27/27](https://github.com/MontrealAI/CRYPTOGENESIS/commit/887bff076cbccfd9175e05f02f5c06fac01152fc/checks) · [Linux](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52134402549) · [Windows + macOS](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52142746107) · [HTTPS](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52142657296) · [Guide](https://github.com/MontrealAI/CRYPTOGENESIS/blob/887bff076cbccfd9175e05f02f5c06fac01152fc/research/genesis_test/rc7_restart/README.md)

| Élément | Identifiant |
| --- | --- |
| Git | `629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136` |
| Git tree | `2437253fabcc9ff1dba876868f59692d82943d43` |
| Git · Linux fix1 | `887bff076cbccfd9175e05f02f5c06fac01152fc` |
| ZIP SHA-256 | `0c22b91841a9b5d1b93a25bd8e946a23e5c5f1faf26bb7b8e255fce07d540516` |
| NODE SHA-256 | `d6432ca8eb558ba99dd910c7dc4d3b2c037524f83926cc4781fdcc5b72bab3a1` |
| WALLET SHA-256 | `7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b` |

## Essais sur données jetables

- [Actions simultanées](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52113370777) · Deux réponses HTTP 503 après règlement. Les demandes simultanées ont produit un seul paiement de 1 TEST. Deux nouveaux profils en anglais et en français ont retrouvé et vérifié le reçu. Cet essai ne prouve rien sur la demande initiale de 25 TEST.
- [Reprise native et IPFS](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52119277431) · Bloc 123 en 183 secondes avec 13 redémarrages. Une réplique a restauré l’archive au bloc 20 après retrait du fournisseur IPFS initial.
- [Essais des témoins](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52112558133) · Six points de contrôle et 12 approbations dans deux essais isolés antérieurs. Le volume de garde a été conservé. L’exclusion d’une copie distincte de ce volume sur un hôte de remplacement reste à démontrer.
- [Qualification générale](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52119277463) · La suite générale compte 1 710 tests dont 12 omis et six contrôles de transport supplémentaires réussis. Les 12 cas omis ont réussi séparément, sept localement et cinq sur des hôtes dédiés. Les essais locaux interrompus sont exclus des réussites.
- [Récupération du portefeuille](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52126211556) · [Lecture du code QR](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52126148284) · L’identité restaurée a permis de vérifier sept certificats sans les coffres d’origine. Les anciennes clés de récupération ont été refusées.

## Vérifications hors ligne distinctes

L’enveloppe de bureau possède sa propre preuve de compilation. Le complément Linux a préservé les réservations après une importation interrompue et la perte du fichier natif correspondant. Dans les deux sens, la reprise bilingue a retrouvé l’identifiant avant le règlement et vérifié une seule admission. Ces essais ne couvrent ni une restauration globale à une date antérieure ni les appareils actifs en parallèle. Utilisez des exportations chiffrées complètes dans un nouveau dossier. Ne renvoyez aucune demande LIGHT.

[#394 desktop](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52155305160) · [#394 recovery](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52155304732) · [Linux fix1 / #394](delivery.json)

## Registre constitutionnel · Les 29 contrôles restent ouverts

[Procédure sur le terrain](https://github.com/MontrealAI/CRYPTOGENESIS/blob/629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136/qualification/v888_evidence/FIELD.md) · Les deux ordinateurs du fondateur doivent demeurer hors ligne pendant toute la période et leur état doit être attesté.

| Contrôle | Preuve attendue |
| --- | --- |
| `constitution.allocation` | Reconstituer indépendamment les cinq allocations approuvées à partir de la Genèse. |
| `constitution.authority` | Authentifier le texte adopté et en démontrer l’application. |
| `constitution.conservation` | Rapprocher l’émission, les paiements et les frais après la reprise. |
| `constitution.succession` | Examiner l’admissibilité, les conflits et les obligations en cours lors de la relève. |
| `operations.custody` | Restaurer sous contrôle indépendant et exclure les anciens signataires. |
| `operations.renewal` | Observer des renouvellements successifs lorsque les deux ordinateurs du fondateur sont hors ligne. |
| `operations.replacement` | Remplacer un hôte et rapprocher les journaux sans ces ordinateurs. |
| `operations.shutdown` | Vérifier l’arrêt manuel et automatique, le nettoyage, la conservation de l’état et les coûts. |
| `node.archive` | Retirer la passerelle initiale et restaurer une archive indépendante. |
| `node.bootstrap` | Authentifier la version, la provenance de l’image, la Genèse et l’installation neuve. |
| `node.finality` | Démontrer le quorum et le refus des votes insuffisants sur les hôtes en service. |
| `node.partition` | Réunir les pairs isolés et vérifier l’unicité de l’historique. |
| `wallet.english` | Effectuer le parcours HTTPS en anglais jusqu’à la vérification du reçu. |
| `wallet.french` | Effectuer le parcours HTTPS en français jusqu’à la vérification du reçu. |
| `wallet.duplicates` | Perdre une réponse et vérifier l’unicité du numéro de séquence et du reçu. |
| `wallet.recovery` | Restaurer sur un autre appareil physique après renouvellement des attestations. |
| `settlement.native` | Rapprocher un reçu natif, les soldes et les frais sur le réseau en service. |
| `settlement.independent` | Obtenir deux confirmations distinctes du navigateur et de l’opérateur natif. |
| `settlement.isolation` | Confirmer la séparation des identités et historiques de LIGHT et de SOV. |
| `settlement.continuity` | Vérifier un reçu initial après mise à niveau et remplacement de l’infrastructure. |
| `resilience.downgrade` | Vérifier le rejet des nouvelles opérations fondées sur des règles retirées. |
| `resilience.incident` | Mesurer les délais de suspension, de confinement et de reprise autorisée. |
| `resilience.migration` | Reproduire indépendamment la transition approuvée du vérificateur. |
| `resilience.replay` | Relire l’historique selon les règles applicables à chaque hauteur. |
| `productivity.baseline` | Définir au préalable la tâche, les unités, la comparaison, la précision, les échecs et les seuils. |
| `productivity.cost` | Comptabiliser le calcul, l’énergie, le travail, les matériaux et les essais infructueux. |
| `productivity.outcome` | Faire valider le résultat mesuré par un tiers indépendant. |
| `productivity.replication` | Reproduire indépendamment et documenter l’incertitude et les résultats défavorables. |
| `productivity.rights` | Vérifier les droits, le consentement et l’autorisation de réinvestir. |

[Distribution actuelle](delivery.json) · [Sources historiques RC7](evidence.json) · Les archives ZIP publiques d’origine sont conservées intactes dans l’artefact Actions. Vérifier SHA256SUMS après extraction. Aucune de ces pièces n’autorise un paiement, une nouvelle tentative, un changement de garde ni une nouvelle Genèse.
