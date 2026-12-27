# NODE ∞ + WALLET ∞ · Linux x86-64 · TEST RC7

[Install in English or French](START.md) · [Workflow](../../../.github/workflows/test-rc7-pair.yml) · [Expected ZIP digest](PAIR.sha256)

This recipe fixes the software source to the [protected RC7 merge](https://github.com/MontrealAI/CRYPTOGENESIS/commit/629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136). The recipe revision is separate. The installer cannot issue a grant, commission validators or activate SOV. The original 25 TEST request stays on hold. Keep the original wallet and all pending records. Do not retry.

Use only an independently reviewed recipe and digest. Check both jobs for its exact commit before using a hosted build. Download the Actions artifact and unwrap the transport ZIP once. Check the **inner** SOVEREIGN-TEST-RC7-Pair.zip against PAIR.sha256 before extraction. Artifacts expire after 14 days. To reproduce the identical inner ZIP later, work from a clean checkout of the recipe. Use Git, Bash, CPython 3.12.16 with venv, Node.js 24.24.0 and npm. The commands use a fresh local worktree, need the RC7 Git object and install the locked build dependencies. Keep output outside either checkout.

Cette recette utilise la révision protégée RC7. Sa propre révision identifie les outils d’assemblage. Le paquet TEST est non signé. Il ne met aucun réseau en service. Conservez le portefeuille et la demande initiale de 25 TEST sans la renvoyer.

Vérifiez les deux tâches du flux pour la révision exacte de la recette. Extrayez l’archive de transport d’Actions, puis comparez le ZIP **intérieur** à l’empreinte de PAIR.sha256 obtenue séparément. Les archives expirent après 14 jours. Pour reproduire le même ZIP depuis une copie propre, utilisez Git, Bash, CPython 3.12.16 avec venv, Node.js 24.24.0 et npm. Le dépôt doit contenir la révision RC7. Ces commandes créent un dossier distinct et installent les outils de compilation. Le paquet final s’installe hors ligne.

```bash
set -eu
umask 077
pair="$PWD/research/genesis_test/rc7_pair"
work=$(mktemp -d)
git worktree add --detach "$work/software" 629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136
python3 -I -m venv "$work/env"
py="$work/env/bin/python"
"$py" -Im pip install --force-reinstall --no-deps --only-binary=:all: --require-hashes \
  -r "$work/software/research/genesis_test/constitutional_testnet/requirements-build.txt"
(cd "$work/software/wallet-adapters/browser" && npm ci --ignore-scripts --no-fund --no-audit)
cd "$work"
"$py" -IB "$pair/build.py" "$work/software" "$work/SOVEREIGN-TEST-RC7-Pair.zip"
sha256sum --check "$pair/PAIR.sha256"
python3 -IB "$pair/accept.py" "$work/SOVEREIGN-TEST-RC7-Pair.zip" "$(cut -c1-64 "$pair/PAIR.sha256")"
```

Use a persistent CPython installation for the lifetime of the installed environments. The receiving runner changes the path of its extracted test kit after the installer exits. It replays the archive under a fresh home, checks the exact checkpoint, supply and disabled signing, then opens the installed wallet twice on loopback with the same empty TEST profile. Each time, the HTML, styles and both scripts must match the wheel byte for byte. The test closes the wallet and checks that its temporary launch marker was removed. It never creates a key or submits a payment. This checks both entry points independently of the installer’s report. Keep your own extracted kit for its browser files. This recipe differs from the original offline release discussed in [#390](https://github.com/MontrealAI/CRYPTOGENESIS/pull/390).

Conservez votre installation de CPython pendant toute la durée d’utilisation des environnements. Après la fin de l’installation, le test déplace sa trousse puis relit l’archive avec un nouveau dossier personnel. Il compare le point de contrôle et le solde total, vérifie que la signature est désactivée et ouvre deux fois le portefeuille local avec le même profil TEST vide. Les quatre fichiers servis à chaque démarrage doivent correspondre aux octets du paquet Python. Le test ferme le portefeuille et vérifie la suppression du fichier de session. Aucune clé ni transaction n’est créée. Gardez votre trousse pour les fichiers du navigateur. Cette recette est distincte de la version initiale visée par le correctif [#390](https://github.com/MontrealAI/CRYPTOGENESIS/pull/390).

The build and installation runners share administration. The acceptance process uses historical blocks and a simulated lost wallet reply on a temporary local account. No desktop, browser, relay, signer or gateway starts on installation. Neither the job nor the ZIP replaces release provenance, authorization for field use, independent custody or a live receipt.

Les deux exécutants ont une administration commune. La vérification utilise des blocs historiques et simule la perte d’une réponse. L’installation ne démarre aucun service. Ni le flux ni le ZIP ne confèrent d’autorisation, de garde indépendante ou de preuve de règlement en service.
