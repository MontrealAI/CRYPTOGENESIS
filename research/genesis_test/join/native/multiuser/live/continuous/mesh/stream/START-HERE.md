# SOVEREIGN Ω NODE ∞ · stream2
**Private, unsigned, valueless TEST observer · Observateur TEST privé, sans valeur et non signé**

## Install / Installer

Use Debian 13 amd64, Python 3.12.16, OpenSSL 3.5.10, libsodium, wasmtime 51.0.0, aiohttp 3.14.5 and playwright 1.62.0. Legacy station1 requirements are in its inventory.json. Use a dedicated account with no access to signing or wallet data. Verify the outer ZIP against a separately authenticated digest before extraction. Stop the old observer before upgrading. Use a new 0700 home or the original unmodified station1 installation. Run from the extracted directory.

Utiliser un compte réservé à Debian 13 amd64 sans accès aux clés de signature ni au portefeuille. Installer les versions indiquées ci-dessus. Vérifier l’empreinte du ZIP par un canal indépendant avant extraction. Arrêter l’ancien observateur. Depuis le dossier extrait, choisir un dossier privé neuf ou l’installation station1 intacte.

~~~sh
set -eu
umask 077
sha256sum -c STREAM.sha256
BASE="$HOME/sovereign"
python install_stream.py "$BASE"
STORE="$BASE/chunks"
mkdir -m 700 "$STORE"
~~~

The installer switches current to stream2 and keeps the original in station1. Existing station1 services must point explicitly to station1/station.sh. Its older limits remain in effect. Only create STORE on first installation. No service starts automatically.

L’installation fait pointer current vers stream2. Les anciens services doivent utiliser station1/station.sh et gardent leurs limites. Créer STORE une seule fois. Aucun service ne démarre automatiquement.

## Verify / Vérifier

Use absolute paths. SOURCE is an approved HTTPS raw CID origin or an absolute local proof directory. PINS holds the independently authenticated network identity and PIN its SHA-256. TARGET names the approved target JSON. EXPECTED is an independently retained file containing only its SHA-256. TX is an early transaction ID or receipt CID. Only an authorized operator can update the target reference. Never take trust values from the proof source alone.

Utiliser des chemins absolus. SOURCE est une origine HTTPS approuvée ou un dossier de preuves. PINS contient l’identité authentifiée et PIN son SHA-256. TARGET désigne la cible JSON. EXPECTED contient uniquement son SHA-256, conservé indépendamment. TX désigne une transaction ou un CID de reçu. Seul un exploitant autorisé peut modifier la référence. Ne jamais confier la décision au seul fournisseur des preuves.

~~~sh
sh "$BASE/current/stream.sh" once "$STORE" "$SOURCE" "$PINS" "$PIN" "$TARGET" "$(cat "$EXPECTED")" --receipt "$TX"
sh "$BASE/current/stream.sh" watch "$STORE" "$SOURCE" "$PINS" "$PIN" "$TARGET" "$EXPECTED" --receipt "$TX"
~~~

Watch reads the approved digest every five seconds. Replace the target atomically, then its digest. Stop with SIGTERM and wait for stopped. On restart the observer replays retained proofs from block one, fetching only absent objects. Historical verification never establishes availability, current balance or permission to spend. One bounded object at a time, up to 1 MiB. Allow capacity for growth and temporary indexes. No expiry renewal, automatic peer routing, validator, signing or public write service is included in this mode.

Le service vérifie l’empreinte toutes les cinq secondes. Remplacer la cible de façon atomique, puis son empreinte. Arrêter par SIGTERM et attendre stopped. Au redémarrage, le service relit les preuves depuis le premier bloc et récupère seulement les objets absents. Un reçu historique ne certifie ni la disponibilité ni le solde actuel. Prévoir la croissance du disque et les index temporaires. Ce mode ne renouvelle pas les routes et ne signe rien.

## Recovery / Récupération

Stop the observer. Keep the latest accepted target, its digest and network identity separately. Use once with the old absolute STORE as SOURCE and a new private directory on independent storage as the destination. Repeat from that copy to restore. Require identical root, tip and receipt, then advance with a verified later target. On a conflict, missing object, disk alert or unexplained regression, preserve the original and pause. Never use this copy to restore a signer.

Arrêter le service. Conserver la dernière cible acceptée, son empreinte et l’identité du réseau séparément. Avec once, utiliser le STORE existant comme SOURCE et un nouveau dossier privé indépendant comme destination. Pour restaurer, répéter à partir de cette copie. Comparer la racine, le bloc final et le reçu avant de poursuivre. En cas de conflit, d’objet manquant, d’alerte disque ou de recul inexpliqué, conserver l’original et suspendre. Ne jamais restaurer un signataire avec cette copie.
