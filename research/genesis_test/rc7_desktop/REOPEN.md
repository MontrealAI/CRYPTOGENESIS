# RC7 · Start and reopen the offline TEST wallet / Démarrer et rouvrir le portefeuille TEST

**English** · Use only an independently reviewed TEST installation and this script from a trusted checkout. The installer's receipt covers a simulated wallet test. Starting the real wallet also needs OpenSSL 3.5+ with native providers and libsodium. The check below runs the installed provider self-test with disposable keys, starts a temporary local wallet twice and compares eight responses to the installed files. It leaves no server running, reads no existing profile and sends no payment. It does not authenticate the publisher or certify a network.

**Français** · Utilisez uniquement une installation TEST vérifiée séparément et ce script provenant d’une copie fiable du dépôt. Le reçu d’installation couvre une simulation. Le démarrage réel exige aussi OpenSSL 3.5 ou une version ultérieure avec les bibliothèques natives et libsodium. Ce contrôle utilise des clés jetables, ouvre deux fois un portefeuille local temporaire et compare huit réponses aux fichiers installés. Il ne laisse aucun serveur actif, ne lit aucun profil existant et n’envoie aucun paiement. Il ne certifie ni l’éditeur ni le réseau.

## 1 · Identify your folders / Repérer les dossiers

Open a terminal beside `check_start.py`. Use a normal local account. Set `DEST` to the exact existing install folder. The commands assume the desktop kit's example `omega-rc7`. For [Linux fix1](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-omega-8.8.8rc7-offline-test-linux-fix1) use the folder you actually chose, such as `omega-rc7-test-fix1`. Do not move an installed environment or rerun the installer to reopen it. A desktop pair has `installation.json`, and fix1 has `INSTALLED.json`. Stop for a missing receipt, incomplete setup or mismatched checksum.

Ouvrez un terminal à côté de `check_start.py` sous un compte local ordinaire. Utilisez le vrai dossier d’installation pour `DEST`. L’exemple de bureau utilise `omega-rc7`. Pour le correctif Linux, indiquez le dossier choisi, par exemple `omega-rc7-test-fix1`. Ne déplacez pas l’environnement installé et ne relancez pas l’installation pour ouvrir le portefeuille. Le reçu est `installation.json` pour la trousse de bureau et `INSTALLED.json` pour le correctif. Arrêtez en cas de reçu absent, d’installation incomplète ou d’empreinte incorrecte.

## 2 · Check local startup / Vérifier le démarrage local

Use the block for your system. Change the profile path **before** the first launch if returning to a disposable TEST profile. Reuse that exact private profile and the same network every time. A different path creates an empty wallet. To see the check in French, append `--fr` to its command.

Utilisez le bloc de votre système. Pour retrouver un profil TEST jetable existant, indiquez son chemin **avant** l’ouverture. Reprenez toujours le même dossier privé et le même réseau. Un autre chemin crée un portefeuille vide. Ajoutez `--fr` à la commande de vérification pour obtenir le résultat en français.

### Linux x86-64 · Bash

Use the system OpenSSL 3.5+ executable and libsodium. / Utilisez la commande système OpenSSL 3.5 ou ultérieure et libsodium.

```bash
umask 077
DEST="$HOME/omega-rc7"
PROFILE="$HOME/omega-rc7-offline-profile"
PY="$DEST/wallet/bin/python"
"$PY" -IB check_start.py
```

### macOS · Apple silicon and Intel / Puces Apple et Intel

For existing, independently trusted Homebrew installations of openssl@3 and libsodium. Set both provider paths again in each new terminal. / Ces commandes supposent des installations Homebrew fiables d’openssl@3 et de libsodium. Redéfinissez les deux chemins dans chaque nouveau terminal.

```sh
umask 077
DEST="$HOME/omega-rc7"
PROFILE="$HOME/omega-rc7-offline-profile"
PY="$DEST/wallet/bin/python"
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$(brew --prefix openssl@3)/lib/libcrypto.3.dylib"
export CRYPTOGENESIS_LIBSODIUM="$(brew --prefix libsodium)/lib/libsodium.dylib"
"$PY" -IB check_start.py --fr
```

### Windows x64 · PowerShell

Use verified x64 libraries. Enter the full local paths to the actual files at the two prompts, without quotes. Repeat in each new terminal. The [native qualification job](https://github.com/MontrealAI/CRYPTOGENESIS/blob/7b0382831f18541b7a8774965f0582660fc31b01/.github/workflows/rc7-native-wallet-probe.yml) records the specific provider sources and checksums used for testing. Stop if the files are unavailable or unverified.

Utilisez des bibliothèques x64 vérifiées. Saisissez les chemins locaux complets des fichiers aux deux invites, sans guillemets. Répétez dans chaque nouveau terminal. Le contrôle natif ci-dessus indique les sources et empreintes utilisées pour les essais. Arrêtez si les fichiers sont absents ou non vérifiés.

```powershell
$DEST = "$HOME\omega-rc7"
$PROFILE_DIR = "$HOME\omega-rc7-offline-profile"
$PY = "$DEST\wallet\Scripts\python.exe"
$env:CRYPTOGENESIS_LIBCRYPTO = Read-Host "Full path / Chemin complet de libcrypto-3.dll"
$env:CRYPTOGENESIS_LIBSODIUM = Read-Host "Full path / Chemin complet de libsodium.dll"
& $PY -IB .\check_start.py
```

## 3 · Open or reopen / Ouvrir ou rouvrir

Proceed only after all three algorithms, two starts and eight local reads pass. Keep the terminal open while using the window. Stop with Ctrl+C. To reopen, run the same commands with the same profile. Keep local session links private. Never import operational data, use SOV or retry the held 25 TEST request. An interrupted transfer stays pending until locally verified. The indexed recovery companion has a separate command and separate storage. Do not open its directory here.

Continuez uniquement si les trois algorithmes, les deux démarrages et les huit lectures locales réussissent. Gardez le terminal ouvert. Arrêtez avec Ctrl+C. Pour reprendre, utilisez les mêmes commandes et le même profil. Gardez les liens de session privés. N’importez aucune donnée opérationnelle, n’utilisez aucun SOV et ne renvoyez jamais la demande de 25 TEST. Une opération interrompue reste en attente jusqu’à vérification locale. Le complément de reprise indexée utilise sa propre commande et son propre dossier. Ne l’ouvrez pas ici.

**Linux / macOS**

```sh
"$PY" -IB -m cryptogenesis.wallet_app --data-dir "$PROFILE" --launch
```

**Windows**

```powershell
& $PY -IB -m cryptogenesis.wallet_app --data-dir $PROFILE_DIR --launch
```
