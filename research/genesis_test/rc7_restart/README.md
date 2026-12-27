# RC7 Linux · Offline TEST repair 1 / Correctif 1 hors ligne

**Use a new directory. Keep existing wallets, receipts, profiles and failed installs intact.**
The first [unsigned offline TEST kit](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-omega-8.8.8rc7-offline-test)
could report a successful installation and leave the Linux NODE pointing to a deleted Python executable.
This corrected ZIP retains the exact RC7 wallet, NODE and two browser files. It changes only
`install.py` and its checksum in `SHA256SUMS`. The repaired installer verifies another
archive replay after removing its temporary launcher and before writing `INSTALLED.json`.

**Choisissez un nouveau dossier. Conservez les portefeuilles, reçus, profils et installations précédentes.**
La première trousse pouvait signaler une réussite même si le démarrage suivant du nœud échouait.
La trousse corrigée conserve le nœud, le portefeuille et les deux fichiers du navigateur.
Elle vérifie à nouveau l’archive après le nettoyage et avant de confirmer l’installation.

## Installation

Linux x86-64, CPython 3.12 with venv, OpenSSL 3.5+, libsodium, Bash and coreutils.
Use an ordinary account. Extract the Actions download once and compare the inner ZIP
with the independent digest below before opening it. Use a short, new absolute path outside the kit.
Run these commands from the directory containing the inner ZIP.

Sous Linux x86-64, utilisez un compte sans privilèges et les logiciels ci-dessus.
Extrayez une fois le téléchargement Actions. Comparez l’empreinte du ZIP intérieur avec la valeur
ci-dessous avant de l’ouvrir. Exécutez les commandes dans le dossier contenant ce ZIP.
Les deux dossiers de destination doivent être nouveaux.

```bash
set -eu
umask 077
kit=SOVEREIGN-OMEGA-NODE-WALLET-8.8.8rc7-Linux-fix1-UNSIGNED-TEST.zip
printf '%s  %s\n' 0c22b91841a9b5d1b93a25bd8e946a23e5c5f1faf26bb7b8e255fce07d540516 "$kit" | sha256sum -c -
dest="$HOME/omega-rc7-test-fix1"
mkdir "$HOME/omega-kit-fix1"
python3.12 -Im zipfile -e "$kit" "$HOME/omega-kit-fix1"
python3.12 -IB "$HOME/omega-kit-fix1/install.py" "$dest" --source 629ff7ea3f0a60fb6fbcefb4d3803de4ae0be136
OMEGA_HOME="$dest/unused-home" bash "$dest/node/node" verify
"$dest/wallet/bin/sovereign-wallet" --help
```

Expect a historical six-block sample with 10,000 TEST and signing disabled.
Never import operational material, retry an outstanding grant or start a public service with this kit.
The original release tag and separate paired installer are unchanged.

Le résultat attendu est une archive d’essai de six blocs, avec 10 000 TEST et la signature désactivée.
Ne transférez aucune clé opérationnelle, ne renvoyez aucune demande en attente et ne démarrez aucun service public.
La version initiale et l’autre trousse d’installation demeurent inchangées.

## Rebuild / Reproduction

From this directory run the following commands with the original inner ZIP and a fresh output path.
Depuis ce dossier, indiquez le ZIP intérieur initial et un nouveau dossier de sortie.

```bash
python3.12 -IB rebuild.py "$ORIGINAL" "$OUTPUT"
python3.12 -IB check_restart.py "$ORIGINAL" "$OUTPUT"/*.zip
```

The original SHA-256 is `460cdcaead57d310e65ea8651ba21573a489d888ba2a394d756e4f082443e1fc`.
The regression check requires the original failure and a successful independent restart on the repaired kit.
L’essai exige l’échec de la première trousse et la réussite du redémarrage de la trousse corrigée.
