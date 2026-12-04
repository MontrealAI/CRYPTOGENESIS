# Verify the published valueless RC

The RC.8 consumer selects `sovereign-testnet-v0.1.0-rc.8`. Its verification branch starts at the independently selected immutable release commit on canonical `main`. After publication, creating or updating `verification/sovereign-testnet-v0.1.0-rc.8` starts three fresh GitHub-hosted runners with read permissions. The Linux runner obtains separate producer heads and replays native account expansion, the Wasm and Prague programs, the 159-contract storage qualification, the Prague runtime transition and Frontier Capture. [Prior releases](https://github.com/MontrealAI/CRYPTOGENESIS/releases) · [Frontier Capture](PROOF-OF-FRONTIER-CAPTURE.md)

Après la publication de la RC.8, la branche `verification/sovereign-testnet-v0.1.0-rc.8` part de la révision immuable confirmée. Trois machines GitHub distinctes téléchargent et authentifient les fichiers. Linux utilise les têtes publiées séparément pour rejouer l’expansion du registre natif, les calculs Wasm et Prague, la qualification des 159 contrats, la transition Prague et la preuve de capture de frontière. [Programmabilité](UNIVERSAL-PROGRAMMABILITY-FR.md) · [Preuve de capture de frontière](PROOF-OF-FRONTIER-CAPTURE-FR.md)

Each runner compares the branch's common ancestor with `main` against the published tag, downloads the release files for its platform and authenticates the manifest against the publisher workflow, signed source commit and release branch. A separately pinned public Git commit supplies the Network 001 archive digest, chain ID, height and terminal tip.

Every runner verifies the standalone bilingual worldwide kit against Git, the copy in `operator-documentation.zip`, and each file listed in the kit’s own manifest. On Linux, `portable-verification.json` also records the four sponsor-bound outcomes and four RC.5 outcomes, the individual Job IDs, installed wheel digest, source and separate checkpoint. Each 25-block history reconciles 36 test units commissioned, 31 paid, five refunded and zero reserved, with 3,724 separately accounted fees and a conserved supply of 260,000.

Chaque système vérifie la trousse mondiale bilingue contre Git, l’exemplaire inclus dans `operator-documentation.zip` et chaque fichier du manifeste interne. Sous Linux, `portable-verification.json` conserve aussi quatre décisions pour les mandats liés au commanditaire et quatre décisions de la RC.5, leurs identifiants de mandat, les empreintes du paquet Python, les révisions et les points de contrôle. Chacun des historiques réconcilie 36 unités d’essai engagées, 31 versées, cinq remboursées, aucune en réserve, 3 724 unités de frais comptabilisées séparément et une quantité totale conservée de 260 000.

The Linux consumer also downloads the immutable RC.6 Capture archive, its signed manifest and provenance. It requires the prior release commit to be an ancestor of the successor. It checks the original main-push producer head and authenticates all four RC.6 receipts with the released RC.8 wheel. The Linux job retains these predecessor inputs in `rc6/` alongside its portable verification receipt. The independently retained pins cover the immutable release ID and source, signed manifest, provenance, history artifact, original producer and checkpoint ZIP. This preserves the checkpoint after Actions artifact expiry.

Le vérificateur Linux télécharge également l’archive Capture immuable de la RC.6, son manifeste signé et sa provenance. Il confirme que la révision antérieure appartient à l’historique de la RC.8, vérifie la tête du producteur d’origine et authentifie les quatre reçus de la RC.6 avec le paquet Python publié de la RC.8. L’archive du travail Linux conserve ces entrées dans `rc6/` avec le reçu de vérification. Les empreintes indépendantes couvrent l’identifiant immuable et la révision, le manifeste signé, la provenance, l’archive historique, le producteur d’origine et son point de contrôle. Celui-ci reste ainsi disponible après l’expiration des artefacts Actions.

## CIVILIZATION GENESIS R01

The Linux consumer installs the downloaded wheel with its pinned Civilization dependencies outside the source checkout. It replays the original height-29 receiver and compares the result and synthetic decision controls against the separately downloaded exact-source main-push records. Obtain the checkpoint digest from that producer or a separately retained witness commitment. With Python 3.12+, OpenSSL 3.5, libsodium and libseccomp on Linux, run these commands in a fresh virtual environment after authenticating the released files.

Le vérificateur Linux installe la roue Python téléchargée et ses dépendances Civilization épinglées en dehors du dépôt source. Il rejoue le dossier public à la hauteur 29 et compare le résultat et les contrôles de décision synthétiques aux enregistrements du producteur de la révision exacte sur `main`, téléchargés séparément. Obtenez l’empreinte auprès de ce producteur ou d’un témoin qui l’a conservée séparément. Exécutez ces commandes sous Linux, dans un nouvel environnement virtuel avec Python 3.12+, OpenSSL 3.5, libsodium et libseccomp, après avoir authentifié les fichiers publiés.

```sh
python -m pip install './cryptogenesis_omega-0.1.0-py3-none-any.whl[civilization]'
python -m pip check
sovereign-civilization-replay civilization-genesis-r01-h29.zip \
  --sha256 "$INDEPENDENT_H29_PIN" --output r01-replayed.json
cmp r01-replayed.json civilization-genesis-r01-h29-readback.json
```

The receiver ends with the funded 3,200 TEST successor obligation. It records a simulated sale, a modeled deficit and zero external commercial receipts. It predates the successor verdict. [R01 evidence scope](CIVILIZATION-GENESIS-R01.md)

Le dossier se termine par le financement de 3 200 TEST du mandat suivant. Il présente une vente simulée, un déficit modélisé et des recettes commerciales externes nulles. Il précède le verdict scientifique sur la suite. [Portée des preuves R01](CIVILIZATION-GENESIS-R01-FR.md)

| Runner | Work performed on downloaded bytes |
| --- | --- |
| Linux x86-64 | Entire release inventory, source and documentation reproduced from Git, OCI config and layer hashes, off-checkout wheel, installed wallet, downloaded validator ELF and historical replay. Original main-push artifacts supply separate checkpoints for rights, metered use, payments, governed evolution, programmability and monetary arithmetic. |
| macOS | Installed application bundle, off-checkout wheel, native provider diagnostics, historical replay and desktop wallet journey with local validator peers. The app uses the documented Homebrew prerequisites. |
| Windows x64 | Installed self-contained wallet, wheel with the bundle's native libraries, historical replay and desktop wallet journey with the Windows signed-certificate fixture. |

All wallets exercise valueless funding, transfer, exact retry, rotation and recovery. The Linux and macOS browser journeys start four local mTLS peers. A passing Linux replay establishes agreement with the separately obtained checkpoints and canonical code. Producing and verifying those checkpoints on the same hosting platform shares a trust dependency. The verification run creates no new financial authority.

Retain the verification-run URL and its commit together with the three `published-rc-consumer-*` job archives. The files record the immutable release ID, source, platform, digests and native observations. The Linux archive also contains the upstream producer IDs and replay results. A job may upload partial diagnostics after failure. Require three successful jobs before reporting a three-platform result.

## Operator release verification / Vérification de publication par l’exploitant

Use the current selector from a reviewed source checkout and a GitHub CLI version that supports `gh attestation verify` with source, release branch and workflow constraints. Obtain a separately authenticated `operator-release-pins.json` with the `tag`, full `source_sha` and `manifest_sha256` for RC.8. The selector bundled in the immutable RC.8 worldwide kit supports RC.5 through RC.7. Use the updated selector below for RC.8.

Utilisez le sélecteur actuel d’une révision examinée et une version de GitHub CLI qui peut limiter `gh attestation verify` à une révision, une branche de publication et un flux de travail précis. Obtenez par un canal authentifié distinct le fichier `operator-release-pins.json` contenant `tag`, `source_sha` au complet et `manifest_sha256` pour la RC.8. Le sélecteur de la trousse mondiale immuable de la RC.8 couvre les versions RC.5 à RC.7. Pour la RC.8, utilisez le sélecteur à jour ci-dessous.

```sh
python3 scripts/verify_operator_release.py \
  --tag sovereign-testnet-v0.1.0-rc.8 \
  --pins operator-release-pins.json \
  --output operator-rc8-verification
```

Retain `operator-release.json` and `manifest-attestation.json` from the fresh output directory. They record the verified download and publisher, before installation. Use the installation and replay checks above to verify operation on the target host.

Conservez `operator-release.json` et `manifest-attestation.json` dans le nouveau répertoire de sortie. Ils attestent le téléchargement vérifié et sa provenance avant l’installation. Utilisez les étapes d’installation et de relecture ci-dessus pour vérifier le fonctionnement sur la machine cible.
