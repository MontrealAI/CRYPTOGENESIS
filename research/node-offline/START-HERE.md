# SOVEREIGN Ω NODE ∞  ·  Offline u1

**Unsigned TEST preview · Aperçu TEST non signé**  
**One Genesis. Infinite Evolution.**

Open the bilingual dashboard and verify closed TEST history with local Helia 7.2.1 storage. The included 11-block demonstration and the optional 516-block archive are separate histories. Neither gives a current balance. This preview has no provider, validator, public write service or signing workflow. It cannot activate network sharing. The authenticated Founder upgrade and the operational mirror2 distribution remain separate.

Ouvrez le tableau de bord bilingue et vérifiez les archives TEST avec le stockage local Helia 7.2.1. La démo de 11 blocs et les archives facultatives de 516 blocs ont des historiques distincts. Aucun solde actuel. Aucun partage réseau, service de validation ni paiement. Cette édition ne remplace pas la mise à niveau authentifiée du fondateur.

## 1 · Prepare / Préparer

Use an isolated, unprivileged Ubuntu 24.04 LTS x86-64 account with no signing keys or wallets. Activate the dedicated environment. The tested target uses Node.js 24.22.3, Python 3.12.16, OpenSSL CLI 3.5.10, libsodium.so.23 and the Python packages below. JavaScript dependencies are bundled. No system installation or npm step. Allow 2 GiB free in your home folder. A browser is only needed for the dashboard. The OpenSSL command on PATH matters, even when Node reports a different embedded version.

Utilisez un compte Ubuntu 24.04 LTS x86-64 distinct, sans droits administratifs ni clés. Activez votre environnement et prévoyez 2 Gio libres. Les bibliothèques JavaScript sont incluses. Vérifiez la commande openssl accessible dans votre terminal. Le tableau de bord nécessite un navigateur.

Only if missing, install these packages in your dedicated virtual environment. This optional step requires Internet access. Skip it if the versions are already present. / Dans votre environnement dédié seulement, installez les dépendances manquantes au besoin. Cette étape facultative exige Internet.

~~~sh
python -m pip install wasmtime==51.0.0 aiohttp==3.14.5 playwright==1.62.0
~~~

## 2 · Verify and open / Vérifier et ouvrir

Save the three release assets together. Compare the ZIP digest to a separately obtained expected digest before opening anything. SHA-256 checks file integrity. No distribution signature or authenticated identity is supplied. Run the ZIP directly without extracting it. / Enregistrez les trois fichiers ensemble. Comparez l’empreinte attendue obtenue séparément avant toute exécution. SHA-256 contrôle l’intégrité. Aucune signature de distribution. Lancez directement le ZIP.

~~~sh
set -e
sha256sum -c SHA256SUMS
kit=SOVEREIGN-NODE-Offline-TEST-u1-UNSIGNED.zip
python -I -B "$kit" --check
python -I -B "$kit" --open
~~~

Expect **11 blocks verified** and **46 pinned objects**. If the browser stays closed, open the private URL printed locally. Keep that URL private. Switch languages with FR or EN. Save preferences to prepare a future mirror. These preferences cannot change the archive, start a service or enable sharing. Press Ctrl+C to stop. Use --audit instead of --open for a terminal-only replay.

Résultat attendu **11 blocs vérifiés** et **46 objets épinglés**. Au besoin, ouvrez le lien privé affiché dans le terminal. Gardez-le confidentiel. Utilisez FR ou EN. Enregistrez les préférences du futur miroir. Elles ne modifient ni les archives ni le partage. Ctrl+C pour arrêter. Utilisez --audit pour la vérification sans navigateur.

## 3 · Optional closed history / Historique facultatif

Only for custodians already holding the original closed proof ZIP. Keep it local. It is excluded from the release. No live validator or peer is required. / Pour les dépositaires de l’archive d’origine uniquement. Gardez-la sur votre appareil. Elle est exclue de cette distribution. Aucun validateur ni pair requis.

~~~sh
proofs=SOVEREIGN-TEST-browser-h516-proofs.zip
printf '%s  %s\n' a96c9ee1963c241003058d86978851bda27ef78089f660c1c45a4ff18ef589e0 "$proofs" | sha256sum -c - &&
python -I -B SOVEREIGN-NODE-Offline-TEST-u1-UNSIGNED.zip --archive "$proofs" --open
~~~

Expect 516 verified blocks, 2,066 pinned objects, 285,468,728 proof bytes and the original block-2 grant of 100 valueless TEST. / Résultat attendu de 516 blocs vérifiés, 2 066 objets épinglés, 285 468 728 octets et le versement de 100 TEST sans valeur au bloc 2.

## 4 · Return or upgrade / Revenir ou mettre à niveau

Repeat the same command with the same input. A fresh process replays the history from local IPFS on each run. Keep the original ZIPs for repairs. The two stores are ~/SOVEREIGN-Offline-u1-h11 and ~/SOVEREIGN-Offline-u1-h516. Each has ipfs, optional settings.json and last-success.json from the last successful replay. The review store has its own 512 MiB payload budget and separate local-read accounting. It never uses mesh1. Stop before copying. Keep the previous version and install a verified successor separately. Never copy dashboard.url. If verification fails, stop and check the input hashes, free space and environment. Preserve the store.

Relancez la même commande avec les mêmes fichiers. Chaque démarrage vérifie de nouveau les preuves locales. Conservez les deux ZIP pour la reprise. Les dossiers ci-dessus sont indépendants de mesh1. Le fichier last-success.json conserve le dernier succès. Le budget de preuves est de 512 Mio par dépôt. Arrêtez avant toute copie. Conservez la version précédente, installez la nouvelle séparément et ne copiez jamais dashboard.url. En cas d’échec, vérifiez les empreintes, l’espace libre et les dépendances. Préservez le dépôt.
