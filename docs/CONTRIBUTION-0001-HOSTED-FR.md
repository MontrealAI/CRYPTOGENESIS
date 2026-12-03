# Contribution 0001 sur trois machines hébergées

Le mandat publié pour `sovereign-contribution-0001` demande de reconstituer des sommes authentifiées à partir de cinq historiques signés, de vérifier trois requêtes autorisées dans un processus distinct et de conserver les contrôles négatifs. Cet exercice mesure cette décision technique avec des identités fictives d’examen et d’inscription sous une seule administration. Le ticket nº 5 requiert encore un examinateur externe, inscrit et administré séparément. L’exercice ne comporte aucun financement, octroi, paiement ou dépôt de candidature. [Mandat publié](https://github.com/MontrealAI/CRYPTOGENESIS/blob/f3ae6ff0ae3a81116262f3394e931bfa631c3fe5/evidence/contribution-genesis/commission-0001/proof-job.json) · [Examen externe](https://github.com/MontrealAI/CRYPTOGENESIS/issues/5)

| Tâche hébergée | Éléments remis au processus hors ligne | Trace publique |
| --- | --- | --- |
| `review-complete` | Vérificateur historique exact, mandat signé, cinq historiques compressés originaux et fichiers associés | L’examinateur signe le résultat observé. Une acceptation native couvre la reconstitution exacte et les contrôles négatifs. |
| `review-missing` | Mêmes vérificateur et mandat. Quatre originaux sont disponibles. Le manifeste signé désigne le cinquième. | L’avis défavorable signé désigne l’original dont l’absence a arrêté le processus historique. Le format d’acceptation historique reste intact. |
| `verify-receipts` | Deux réponses publiques signées, cinq originaux, relevé des tâches GitHub et valeurs de référence réservées au destinataire | Nouvelle relecture, vérification des signatures, rejet de trois substitutions, identifiants des démarrages, liens et durées réelles. |

Les tâches s’exécutent successivement lors d’un envoi sur `research/hosted-contribution-0001`. Chaque processus reçoit uniquement ses entrées en lecture seule. Son réseau se limite à l’interface de bouclage. Il crée dans son dossier temporaire deux clés de simulation, une pour l’examen et une pour l’inscription. Seules les preuves publiques en sortent. Les clés sont ensuite supprimées. Aucun examinateur ne reçoit la réponse de son homologue ni les valeurs de référence du destinataire. Les machines chargent les petits fichiers d’appui figés et les quatre ou cinq historiques requis, sans copier l’ensemble du dépôt.

Chaque décision signée consigne l’intervalle UTC et la durée mesurée par l’horloge monotone autour du véritable audit. Les délais historiques des processus détachés restent de 45 secondes et ceux des sondes de 15 secondes. Le destinataire rattache ces intervalles aux tâches GitHub publiées et exige trois identifiants de démarrage distincts. Son relevé saisit la dernière tâche en cours. Le résultat final de GitHub atteste sa conclusion. L’ancien essai en émulation logicielle intégrale qui a atteint les 45 secondes et l’avis défavorable antérieur restent disponibles séparément. Le SHA-256 du dossier bilingue antérieur est `5338656a022c4d45fd1b7f7391b6e0debf6d67dc904237db9707c6968a130165`.

## Relire une exécution terminée

Relever le commit et l’identifiant de l’exécution dans GitHub Actions. Récupérer l’archive d’origine `contribution-0001-receiver`, avec `complete.json`, `missing.json`, `jobs.json` et `receiver.json`. Comparer son URL de registre et son SHA-256 à ceux du relevé indépendant. Sous Linux x86-64, utiliser Python 3.11 ou ultérieur, Bubblewrap, libseccomp, libsodium et OpenSSL 3.5. Le processus historique trouve OpenSSL à l’emplacement `/usr/bin/openssl` dans son environnement en lecture seule.

```sh
set -eu
D=qualification/hosted_contribution_0001
T=$(mktemp -d)
python3 -B "$D/kit.py" build-support . "$T/historical-support.zip"
cmp "$D/historical-support.zip" "$T/historical-support.zip"
python3 -B "$D/kit.py" prepare complete "$T/historical-support.zip" "$T/source" --repo .
python3 -B "$D/receiver.py" readback receipt/receiver.json receipt/complete.json receipt/missing.json receipt/jobs.json "$T/source" "$T/local-readback.json"
cat "$T/local-readback.json"
```

La copie locale doit contenir les objets Git `5e05719bff622346e18e5e739d41135dea5f0440` et `f3ae6ff0ae3a81116262f3394e931bfa631c3fe5`. Sans `--repo .`, la préparation télécharge uniquement les historiques publics nécessaires. Pour répéter un exercice sur une seule machine, créer les contextes avec `rehearsal.py context`, préparer un répertoire par rôle avec `kit.py prepare`, lancer `rehearsal.py review` séparément pour les deux cas puis `receiver.py receive` avec les réponses publiques. Le relevé identifie alors le démarrage commun.

La clé publique Ed25519 de l’émetteur historique est `MCowBQYDK2VwAyEAZ31wGDDuRw7hCCR6F0JRawl97FBTyWwOOZijr4TtsK0=`. Le SHA-256 du mandat signé est `e970ac99d6200604dd3981245467743f317213fac34215f8f35930c98cd6cac6` et celui du manifeste historique publié est `6f22d05cdcfdf519db2ccaa6fe85e1cfd7ee7bbec86df9610dcd6581e0dd6af7`. [Vérificateur historique](https://github.com/MontrealAI/CRYPTOGENESIS/blob/f3ae6ff0ae3a81116262f3394e931bfa631c3fe5/qualification/contribution_genesis/commission.py) · [Historiques originaux](https://github.com/MontrealAI/CRYPTOGENESIS/tree/5e05719bff622346e18e5e739d41135dea5f0440/tests/fixtures/historical)
