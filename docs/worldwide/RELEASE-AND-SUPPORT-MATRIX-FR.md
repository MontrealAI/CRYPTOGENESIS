# Matrice des versions et de la prise en charge

<a id="profiles"></a>

## Choisir un profil d’exploitation

| Profil et autorité | Preuves disponibles et périmètre | Admission |
|---|---|---|
| Développement local, particulier | Paquet RC.5 publié, portefeuille local et comptes temporaires. Les exemples à quatre et sept validateurs rejouent trois blocs chacun. | GO pour évaluation sans valeur. |
| Une organisation, exploitant inscrit | Validateur CPU, observateur sans clé de signature, sauvegarde et reprise isolée. Une administration est un domaine de panne. | Logiciel préparé; site réel à qualifier par inscription, panne et restauration. |
| International sans valeur, organisations inscrites | Cible à cinq voix sur sept et politique de témoins distincte. WAN direct, reprise après perte fournisseur et coût exigent des mesures sur site. | Mise en service externe en attente. |
| Observateur/archives indépendants, dépositaire | Vérification publique et restauration disponibles. Indépendance physique, administrative et objectifs hors site restent propres au site. | GO pour évaluation historique; service indépendant en attente. |
| Fondation financière, propriétaire et autorités | Finalité, garde, conservation, reprise, avis sécuritaires et juridiques et genèse autorisée requis. | NO-GO. |
| Compute financier, autorité d’exécution | Moteur, comptabilisation, isolation, bornes d’usage et opérations financées exigent un examen distinct. | NO-GO. |
| Actifs et Frontier Capture financiers, autorité commerciale | Droits, unicité des paiements, acceptation indépendante, règlement, remboursement et coûts exigent une mise en service. | NO-GO. |
| Défense institutionnelle, institution propriétaire | Évaluation défensive hors ligne sur entrées autorisées; un pilote sur site exige l’approbation de l’institution. | Évaluation uniquement. |

<a id="platforms"></a>

## Identités des versions et plateformes mesurées

La version publique utilisée est RC.5, source `2804e9019a705b4ba2ef26cc6242256f7c985040`. Ses contrôles consommateurs Linux, macOS et Windows ont exercé les paquets publiés. Le binaire Linux amd64 exige son environnement CPython qualifié, bibliothèque standard comprise. Le paquet Python est un chemin vérifié séparément. Utilisez l’ABI et le relevé logiciel correspondant au profil natif ou conteneur. iOS et Android natifs, dispositifs de garde physiques/HSM et service international actif demeurent des profils à qualifier séparément. La révision RC.6 `41115a5a4383d9f4aab3ba38b0ec492114fb5c22` est le candidat inspecté pour ces guides. Leur diffusion ne publie ni n’autorise ce candidat. [RC.5 publiée](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5) · [Candidat](https://github.com/MontrealAI/CRYPTOGENESIS/commit/41115a5a4383d9f4aab3ba38b0ec492114fb5c22)

<a id="assurance"></a>

## Comprendre le périmètre testé

Téléchargement, attestation de publication, installation Python, diagnostic fournisseur, rejeux à quatre/sept, préparation du service natif et restauration publique ont été exercés en environnement contrôlé. Le contrôle local de syntaxe systemd ne produit pas un reçu de service actif. L’exploitant doit fournir inscription actuelle, empreintes authentifiées, chemins de service approuvés et garde, puis tester les commandes privilégiées sur l’hôte autorisé. Mesurez latence, capacité et coût sur chaque topologie de production retenue. [Mesures d’exploitation](../SCALABILITY-AND-PERFORMANCE-FR.md)

[Régénérer les guides et le PDF ou vérifier le kit hors ligne](BUILD.md)
