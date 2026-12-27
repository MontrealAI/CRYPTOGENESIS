# SOVEREIGN Ω · NODE ∞ + WALLET ∞ · 8.8.8rc7

**UNSIGNED · OFFLINE TEST ONLY — NON SIGNÉ · ESSAI HORS LIGNE**

## English

This kit installs two separate Python environments on Linux. The original 3.3.3
NODE observer verifies a six-block archive with 10,000 valueless TEST. The RC7
wallet checks a simulated lost reply after a restart. Both checks finish and
exit. Installation starts no service and submits no network transaction.

The archive is a separate exercise. Its six blocks say nothing about the status
of LIGHT, the Constitutional network or any outstanding grant. The browser wallet
has no bundled network profile. The optional relay can contact HTTPS gateways.
Leave it closed. Use no personal data, seed, credentials, live wallet, validator
state or SOV. Never repeat a pending request.

### Verify before running

Compare the ZIP's SHA-256 with a digest obtained independently from the reviewed
build. Use `sha256sum` on Linux, `shasum -a 256` on macOS, or `Get-FileHash` on
Windows. Extract only a matching archive to a fresh private folder. Compare
`SOURCE` with the full reviewed Git commit. The adjacent checksum and internal
manifest detect accidental changes. They cannot authenticate the publisher.
Run the commands below from the extracted folder as an ordinary user.

### Install

Choose a short, **new absolute directory** on a trusted local disk, outside the
extracted folder and source checkout. Its parent must exist. The installer
rejects an existing destination. Use a private account and directory. No package
index or downloads are needed. Python must include venv and ensurepip.

| Platform | Command |
| --- | --- |
| Linux x86-64, CPython 3.12, OpenSSL 3.5+, libsodium, Bash and coreutils | `python3.12 -IB install.py "$HOME/omega-rc7-test"` |
| macOS, CPython 3.14, wallet check only | `python3.14 -IB install.py "$HOME/omega-rc7-test" --wallet-only` |
| Windows, CPython 3.14, PowerShell, wallet check only | `py -3.14 -IB install.py "$HOME\omega-rc7-test" --wallet-only` |

Append `--source` followed by the independently verified 40-character commit
to require an exact match. Keep the installation in place. On failure, preserve
the output for review and use a new directory only after identifying the cause.

### Read the result

Open `INSTALLED.json` in the destination. A successful check reports 995 wallet
files, one submission to a local test sink and five blocked actions after a cold
restart. No payment is certified. A complete Linux installation also reports
archived height 6, supply 10000 and signing disabled. Wallet-only mode records
`node` as `null`. Missing output means installation is incomplete.

To replay the archive again on Linux, run `bash "$HOME/omega-rc7-test/node/node" verify`.
For a visual preview, open `browser/SOVEREIGN-WALLET-browser.html` locally.
Do not connect a gateway. This package grants no signing or operating authority.

## Français

La trousse installe deux environnements Python distincts sous Linux. Le nœud
observateur 3.3.3 vérifie une archive de six blocs contenant 10 000 TEST sans
valeur. Le portefeuille RC7 vérifie le traitement d’une réponse perdue après
redémarrage. Les deux contrôles se terminent sans démarrer de service ni
transmettre d’opération sur le réseau.

L’archive sert uniquement à l’essai. Ses blocs ne renseignent ni sur LIGHT, ni
sur le réseau constitutionnel, ni sur une demande en attente. Le portefeuille
Web ne contient aucun profil réseau. Le relais facultatif peut joindre des
passerelles HTTPS. Laissez-le fermé. N’utilisez aucune donnée personnelle,
phrase de récupération, clé, sauvegarde réelle, donnée de validateur ou unité
SOV. Ne renvoyez jamais une demande en attente.

### Vérifier avant l’exécution

Comparez l’empreinte SHA-256 du ZIP à une référence indépendante provenant de
la compilation vérifiée. Utilisez `sha256sum` sous Linux, `shasum -a 256` sous
macOS ou `Get-FileHash` sous Windows. Si les empreintes correspondent, extrayez
l’archive dans un nouveau dossier privé. Comparez `SOURCE` à la révision Git
complète. Les sommes de contrôle jointes détectent les modifications
accidentelles sans authentifier l’éditeur.

### Installer

Dans le dossier extrait, lancez la commande du tableau ci-dessus pour votre
système avec un compte sans privilèges. Choisissez un **nouveau chemin absolu**
court sur un disque local privé, hors des sources et du dossier extrait. Le
dossier parent doit exister. Python doit comprendre venv et ensurepip. Aucun
téléchargement n’est requis. Sous macOS et Windows, seule l’installation du
portefeuille est proposée. Pour vérifier la révision, ajoutez `--source` suivi
des 40 caractères de la référence indépendante. Ne déplacez pas l’installation.
En cas d’échec, conservez le résultat et déterminez la cause avant de choisir
un autre dossier.

### Lire le résultat

Dans le dossier de destination, ouvrez `INSTALLED.json`. Le contrôle porte sur
995 fichiers, un seul envoi simulé localement et cinq refus après redémarrage
à froid. Aucun paiement n’est certifié. L’installation complète sous Linux
indique aussi une hauteur de 6, une offre de 10 000 TEST et la signature
désactivée. Avec `--wallet-only`, la valeur de `node` est `null`. Sans ce fichier
de résultat, l’installation est incomplète.

Pour relire l’archive sous Linux, exécutez `bash "$HOME/omega-rc7-test/node/node" verify`.
Pour voir l’interface, ouvrez `browser/SOVEREIGN-WALLET-browser.html` localement.
Ne reliez aucune passerelle. La trousse ne confère aucun droit de signature
ni d’exploitation.
