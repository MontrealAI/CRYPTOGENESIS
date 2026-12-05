# Valueless RC.9 publication / Publication sans valeur de la RC.9

[English](#english) · [Français](#français)

## English

RC.9 includes governed Prague V5 storage and certified reads of execution time, native units, receipts and logs. Wallet previews for Prague v4 and V5 use the next block height with the last certified timestamp and slot. They leave the certified ledger and balances intact.
At clock activation, slot zero is the certified anchor. The wallet labels the earliest EVM preview time, one second after the anchor at slot one. The projection applies only to the preview.

On governed V5 nodes, `/health` and `/state` render each EVM account’s storage as a JSON object with its authenticated `root` and populated-slot `count`. Use the storage proof API and an independently trusted state root to verify an individual slot. [Governed storage and proofs](STATE-TRANSCENDENCE.md)

### Publish the reviewed revision

1. Record independent approval and exact-source qualification for the integration and packaging changes. Select the final canonical `main` revision and retain its successful main-push results. The publisher checks 25 workflows and all 87 job records. Its enrolled policy allows named conditional skips for the Explorer deploy job and the dispatch-only full state history.
2. Have a repository administrator verify that Immutable Releases is enabled and configure the repository-scoped `Administration: read` credential as the Actions secret `IMMUTABILITY_READ_TOKEN`. The publisher checks the live setting before creating a draft and again before making it public.
3. Set `release/sovereign-testnet-v0.1.0-rc.9` to the reviewed canonical SHA. Require successful assembly, attestation and publication. For an interrupted publication, retain the draft’s numeric release ID and use it to resume the same release.

### Verify and install the public assets

1. Obtain the tag, approved source SHA and manifest SHA-256 from an independent trusted record. Save them as `tag`, `source_sha` and `manifest_sha256` in `operator-release-pins.json`.
2. Run the command below from the reviewed checkout. It verifies the immutable release, publisher attestation and signed inventory, and downloads the operator assets. Retain `operator-release.json` and `manifest-attestation.json`.
3. Run **Verify published valueless RC on clean machines** at `verification/sovereign-testnet-v0.1.0-rc.9` with the same full source SHA. Retain successful consumer receipts for Linux, macOS and Windows. The Linux consumer also exercises governed V5 storage growth from the downloaded wheel and verifies its state and original receipts.
4. Install the verified package for your platform using the wallet or operator guide. RC.9 is for valueless testnet operation. The live real-clock settlement and production commissioning have their own acceptance records.

[English wallet guide](WALLET-EN.md) · [Ubuntu operator guide](UBUNTU-TESTNET-SERVICES.md) · [Commissioning](OMEGA-ASCENSION.md)

## Français

La RC.9 comprend le stockage gouverné de Prague V5 et la lecture certifiée du temps d’exécution, des unités natives, des reçus et des journaux. Les aperçus du portefeuille pour Prague v4 et V5 utilisent la hauteur du bloc suivant avec l’horodatage et le créneau certifiés. Ils laissent intacts le registre certifié et les soldes.
À l’activation de l’horloge, le créneau zéro est l’ancre certifiée. Le portefeuille affiche le premier horodatage possible de l’aperçu EVM, une seconde après l’ancre au créneau un. La projection s’applique uniquement à l’aperçu.

Sur les nœuds V5 gouvernés, `/health` et `/state` présentent le stockage de chaque compte EVM sous forme d’objet JSON avec sa racine authentifiée `root` et le nombre de cases occupées `count`. Utilisez l’API de preuve de stockage et une racine d’état issue d’une source de confiance indépendante pour vérifier une case. [Stockage gouverné et preuves](STATE-TRANSCENDENCE.md)

### Publier la révision examinée

1. Consignez l’approbation indépendante et la qualification des révisions exactes pour les changements d’intégration et de préparation. Sélectionnez la révision finale de `main` et conservez les résultats de sa poussée. Le flux de publication vérifie les 25 flux et les 87 résultats de travaux. Les règles inscrites permettent de sauter conditionnellement le déploiement de l’explorateur et la reconstitution complète de l’historique d’état, qui se déclenche manuellement.
2. Faites confirmer par un administrateur du dépôt que les versions immuables sont activées et faites enregistrer l’accès `Administration: read` limité au dépôt dans le secret Actions `IMMUTABILITY_READ_TOKEN`. Le flux vérifie le paramètre avant la création de l’ébauche et avant la mise en ligne.
3. Faites pointer `release/sovereign-testnet-v0.1.0-rc.9` vers la révision canonique examinée. Exigez la réussite de l’assemblage, de l’attestation et de la publication. Après une interruption, conservez l’identifiant numérique de l’ébauche pour reprendre la même publication.

### Vérifier et installer les fichiers publics

1. Obtenez l’étiquette, le SHA de la révision approuvée et l’empreinte SHA-256 du manifeste auprès d’une source de confiance indépendante. Inscrivez-les dans `operator-release-pins.json` avec les clés `tag`, `source_sha` et `manifest_sha256`.
2. Exécutez la commande ci-dessous à partir de la révision examinée. Elle vérifie l’immuabilité, l’attestation de publication et l’inventaire signé, puis télécharge les fichiers d’exploitation. Conservez `operator-release.json` et `manifest-attestation.json`.
3. Lancez **Verify published valueless RC on clean machines** sur `verification/sovereign-testnet-v0.1.0-rc.9` avec le même SHA complet. Conservez les reçus de réussite sous Linux, macOS et Windows. Le vérificateur Linux exerce aussi la croissance du stockage gouverné V5 avec le paquet téléchargé et authentifie son état et les reçus d’origine.
4. Installez le paquet vérifié pour votre plateforme en suivant le guide du portefeuille ou du nœud. La RC.9 est destinée aux essais sans valeur financière. Le règlement en temps réel et la mise en service en production disposent de leurs propres dossiers d’acceptation.

[Guide du portefeuille](WALLET-FR.md) · [Guide d’exploitation Ubuntu](UBUNTU-TESTNET-SERVICES-FR.md) · [Mise en service](OMEGA-ASCENSION.md)

## Verification command / Commande de vérification

```sh
python3 scripts/verify_operator_release.py \
  --tag sovereign-testnet-v0.1.0-rc.9 \
  --pins operator-release-pins.json \
  --output operator-rc9-verification
```
