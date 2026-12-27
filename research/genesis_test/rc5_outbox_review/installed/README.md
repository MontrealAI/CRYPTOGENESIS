# SOVEREIGN Ω · RC5 Linux recovery wallet · TEST only

This Linux companion installs a separate command, **sovereign-rc5-recovery**. It shares the exact Constitutional TEST runtime and keeps the original wallet and release files intact. Use a new private directory and disposable keys. The companion accepts only research profiles and local HTTP gateways at `127.0.0.1`. It cannot open Community TEST 00001 or resolve a live grant. Do not import operational material.

## Install and verify

Use the original [RC5 TEST build](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684398/artifacts/17950943725) and the companion from the separate TEST job. Authenticate the original delivery using the [RC5 procedure](https://github.com/MontrealAI/CRYPTOGENESIS/blob/d37e36e4130af21227073d7869d2114cdccaa4ed/research/genesis_test/constitutional_testnet/INSTALLED.md). The local reference environment is Linux amd64 with Python 3.12.16, OpenSSL 3.5.10 and libsodium. The digest checks below additionally detect a mismatched installation.

In a fresh directory with both wheels, use the following commands.

```sh
set -eu
umask 077
unset PYTHONPATH
base=cryptogenesis_omega_constitutional_test-8.8.8rc5-py3-none-any.whl
app=sovereign_rc5_recovery_test-8.8.8rc5.post1-py3-none-any.whl
printf '%s  %s\n' dc740950a2ef6c606044b13aeca1a5591d414716cc8de8f9b132ce61b30eb825 "$base" \
  8f30e0a86c89fd47155149638c21015fd7127a8f3c5ed0f819f7c7491ebdb713 "$app" | sha256sum -c -
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export CRYPTOGENESIS_LIBSODIUM=/usr/lib/x86_64-linux-gnu/libsodium.so.23
printf '%s  %s\n' 95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO" \
  85e2e494494f4f50c4b6d2b4ae90e885da1bfdefd52c4cc5767fd10abff62505 "$CRYPTOGENESIS_LIBSODIUM" | sha256sum -c -
python3 -m venv trial
trial/bin/python -Im pip install --no-index --no-compile --no-deps "$base" "$app"
trial/bin/sovereign-rc5-recovery --check
trial/bin/sovereign-rc5-recovery --data-dir "$PWD/test-only" --launch
```

The final command opens a local window. Keep its session URL private. The companion verifies 988 runtime files before startup, checks the installation location, rejects a coinstalled ordinary distribution and takes the exclusive native vault lock. Use the same dedicated TEST directory on restart. No hosted profile, operator key or trial gateway is included in the wheel.

## Recover a payment

Open **Activity**. Compare the exact ID with your independent record. **Verify** reads locally certified history. The original file and a temporary link appear once. An unknown response does not authorize a second submission. Preserve temporary files. Use **Network** to refresh history before reviewing the receipt again. You can remove a restored ID or an ordinary outbox copy only after local verification and explicit confirmation while the checkpoint remains current.

## Move to a fresh TEST wallet

1. Finish all writing on the first device. In **Vault**, select one vault, enter its passphrase and download the encrypted portable backup. Close the first wallet. Keep the original directory intact.
2. In a fresh installation, connect to the same independently pinned research profile. Synchronize the current blocks and, if necessary, earlier certified blocks. Restore the downloaded file under a local vault name and compare the IDs in **Activity**. Repeat for each vault you need.
3. The file includes one encrypted vault and the retained payment IDs and sender or fee-sponsor reservations for the entire selected network. It contains no signed payment envelopes. If restore stops after recording reservations, retry with the same file and name. A conflicting reservation, missing historical proof or full combined outbox prevents the import. Never delete the outbox to clear a hold.

The backup covers only the moment of export. It cannot coordinate two writable devices or cover a later submission. Old key-only backups cannot transfer an outbox. When opening an earlier companion directory with this build, the launcher updates its format marker under the wallet lock. This prevents a previous companion from silently ignoring imported IDs. Use a disposable copy for this test and keep the only original closed.

## Reproduce without a live network

Check out the commit recorded in `SOURCE`. Set `Q` to the absolute path of `research/genesis_test/rc5_outbox_review/installed` in that checkout. From the installation directory, run the following. The console trial creates its own temporary profile, local gateway, disposable keys, witnesses and native certificates. It closes them at the end.

```sh
trial/bin/python -Bu "$Q/check_build.py" "$base" rebuilt
cmp "$app" "rebuilt/$app"
trial/bin/python -Bu "$Q/check_console.py"
trial/bin/python -Bu "$Q/check_portable.py"
trial/bin/python -Bu "$Q/../check_portable_limits.py"
```

The optional `check_browser.py` and `check_portable_browser.py` also need Playwright 1.62.0 with Chromium. They exercise a lost reply, a process restart and a transfer between separate TEST directories in both language directions. The capacity check uses 128 synthetic records with 256 account labels. The simulated validator roles share one host. No independent operator, real iPhone, sustained uptime or live settlement is claimed. The wheel is unsigned TEST material and conveys no production authority.

## Français · Portefeuille de reprise pour Linux

Installez les deux fichiers dans un environnement isolé en suivant les commandes ci-dessus. Utilisez un nouveau dossier privé et des clés jetables. Seuls les profils d’essai sans valeur et les relais locaux sur `127.0.0.1` sont acceptés. À chaque démarrage, la commande vérifie les 988 fichiers du logiciel de base. Le portefeuille d’origine reste intact.

Après une interruption, rouvrez le même dossier d’essai. Dans **Activité**, comparez l’identifiant à votre copie indépendante et choisissez **Vérifier**. Si le reçu manque, actualisez l’historique dans **Réseau**. Ne renvoyez pas le paiement. Conservez les fichiers temporaires. Vous pouvez retirer un identifiant restauré ou une copie ordinaire uniquement après vérification locale du reçu, avec votre confirmation et un point de contrôle à jour.

Pour changer d’appareil, cessez tout envoi, exportez une sauvegarde chiffrée par coffre puis fermez le portefeuille d’origine. Conservez le dossier original intact. Sur le nouvel appareil, vérifiez l’empreinte du même réseau et synchronisez les blocs, y compris les anciens blocs nécessaires. Restaurez le fichier et comparez les identifiants dans **Activité**. Si la restauration s’interrompt, reprenez avec le même fichier et le même nom. Ne supprimez pas les réservations.

La sauvegarde contient un coffre et les identifiants et réservations de tous les paiements conservés sur ce réseau, sans transaction signée. Elle ne couvre ni les envois ultérieurs ni l’utilisation simultanée de deux appareils. Une ancienne sauvegarde de clés ne récupère pas les paiements en attente. Pour l’essai, utilisez une copie du dossier précédent. L’ouverture met à jour le marqueur de format afin de bloquer une ancienne version qui ignorerait les identifiants restaurés.

La commande `check_console.py` prépare et ferme un réseau local jetable. Aucun accès au réseau public, versement de 25 TEST, droit de signature ou lancement officiel.
