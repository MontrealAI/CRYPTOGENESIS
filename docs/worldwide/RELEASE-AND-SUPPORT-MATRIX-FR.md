# Matrice des versions et de la prise en charge

**La sauvegarde planifiée RC.6 d’origine a échoué dans le profil systemd testé sous Ubuntu 24.04.5.** La minuterie horaire a lancé le service, qui a quitté avec le code 1 avant de créer un instantané. La procédure propre à la version décrit la reprise manuelle sans clé et le complément local vérifié pour RC.6. La mise en service physique et la reprise automatique sur un site exigent encore une sauvegarde planifiée réussie et une restauration indépendante sur place. [Procédure par version et preuves](DISASTER-RECOVERY-FR.md#scheduled-backups)

<a id="profiles"></a>

## Choisir un profil d’exploitation

| Profil et autorité | Preuves disponibles et périmètre | Admission |
|---|---|---|
| Développement local, particulier | Installez le paquet Python authentifié et utilisez des comptes temporaires. Le 3 décembre 2026, les cohortes à quatre et à sept validateurs de RC.5 et de RC.6 ont chacune rejoué trois blocs. | GO pour évaluation sans valeur. |
| Une organisation, exploitant inscrit | Le service horaire RC.6 d’origine a quitté avec le code 1. Le complément RC.6 et l’unité qui lui succède ont chacun créé par minuterie un instantané de 16 fichiers à la hauteur 14 dans l’invité. La restauration sans clé a retrouvé la tête conservée. | Mise en service physique et reprise automatique en attente. Exiger une sauvegarde planifiée réussie et une restauration indépendante sur le site. |
| International sans valeur, organisations inscrites | Cible à cinq voix sur sept et politique de témoins distincte. WAN direct, reprise après perte fournisseur et coût exigent des mesures sur site. | Mise en service externe en attente. |
| Observateur/archives indépendants, dépositaire | Vérification publique et restauration disponibles. Indépendance physique, administrative et objectifs hors site restent propres au site. | GO pour évaluation historique; service indépendant en attente. |
| Fondation financière, propriétaire et autorités | Finalité, garde, conservation, reprise, avis sécuritaires et juridiques et genèse autorisée requis. | NO-GO. |
| Compute financier, autorité d’exécution | Moteur, comptabilisation, isolation, bornes d’usage et opérations financées exigent un examen distinct. | NO-GO. |
| Actifs et Frontier Capture financiers, autorité commerciale | Droits, unicité des paiements, acceptation indépendante, règlement, remboursement et coûts exigent une mise en service. | NO-GO. |
| Défense institutionnelle, institution propriétaire | Évaluation défensive hors ligne sur entrées autorisées; un pilote sur site exige l’approbation de l’institution. | Évaluation uniquement. |

<a id="published-releases"></a>

## Étiquettes publiées avec installation observée

Chaque ligne provient d’une installation locale complète du paquet Python et du diagnostic de son fournisseur pour une publication immuable. Choisissez l’étiquette autorisée par son nom. Confirmez la révision source complète et le SHA-256 du manifeste par le canal distinct de votre autorité de publication. Le reçu fournit l’identifiant de publication, les empreintes des artefacts téléchargés et le résultat réel sur l’hôte. Le dossier et la publication ont un éditeur commun. L’indépendance organisationnelle et l’exploitation réelle exigent des preuves distinctes. [Sélection et installation](VALIDATOR-OPERATOR-GUIDE-FR.md#select-release)

<!-- installed-release-receipts -->

| Étiquette publiée (UTC) | Révision source | SHA-256 du manifeste | Reçu d’exploitation |
|---|---|---|---|
| [sovereign-testnet-v0.1.0-rc.5](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5) · 2026-12-03T06:13:30Z | `2804e9019a705b4ba2ef26cc6242256f7c985040` | `630ec3244430cb862f610a1ec60ca1a6395150d21876ae07ba81499eeff69e5f` | [Paquet et fournisseur](../../evidence/worldwide-operator-selector-rc5.json) · [Preuves de rejeu (ZIP)](../../evidence/worldwide-operator-selector-rc5.zip) |
| [sovereign-testnet-v0.1.0-rc.6](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.6) · 2026-12-03T17:38:30Z | `04df8a947cb398bf7f7e5063e96fb0fa8d15e014` | `6faf28a1bc5e3d41383b0fbd8862725273e534a38d8a6742498c5e510b1c6b8b` | [Paquet et fournisseur](../../evidence/worldwide-operator-selector-rc6.json) · [Preuves de rejeu (ZIP)](../../evidence/worldwide-operator-selector-rc6.zip) |

<!-- /installed-release-receipts -->

<a id="platforms"></a>

## Plateformes mesurées et révision historique

Le 3 décembre 2026, les tâches de consommation Linux, macOS et Windows de RC.5 ont exercé ses paquets publiés à la révision `2804e9019a705b4ba2ef26cc6242256f7c985040`. L’application autonome Linux amd64 exigeait sa bibliothèque CPython et sa bibliothèque standard qualifiées. L’installation du paquet Python a suivi une procédure vérifiée séparément. Pour une autre étiquette, consultez ses propres tâches de consommation réussies, l’ABI native ou conteneur et la nomenclature logicielle associée. iOS, Android, la garde matérielle/HSM et l’exploitation internationale réelle exigent une qualification propre au déploiement. [Publication RC.5](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5) · [Vérification des consommateurs](../PUBLISHED-RC-VERIFICATION.md)

La révision candidate ayant servi de base documentaire le 3 décembre 2026 était `41115a5a4383d9f4aab3ba38b0ec492114fb5c22`. Cette référence historique identifie du code et des mesures cités. Retrouvez l’identité de publication officielle de RC.6 ou RC.7 par son étiquette immuable, son manifeste et son reçu d’installation. [Révision historique](https://github.com/MontrealAI/CRYPTOGENESIS/commit/41115a5a4383d9f4aab3ba38b0ec492114fb5c22)

<a id="assurance"></a>

## Comprendre le périmètre testé

Pour la référence RC.5 du 3 décembre 2026, des environnements contrôlés ont exercé le téléchargement, l’attestation de publication, l’installation Python, le diagnostic fournisseur, les rejeux à quatre et sept, la préparation du service natif et la restauration publique. Pour une version ultérieure, consultez son reçu afin d’identifier les opérations réellement exécutées. Le contrôle local de syntaxe systemd ne produit pas un reçu de service actif. L’exploitant doit fournir inscription actuelle, empreintes authentifiées, chemins de service approuvés et garde, puis tester les commandes privilégiées sur l’hôte autorisé. Mesurez latence, capacité et coût sur chaque topologie de production retenue. [Mesures d’exploitation](../SCALABILITY-AND-PERFORMANCE-FR.md)

[Régénérer les guides et le PDF ou vérifier le kit hors ligne](BUILD.md)
