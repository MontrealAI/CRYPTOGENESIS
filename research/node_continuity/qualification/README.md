# NODE · Independent readback / Vérification indépendante

**EN** — Use a trusted full checkout and a private local temporary directory outside Git. This is a one-host Debian 13 AMD64 measurement. The sample uses Python 3.12.16 with venv, Git, OpenSSL 3.5.10, libsodium and Node.js 24.24.0. No real credentials or network access are needed. The headless test uses only a loopback TLS server with a disposable identity and the public archive. Obtain the outer package digest separately before running.

**FR-CA** — Utilisez une copie complète de confiance et un dossier temporaire privé hors du dépôt. Ces mesures proviennent d’un seul hôte Debian 13 AMD64. L’essai utilise Python 3.12.16 avec venv, Git, OpenSSL 3.5.10, libsodium et Node.js 24.24.0. Aucun accès Internet ni justificatif réel n’est requis. L’essai sans interface graphique emploie un serveur TLS sur la boucle locale, une identité jetable et l’archive publique. Obtenez séparément l’empreinte du paquet avant l’essai.

```sh
q=research/node_continuity/qualification
python3 -IB "$q/qualify.py" "$PWD" --heights 20 64
python3 -IB "$q/check_headless.py" "$HEADLESS_ZIP" --sha256 "$TRUSTED_SHA256"
```

* **R3.18** — Reassemble all three works in the first manifest. Check the separate collection manifest only. Match all 163 HOLD entries in the reader with their evidence anchors and verify the selected 26 titles in case-links.json. This is a cross-reference, without an operational decision.
* **RC9** — Compare both ZIPs against the fixed pins from scripts/test_y_portal.py, all enclosed digests and the source/tree markers. Use separate clean installations. Recheck every installed payload member and the wallet’s local stand-in for a lost response. In each installation independently verify the public TEST-Y H15 signatures, links and transaction identities with OpenSSL. Compare the two outputs. Neither this signature check nor the browser executes the historical VM.
* **Separate full-round TEST fixtures** — Run the existing disposable evolution drill, with fresh synthetic roles. Copy the witnessed transport, discard the source, refuse a truncated copy, restore the complete copy, discard it, and read the restored store in a new process. Compare the first receipt, final state, history, authorized transitions and supply. The fixture requires at least 20 heights to exercise its eras. Keys, IDs, commitments and timings vary by run. Its mandate and two changes of witness policy do not establish R3.18 adoption or authorization. No second physical machine or power-loss durability is implied.
* **Headless** — Kill the process waiting for its fourth TLS range. Damage one of three cached segments and remove the origin. Resume from two complementary local copies. Check the exact H13 receipt after both copies disappear, refuse a damaged final archive, then rebuild it from authenticated cached segments alone. The number of rejected fragments may depend on directory order. No live discovery is involved.
* **Hosted** — The RC9 file contains selected public observations for the original source only. Use the job IDs appended to the run URL as /job/ID. The two Linux architecture jobs must agree on their history digest and first receipt. Independently compare the validator and cold reader anchor. The hosted checks use one common administrative domain. A local attempt to repeat the disposable validator stopped when the Unix socket could not be created.

**Portée** — Les 163 cas de la version R3.18 restent en attente. Les 26 rapprochements ne modifient aucune décision. Chaque installation RC9 vérifie les signatures et les reçus publics du bloc 1 au bloc 15, sans réexécuter les contrats. Les essais natifs distincts reprennent les tours complets de consensus. Après la suppression des fichiers sources, la copie incomplète est refusée, la copie intégrale est restaurée, puis le premier reçu est retrouvé dans un nouveau processus. Les identifiants et les mesures varient d’un essai à l’autre. L’essai sans interface graphique confirme aussi la reprise du téléchargement interrompu et la reconstruction des dix fragments après la disparition des deux sources. Les essais hébergés de la RC9 relèvent d’une administration commune. Ici, le système a refusé la création de la socket Unix du validateur d’essai. Aucune garde indépendante, validation publique, disponibilité actuelle ni autorisation financière n’est établie.

A complete staged directory can be checked against a separately trusted SHA-256 of its outer manifest.

```sh
python3 -IB "$q/check_edition.py" "$PUBLIC_NODE_DIRECTORY" --sha256 "$TRUSTED_MANIFEST_SHA256"
```

This checks the directory, nested archives, manifest, provenance outputs, dependencies, both language menus and the offline worker payload under Node.js. It compares the three original transfers against the independent installed Python observation. The script executes code from the distribution, so establish the trusted digest first.

Vérifiez l’empreinte du manifeste par une voie indépendante avant de lancer cet essai. Le script exécute le code de la distribution avec Node.js. Il compare entre autres les menus de téléchargement, les dépendances et les trois virements historiques. La mise en page dans un navigateur doit être vérifiée séparément.

**Hosted CI** — With the normal Explorer tree already staged on port 8765, run `python3 -IB research/node_continuity/qualification/check_staged.py` from the checkout root. The script reuses the repository’s disposable ChromeDriver launcher, compares every download to a fresh build and tests both language pages plus the standalone reader over HTTP. This test requires Chrome, ChromeDriver and Node.js 24. File-scheme and physical-device support remain separate questions.

**Intégration continue** — L’essai compare chaque fichier à une nouvelle compilation et vérifie les pages anglaise et française ainsi que le lecteur autonome sur le serveur HTTP de préparation. Il requiert Chrome, ChromeDriver et Node.js 24. L’ouverture locale par le protocole fichier et les appareils physiques restent à vérifier.

To repeat the larger isolated fixture in large-history.json use `--heights 640`. Pour reproduire l’essai distinct sur 640 blocs, utilisez `--heights 640`. The measurement uses one temporary filesystem and two sequential cleanup steps. It does not simulate a storage power failure.
