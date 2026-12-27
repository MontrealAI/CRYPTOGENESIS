# SOVEREIGN Ω · 8.8.8rc7

[English](README.md)  ·  [Version TEST hors ligne non signée](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-omega-8.8.8rc7-offline-test)  ·  [Compte rendu](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8123213389)

**27 décembre 2026 · Les 28 contrôles principaux ont réussi. Les transactions publiques restent suspendues.**

| Réseau | État |
| --- | --- |
| [LIGHT 00001](https://montrealai.github.io/CRYPTOGENESIS/fr.html#light-testnet) | Dernière relecture documentée au bloc 5, avec 10 000 TEST. Le paiement de 7 TEST et les frais de 9 TEST sont distincts de la demande de 25 TEST en attente. Ne pas la renvoyer. Conserver l’état initial du navigateur, les journaux, les réservations et la restauration déjà utilisée. |
| [Constitutionnel](https://montrealai.github.io/CRYPTOGENESIS/fr.html#constitutional-testnet) | Aucun des 29 contrôles de terrain validé. Aucune des 72 heures d’autonomie attestée. Confirmer le texte adopté et l’identité distincte, quatre validateurs indépendants hors AWS, trois témoins et des réviseurs indépendants. |

[Reçu historique](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8098266367) · [Relève du contrôleur unique](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-8120689607) · [Appel aux bénévoles](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-8094245789)

## Distribution vérifiée

Sous Linux x86-64, le lecteur d’archives 3.3.3 r11-stop1 vérifie un exemple distinct de six blocs. Le portefeuille a été installé sous Linux, Windows x64 et macOS sur processeurs Intel et Apple. Les quatre plateformes ont refusé d’écraser une installation existante. Aucun profil de réseau actif n’est fourni. Une empreinte identifie un fichier sans authentifier l’opérateur.

[Source](https://github.com/MontrealAI/CRYPTOGENESIS/tree/629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136) · [#387](https://github.com/MontrealAI/CRYPTOGENESIS/pull/387) · [Contrôles principaux](https://github.com/MontrealAI/CRYPTOGENESIS/commit/629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136/checks) · [Quatre installations et téléchargements publics](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52125604126)

| Élément | Identifiant |
| --- | --- |
| Git | `629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136` |
| Git tree | `2437253fabcc9ff1dba876868f59692d82943d43` |
| ZIP SHA-256 | `460cdcaead57d310e65ea8651ba21573a489d888ba2a394d756e4f082443e1fc` |
| NODE SHA-256 | `d6432ca8eb558ba99dd910c7dc4d3b2c037524f83926cc4781fdcc5b72bab3a1` |
| WALLET SHA-256 | `7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b` |

## Essais sur données jetables

- [Actions simultanées](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52113370777) · Deux réponses HTTP 503 après règlement. Les demandes simultanées ont produit un seul paiement de 1 TEST. Deux nouveaux profils en anglais et en français ont retrouvé et vérifié le reçu. Cet essai ne prouve rien sur la demande initiale de 25 TEST.
- [Reprise native et IPFS](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52119277431) · Bloc 123 en 183 secondes avec 13 redémarrages. Une réplique a restauré l’archive au bloc 20 après retrait du fournisseur IPFS initial.
- [Essais des témoins](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52112558133) · Six points de contrôle et 12 approbations dans deux essais isolés antérieurs. Le volume de garde a été conservé. L’exclusion d’une copie distincte de ce volume sur un hôte de remplacement reste à démontrer.
- [Qualification générale](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52119277463) · La suite générale compte 1 710 tests dont 12 omis et six contrôles de transport supplémentaires réussis. Les 12 cas omis ont réussi séparément, sept localement et cinq sur des hôtes dédiés. Les essais locaux interrompus sont exclus des réussites.
- [Récupération du portefeuille](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52126211556) · [Lecture du code QR](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52126148284) · L’identité restaurée a permis de vérifier sept certificats sans les coffres d’origine. Les anciennes clés de récupération ont été refusées.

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

[Sources et empreintes des archives](evidence.json) · Les archives ZIP publiques d’origine sont conservées intactes dans l’artefact Actions. Vérifier SHA256SUMS après extraction. Aucune de ces pièces n’autorise un paiement, une nouvelle tentative, un changement de garde ni une nouvelle Genèse.
