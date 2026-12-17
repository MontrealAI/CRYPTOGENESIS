# SOVEREIGN Ω NODE ∞ · Ubuntu 24.04 LTS

**Closed TEST history · Archive TEST close**  
**Review candidate · Version à examiner**  
[Distribution decisions / Décisions de diffusion](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7793472694)

## English

Keep mesh1 and its data. This Ubuntu launcher uses a separate folder for the unchanged mirror2 package, the native reader and a private Helia IPFS store. The launcher offers no sharing or payment mode. The block 2 receipt records a historical grant of 100 TEST. It gives no current balance.

**Before running anything** obtain independent review acceptance, the authorized TEST signer’s public key in unpadded base64url, SHA-256 of its 32 raw public bytes and the launcher SHA-256 through the independent channel recorded in #184. Stop if any are missing. Never trust a key supplied only with a download. Never enter a private key. Keep downloads in a dedicated private folder and verify the launcher before executing it. The commands below are for an approved distribution.

Use an unprivileged Ubuntu 24.04 x86-64 account. Activate the dedicated environment with Node.js 24.22.3, Python 3.12.16, OpenSSL 3.5.10, libsodium.so.23, wasmtime 51.0.0, aiohttp 3.14.5 and playwright 1.62.0. No npm installation, hosted IPFS or external port. Allow roughly 2 GiB free for downloads, extraction, 285,468,728 bytes of proofs, indexes and temporary files. Local port 18741 must be free.

## Français

Conservez mesh1 et ses données. Le lanceur utilise un nouveau dossier pour le logiciel mirror2 intact, le vérificateur natif et le stockage IPFS local de Helia. Aucun mode de partage ni de paiement. Le reçu du bloc 2 atteste un versement historique de 100 TEST. Il ne donne aucun solde actuel.

**Avant toute exécution**, obtenez la confirmation de la révision indépendante, la clé publique TEST autorisée en base64url sans remplissage, l’empreinte SHA-256 des 32 octets bruts de la clé et celle du lanceur par la voie indépendante consignée dans le dossier nº 184. Si un élément manque, arrêtez-vous. Ne vous fiez jamais à une clé fournie uniquement avec le téléchargement. Ne saisissez aucune clé privée. Vérifiez le lanceur avant de l’exécuter. Les commandes ci-dessous sont destinées à une diffusion autorisée.

Utilisez un compte sans privilèges sur Ubuntu 24.04 x86-64. Activez l’environnement dédié avec les versions indiquées plus haut. Réservez environ 2 Gio d’espace libre et le port local 18741. Aucun abonnement IPFS, accès administrateur ou port externe.

## Install once · Installer une seule fois

From the private download folder, paste the independently verified launcher digest at the first prompt. The last command checks both signatures and all seven files before creating the destination. Enter only the authenticated public key and its independently verified fingerprint when prompted. To verify without installing, run **verify** without a destination.

Dans le dossier privé de téléchargement, saisissez d’abord l’empreinte du lanceur obtenue séparément. La dernière commande vérifie les deux signatures et les sept fichiers avant de créer le dossier. Saisissez uniquement la clé publique authentifiée et son empreinte vérifiée séparément. La commande **verify** sans dossier vérifie les téléchargements sans installation.

~~~bash
(
  set -eu
  umask 077
  read -r -p 'Launcher SHA-256 / Empreinte du lanceur > ' expected
  [[ "$expected" =~ ^[0-9a-fA-F]{64}$ ]]
  printf '%s  node_ubuntu.py\n' "$expected" | sha256sum --check -
  python -I -B node_ubuntu.py check
  python -I -B node_ubuntu.py install "$HOME/SOVEREIGN-NODE-mirror2-h516"
)
~~~

**Success** means 516 blocks, 2,066 verified objects, the historical grant and sharing **Off**. In a second terminal open the private address below on this computer only. Never send that address to anyone. Full history stays selected for this store. Save limits offline. Stop with Ctrl+C. The local address changes at every start.

**Résultat attendu** — 516 blocs, 2 066 objets vérifiés, le versement historique et le partage **Désactivé**. Ouvrez l’adresse privée sur cet ordinateur seulement, dans un second terminal. Ne transmettez jamais le lien. La sélection **Historique complet** est fixe. Enregistrez les limites hors ligne. Arrêtez le processus avec Ctrl+C. L’adresse change à chaque ouverture.

~~~sh
xdg-open "$(cat "$HOME/SOVEREIGN-NODE-mirror2-h516/state/dashboard.url")"
~~~

## Reopen · Rouvrir

From the same verified folder, reauthenticate and replay the local IPFS store without the ZIPs. Keep the signed documents, signatures and verified launcher files. If the first proof import was interrupted after installation, use **resume** instead of **open** with both original ZIPs present. Never point at mesh1 or merge the stores. A different build requires a new destination.

Dans le même dossier vérifié, authentifiez de nouveau le logiciel et revérifiez les données IPFS sans les archives ZIP. Gardez les documents signés, les signatures et les fichiers vérifiés du lanceur. Si la première importation des preuves est interrompue après l’installation, remplacez **open** par **resume** et gardez les deux archives ZIP dans le dossier de téléchargement. Ne fusionnez jamais les dossiers. Utilisez un nouveau dossier pour chaque version.

~~~sh
python -I -B node_ubuntu.py open "$HOME/SOVEREIGN-NODE-mirror2-h516"
~~~

## Distribution

Place all seven files listed in ubuntu.json together. The two unchanged parent files are release.py and mirror2.json. Require two 64-byte detached Ed25519 signatures under the same authorized TEST public key, mirror2.json.sig and ubuntu.json.sig, covering the respective exact JSON bytes including the final line feed. No signing tool or trust key is included.

Regroupez les sept fichiers de l’inventaire ubuntu.json et les deux déclarations avec leurs signatures détachées Ed25519 de 64 octets. Les signatures couvrent chaque fichier JSON exact, y compris le dernier saut de ligne. Aucun outil de signature ni clé de confiance n’est fourni.

*One Genesis. Infinite Evolution.*
