# SOVEREIGN Ω v3.3.3 TESTNET | Community 00001 — portable launch handoff

**Status, 23 December 2026 (Montréal): public opening pending. Valueless TEST only.** This document is a deployment index and qualification checklist, not authorization to operate the original network.

[English](#english) · [Français](#français)

## English

### Start here

Choose the task you actually want to perform:

| Goal | Entry point | Status |
| --- | --- | --- |
| Check the published artifacts | [Read-only Docker verifier](../deploy/community-test-verifier/README.md) | Existing inactive verifier |
| Reproduce disposable recovery | [Docker recovery quick-start](../deploy/community-test-portable/README.md) | Existing disposable H3 fixture, not the live chain |
| Build and verify the public source/stock kit | [Source kit builder and Docker verifier](../deploy/community-test-public-kit/README.md) | Candidate packaging; hosted Docker verification pending |
| Rebuild the authenticated inactive package | [Independent reproduction runbook](COMMUNITY-TEST-00001-REPRODUCTION.md#reproduce-from-an-empty-machine) | Historical pinned qualification |
| Review the current public-window candidate | [Candidate runbook, exact revision](https://github.com/MontrealAI/CRYPTOGENESIS/blob/58da7969fb615fcf5aed68f83ca5305a5127bc47/research/genesis_test/browser_visitor_service/PUBLIC-WINDOW.md) | Live integration and release qualification pending |

No public URL or full live Docker deployment is asserted by these entries. Do not operate the original chain from disposable fixtures.

### Current evidence and continuity

The founder-operated Community TEST 00001 pilot uses the original v3.3.3 native core and 10,000 valueless TEST. The latest field-reported certified floor is Block 5, not Block 3. The original 100 TEST grant was finalized once; the distinct Block 4 registration and Block 5 payment are reported final. [Settlement evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8016369994) · [Retained proof archive evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8016564288) · [Four restored databases evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8017833264).

The published recovery result does not establish permanent availability of the custody service. Current public funding and window integration are newer candidates, not a released live deployment. [Bilingual wallet revision](https://github.com/MontrealAI/CRYPTOGENESIS/commit/8ee9863e07df24863e7e59f4731d1c7032faf7d8) · [Latest integration revision at this checkpoint](https://github.com/MontrealAI/CRYPTOGENESIS/commit/58da7969fb615fcf5aed68f83ca5305a5127bc47).

### Release acceptance

A future qualified public TEST release must make it possible for an independent engineer with an empty supported machine to obtain and authenticate the public software, read one bilingual quick-start, reproduce an isolated test, and deploy an explicitly authorized existing-chain installation with independently supplied state and custody. The release must not depend on the original operator's chat history or working directory.

Record the following with exact source and artifact identity, independently reproduced results, and honest applicability:

- One versioned deployment package covering the required roles and their supported installation and update paths. Clearly label supported machine architectures and prerequisites. Separate the public software, disposable fixtures and protected operational state.
- One bilingual start page for installation, verification, status, operation, clean stop, restart, recovery, upgrade and troubleshooting; clear expected results and safe failure messages. No secrets or live authority in images, examples, logs or release archives.
- Authenticated images or reproducible image builds, pinned dependencies, checked artifact identities, and a fresh clean-machine download/reproduction record. A disposable-only result must never be labeled as original-chain operation.
- Original-chain continuity and independently supported recovery from the latest certified head, preserving all balances, receipts, outstanding obligations and operational journals. Reconciliation rather than resubmission after uncertain results. Preserve the distinct immutable historical evidence; no new Genesis for this pilot.
- Public access via one qualified bilingual HTTPS entrance, ordinary browser verification, truthful availability and a verified safe closeout. Cost and authority requirements remain those of the approved operation.
- Normal reviewed integration into canonical main, complete applicable checks, authenticated TEST release and independent fresh-download acceptance. Keep the historical founding release unchanged. Report remaining failures or unavailable prerequisites explicitly.

Check [decisions](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) and [evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) before using any historical field instructions. No additional implementation or operational qualification is claimed by this document.

## Français

### Commencer ici

| Objectif | Point d'entrée | État |
| --- | --- | --- |
| Vérifier les artefacts publiés | [Vérificateur Docker en lecture seule](../deploy/community-test-verifier/README.md) | Vérification inactive existante |
| Reproduire une reprise jetable | [Guide rapide Docker](../deploy/community-test-portable/README.md) | Scénario jetable H3, non la chaîne réelle |
| Construire et vérifier le paquet source public | [Constructeur et vérificateur Docker](../deploy/community-test-public-kit/README.md) | Paquet candidat; validation Docker hébergée en attente |
| Reconstruire le paquet inactif authentifié | [Guide de reproduction indépendante](COMMUNITY-TEST-00001-REPRODUCTION.md#reproduce-from-an-empty-machine) | Qualification historique épinglée |
| Examiner le candidat pour la fenêtre publique actuelle | [Guide du candidat à la révision exacte](https://github.com/MontrealAI/CRYPTOGENESIS/blob/58da7969fb615fcf5aed68f83ca5305a5127bc47/research/genesis_test/browser_visitor_service/PUBLIC-WINDOW.md) | Intégration réelle et qualification de la publication en attente |

Aucun lien public ni déploiement Docker réel complet n'est attesté par ces points d'entrée. Ne jamais exploiter la chaîne d'origine à partir d'un scénario jetable.

### État et continuité

Le pilote communautaire TEST 00001 exploité par le Fondateur utilise le noyau natif v3.3.3 d'origine et 10 000 TEST sans valeur monétaire. Le dernier bloc certifié rapporté sur le terrain est le bloc 5, non le bloc 3. Le versement initial de 100 TEST a été finalisé une seule fois; l'inscription distincte du bloc 4 et le paiement du bloc 5 sont rapportés finalisés. [Preuve du règlement](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8016369994) · [Preuve de l'archive conservée](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8016564288) · [Preuve des quatre bases restaurées](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8017833264).

La reprise rapportée ne garantit pas la disponibilité permanente du service de garde. Les nouvelles intégrations publiques sont des candidats, non une distribution publique de production qualifiée. [Révision du portefeuille bilingue](https://github.com/MontrealAI/CRYPTOGENESIS/commit/8ee9863e07df24863e7e59f4731d1c7032faf7d8) · [Dernière révision d'intégration à ce point](https://github.com/MontrealAI/CRYPTOGENESIS/commit/58da7969fb615fcf5aed68f83ca5305a5127bc47).

### Critères d'acceptation de la publication

La distribution TEST publique qualifiée devra permettre à un ingénieur indépendant, sur une machine compatible vierge, de récupérer et d'authentifier le logiciel public, de suivre un guide bilingue, de reproduire un essai isolé et de déployer une installation de la chaîne existante expressément autorisée avec les données et la garde fournies séparément. Elle ne doit dépendre ni des conversations ni du répertoire de travail de l'opérateur d'origine.

- Un paquet versionné couvrant les rôles nécessaires, l'installation et la mise à jour, les architectures et prérequis pris en charge; séparation du logiciel public, des scénarios jetables et des données protégées.
- Un point d'entrée bilingue pour installer, vérifier, consulter l'état, exploiter, arrêter, redémarrer, restaurer, mettre à jour et dépanner; résultats attendus et messages d'échec clairs. Aucun secret ni pouvoir opérationnel dans les images, exemples, journaux ou archives publiques.
- Images authentifiées ou reconstructions reproductibles, dépendances épinglées, identité des artefacts vérifiée et preuve d'un téléchargement et d'une reproduction depuis une machine vierge. Ne jamais assimiler un résultat jetable à l'exploitation réelle.
- Continuité et reprise indépendamment étayées depuis la dernière tête certifiée, avec conservation des soldes, reçus, obligations et journaux. Réconcilier plutôt que resoumettre un résultat incertain; conserver les preuves historiques immuables. Aucune nouvelle Genèse pour ce pilote.
- Une adresse HTTPS publique bilingue qualifiée, vérification ordinaire dans le navigateur, affichage honnête de la disponibilité et fermeture sécurisée vérifiée. Respecter les conditions de coût et d'autorisation applicables.
- Intégration normale revue dans la branche canonique, vérifications applicables réussies, publication TEST authentifiée et acceptation indépendante du téléchargement. Conserver la publication fondatrice historique inchangée; signaler explicitement les échecs et prérequis manquants.

Consulter les [décisions](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) et [preuves](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) avant toute procédure historique. Ce document n'atteste aucune mise en œuvre ni qualification opérationnelle supplémentaire.
