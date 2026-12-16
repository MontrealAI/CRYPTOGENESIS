# SOVEREIGN Ω NODE ∞ · Beacon 1
**Private, unsigned TEST observer · Observateur TEST privé et non signé**

Read and independently verify certified history without a wallet or validator seat. This kit has no payment route. The observer never presents a historical receipt as a current balance. A signed directory and a GossipSub announcement identify what to fetch. Only the local native ledger verifies it.

Lire et vérifier l’historique certifié sans portefeuille ni siège de validation. Aucune transaction à envoyer. Un reçu historique n’indique pas le solde actuel. L’annuaire signé et GossipSub indiquent les preuves à récupérer. Le registre natif les vérifie sur cette machine.

## 1 · Install privately / Installer en privé

Use a dedicated unprivileged Debian 13 amd64 account, independent of signer and wallet storage. Authenticate the outer ZIP and its SHA-256 separately *before* extraction. Compare the digest of inventory.json and the full dependency inventory inside station1. Use Python 3.12.16, OpenSSL 3.5.10, libsodium, Node 24.24.0 and util-linux. Activate an isolated Python environment containing wasmtime 51.0.0, aiohttp 3.14.5 and playwright 1.62.0. No network install runs. A per-user site package alone will be ignored. Run these commands from the extracted directory, with a new absolute destination. No service starts.

Utiliser un compte Debian 13 amd64 dédié, sans accès aux portefeuilles ni aux signataires. Authentifier l’archive et son empreinte par des canaux indépendants avant extraction. Vérifier les dépendances et les versions indiquées. Activer un environnement Python isolé contenant les trois modules indiqués. Exécuter les commandes depuis le dossier extrait avec une destination privée neuve. Aucun service ne démarre automatiquement.

~~~sh
set -eu
umask 077
sha256sum -c BEACON.sha256 --quiet
export BEACON_HOME="$HOME/observer-test"
python -s -c 'import wasmtime, aiohttp, playwright'
python -I -B stream/install_stream.py "$BEACON_HOME"
STORE="$BEACON_HOME/verified"
mkdir -m 700 "$STORE"
~~~

## 2 · Check a historical receipt / Vérifier un reçu historique

This local self-check uses the included public 13-block fixture. Keep this disposable folder separate from every operational store. It imports a v1 graph, independently validates the certificates, checks execution, then reopens all proofs from disk without a peer. The reconstructed prefix must match the original receipt link. A mismatch stops the check.

Cet essai utilise les 13 blocs archivés inclus. Réserver ce dossier à l’essai. Après vérification des certificats, de l’exécution et du reçu, le logiciel refait le calcul hors ligne et compare le lien d’origine. Un écart arrête la vérification.

~~~sh
sh run.sh check_projection "$BEACON_HOME/station1/h13"
~~~

## 3 · Operate / Exploiter

For private authorized placement see [peer/README.md](peer/README.md). Obtain independent chain anchors, directory trust and operator-approved disk capacity first. Use absolute paths. BYTES is the reserved raw object budget in bytes. Also allow for filesystem overhead, native state, temporary disk indexes, backups and a free-space margin. A quota pause never deletes history. The systemd example requires a dedicated account, paths outside home directories, an environment file with PATH, BEACON_HOME, STORE, PINS, PIN, BYTES, TRUST and TRUST_SHA256, and a private STORE at /var/lib/sovereign-observer. The service is not installed. Supervise storage, availability and route renewal separately. Repeated announcements do not imply activity or an available quorum.

Pour une affectation privée autorisée, consulter [le guide des pairs](peer/README.md). D’abord obtenir les références de confiance indépendantes et la capacité approuvée. BYTES limite les octets bruts des objets. Prévoir en plus les index temporaires, le système de fichiers, la sauvegarde et une marge libre. Une pause ne supprime jamais l’historique. Le modèle systemd exige un compte dédié et les chemins et variables indiqués. Surveiller le stockage, la disponibilité et le renouvellement de l’annuaire. Une annonce répétée ne prouve aucune nouvelle opération.

To follow a separate **read-only public projection** from an already authorized TEST service, use the next command instead of the subscriber. SOURCE must expose only feed and public raw CID objects. Never use the signing directory. The v1 bridge reads the original bounded v1 feed and manifest. Its output can feed the optional provider. The linked-chunk reader has no lifetime block counter or total replay timeout. The older browser, feed and v1 per-object format still have their original bounds.

Pour suivre une projection publique en lecture seule, utiliser cette commande à la place de l’abonné. SOURCE ne doit exposer que le flux et les preuves publiques, jamais les données de signature. La sortie peut alimenter le fournisseur facultatif. Le lecteur par segments évite une limite fixe de longueur. Le format v1 et l’ancien portefeuille gardent leurs propres limites.

~~~sh
sh run.sh project "$SOURCE" "$STORE" "$PINS" "$PIN" --quota "$BYTES" --watch
~~~

## 4 · Recover or upgrade / Restaurer ou mettre à niveau

Stop the service before copying. Keep the latest accepted target JSON and its SHA-256 separately, plus independent pins and the latest signed directory version. Copy the complete private STORE, including both state files when present, to a new 0700 location. Restore the latest trusted directory floor. Rebuild from original proofs before resuming. A bare current marker is insufficient. Compare the original receipt, target, chain and tip. Never overwrite an older installation in place. Use a new verified installation and a separate copy of STORE, test offline, then switch only one writer. Never roll back the accepted history to make recovery pass. Keep the old copy for investigation. No validator can be restored from a proof copy.

Arrêter le service avant toute copie. Conserver séparément la dernière cible vérifiée, son empreinte, les références indépendantes et la dernière version de l’annuaire. Copier STORE en entier avec ses fichiers d’état dans un dossier privé neuf. Restaurer la borne de l’annuaire et revérifier chaque preuve avant la reprise. Comparer le reçu, la chaîne, la racine et le dernier bloc. Installer les mises à niveau séparément puis basculer avec un seul processus d’écriture. En cas d’échec, conserver les deux copies. Ne jamais reculer l’historique ni restaurer un signataire à partir de preuves.

~~~sh
sh run.sh "$COPY" "$PINS" "$PIN" --quota "$BYTES" --floor "$TARGET" "$TARGET_SHA256" --receipt "$TX"
sh run.sh prefix "$COPY" "$PINS" "$PIN" "$TX" "$ORIGINAL_V1_ROOT" --quota "$BYTES"
~~~

The second check is optional and applies to old v1 links only. Use the prefix at the receipt height. No public endpoint, production approval, key distribution or independent disaster recovery is included.

La seconde vérification facultative concerne les anciens liens v1 à la hauteur du reçu. Aucun service public, aucune autorisation de production ni preuve de reprise sur un hôte indépendant.
