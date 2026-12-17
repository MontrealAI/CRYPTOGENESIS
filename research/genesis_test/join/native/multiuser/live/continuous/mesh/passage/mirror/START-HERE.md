# Start a Proof Mirror · Démarrer un miroir de preuves

**SOVEREIGN Ω NODE ∞ · mirror2 · UNSIGNED TEST REVIEW ONLY / ESSAI NON SIGNÉ**

Public writes are closed. A Proof Mirror preserves public proof bytes. It cannot submit transactions, certify blocks, hold a signing seat or determine a wallet balance. A wallet verifies its own receipts. Participants need no installation. No hosted IPFS account is required.

Les écritures publiques sont fermées. Le miroir conserve les preuves publiques. Il ne soumet aucune transaction, ne vote pas et ne détermine aucun solde. Chaque portefeuille vérifie ses reçus. Les participants n’ont rien à installer. Aucun compte infonuagique requis.

## Guided setup · Configuration guidée

**Private review only.** With the prerequisites below, use an independently authenticated checkout of this revision and the original unsigned mirror1 archive. From this folder run the command below with a new destination. It checks the base and the review inventory in the source folder, rebuilds the candidate locally, checks the installation and starts only the private dashboard. No service, wallet, signing seat or network identity is created. Open the link in the new folder’s `state/dashboard.url` on this computer. Choose coverage and limits and select **Save preferences · stay offline**. Stop with Ctrl+C. Keep the original installation intact.

**Examen privé uniquement.** Vérifiez la révision par une voie indépendante et préparez les prérequis ci-dessous. Dans ce dossier, indiquez l’archive mirror1 d’origine et un nouveau dossier. Le programme vérifie les fichiers, construit la nouvelle version et ouvre seulement le tableau de bord local. Ouvrez le lien de `state/dashboard.url` sur cet ordinateur, choisissez les preuves et les limites puis cliquez sur **Enregistrer hors ligne**. Ctrl+C pour arrêter. Aucun service ni siège de validation n’est créé.

~~~sh
python -I -B start.py /path/to/SOVEREIGN-NODE-TEST-mirror1-UNSIGNED.zip ./node-review
~~~

To reopen / Pour rouvrir

~~~sh
sh node-review/app/run.sh panel "$PWD/node-review/state" off
~~~

## 1 · Manual installation / Installation manuelle

This candidate is for isolated evaluation. Before operational use, require an independent review, authorized TEST distribution signature and authenticated chain and placement records. Never use a validator key. A digest alone checks bytes. No public endpoint or approved deployment is supplied.

Pour l’évaluation isolée seulement. Avant exploitation, obtenir un examen indépendant, une signature de distribution TEST autorisée et des références authentifiées du réseau et de l’hébergement. Une empreinte seule contrôle les octets. Aucune clé de validation. Aucun point d’accès public fourni.

Use a dedicated Debian 13 amd64 account without access to wallets, private claims, journals or signing devices. Keep data and program directories separate. External runtime on PATH: Node 24.24.0, Python 3.12.16 in an isolated environment with wasmtime 51.0.0, aiohttp 3.14.5 and playwright 1.62.0, OpenSSL 3.5.10, libsodium and util-linux. No browser binary is needed by the verifier. Helia 7.2.1 and the locked JavaScript dependencies are included. See inventory.json, package-lock.json and beacon/inventory.json.

Utiliser un compte Debian 13 amd64 distinct, sans accès aux portefeuilles, dossiers confidentiels, journaux ni dispositifs de signature. Séparer les données du logiciel. Préparer les versions ci-dessus dans PATH. Les bibliothèques JavaScript et Helia sont inclus. Aucun téléchargement lors de l’installation.

Use absolute paths. ZIP is the downloaded file. SHA is the authenticated SHA-256. APP and STATE must be new private directories. The installer never enables sharing. / Utiliser des chemins absolus. ZIP désigne le fichier téléchargé et SHA son empreinte vérifiée. APP et STATE doivent être de nouveaux dossiers privés. Le partage reste désactivé.

~~~sh
set -eu
umask 077
printf '%s  %s\n' "$SHA" "$ZIP" | sha256sum -c -
mkdir -m 700 "$APP" "$STATE"
python -I -B -m zipfile -e "$ZIP" "$APP"
cd "$APP"
sha256sum --quiet -c MIRROR.sha256
sh run.sh install
sh run.sh panel "$STATE" off
~~~

Open the private link saved in STATE/dashboard.url **on the same machine**. This loopback operator panel uses a temporary local control token. Reopen the file after restarting the panel. Never publish or proxy it. Ctrl+C stops the panel and its mirror. With “off” no proof network starts. A permanent Stop sharing action persists across reboots.

Ouvrir sur la même machine le lien privé du fichier STATE/dashboard.url. Il contient un jeton temporaire. Relire le fichier après chaque démarrage. Ne jamais publier le lien ni relayer cette interface. Ctrl+C arrête le panneau et le miroir. Avec « off », aucun réseau de preuves ne démarre. Le bouton Arrêter le partage conserve ce choix au redémarrage.

## 2 · Choose coverage / Choisir la couverture

With approved placement, open **Help preserve the network**. Choose **Full history** to follow new certified blocks, or **Selected proofs** and the receipt block to retain the minimum continuous prefix from block 1 through that block. The receipt height must be within the independently approved target. Selected mode does not announce a complete head. Changing coverage requires a new empty store. Set proof storage and daily transfer budgets, then **Start proof mirror**. The disk setting limits reserved payload and gates intake against measured local allocation. Allow room for working files. A full allowance pauses intake without eviction. The daily transfer meter reserves up to 75% for inbound proof payloads, leaving room for serving. At the total transfer ceiling, reads also pause until 00:00 UTC. Failed downloads may keep their reservation.

Avec une affectation approuvée, ouvrir **Aider à préserver le réseau**. Choisir **Historique complet** pour suivre les nouveaux blocs certifiés. Pour **Preuves choisies**, indiquer le bloc du reçu. Le miroir conserve le préfixe nécessaire du premier bloc jusqu’au reçu, sans annoncer une couverture complète. Pour changer de couverture, utiliser une archive vide. Régler les limites puis choisir **Démarrer le miroir**. Le quota inclut les réservations incomplètes. Il suspend la réception sans effacer les preuves. Les téléchargements utilisent au maximum 75 % du budget quotidien. Au plafond total, les lectures attendent 0 h UTC. Une tentative interrompue peut conserver sa réservation.

Budget filesystem blocks, IPFS pin metadata, SQLite, temporary indexes and backup space separately. Require hard C$0 account limits and an OS volume quota with free space for recovery. The application counts proof payloads. It does not meter TLS, discovery, gossip, relay framing, retries inside the transport or other host traffic. Never infer a zero-cost provider contract from these counters.

Prévoir l’espace physique, les métadonnées IPFS, SQLite, les index et les sauvegardes. Exiger un plafond C$0 effectif et un quota du volume laissant assez d’espace pour la reprise. Le compteur couvre les preuves. Le trafic de découverte, TLS, GossipSub, les trames et les autres activités réseau exigent une limite externe.

### Read the dashboard · Lire le tableau de bord

- Direct and relayed counts measure completed outbound peer streams, including repeat reads. They persist through restarts of this store. A private socket read, announcement or failed stream adds no contribution. The last route is recent for two minutes. These counts do not identify people or prove independent reachability. To check that, have a separate reader verify an early CID with the original host off.
- Local allocation counts allocated file blocks under STATE, including scratch, metadata and STATE/backups. Keep these on one filesystem without links. New intake reserves headroom before pulling an object. Samples can lag. Off-host backups, software, filesystem overhead and other applications need separate hard limits.
- Observed network bytes include other traffic on all non-loopback interfaces in the Linux network namespace, so dedicate the host or namespace. The first partial day, missing counters or resets are labelled partial. The meter samples about every three seconds. Reaching its ceiling stops networking. A payload refusal can leave room for smaller reads. External controls must enforce the actual hard ceiling even during outages and before setup.

Les compteurs cumulent les envois directs et relayés terminés, y compris les répétitions. Ils ne prouvent ni la réception par des personnes distinctes ni l’accès Internet. Faites vérifier un ancien CID par un lecteur indépendant après l’arrêt de la source. L’occupation locale inclut les fichiers de travail, les index et STATE/backups sur le même volume. Les copies distantes exigent leur propre plafond. Le trafic observé inclut les autres usages des interfaces hors boucle locale. Une mesure incomplète est signalée. Prévoir des limites externes effectives, car les mesures sont périodiques.

## 3 · Authorized operators only / Exploitants autorisés seulement

The operator authenticates the software, TEST chain, the signed directory policy and the provider placement independently. The private role reuses Beacon's authorized private peer network and Circuit Relay v2. Do not expose a workstation or change router settings. On the dedicated host only, run `sh run.sh identity "$STATE"` once to create a local libp2p **transport** identity. Record only its public peer ID with the authorized directory operator. Never copy the private transport key to another active peer. Follow beacon/peer/README.md for the schemas.

L’exploitant authentifie séparément le logiciel, la chaîne TEST, l’annuaire signé et l’affectation du fournisseur. Le rôle utilise le réseau privé de pairs autorisés de Beacon et Circuit Relay v2. Ne pas exposer un poste de travail ni modifier un routeur. Créer une seule identité de transport sur la machine dédiée avec la commande ci-dessus. Communiquer uniquement l’identifiant public à l’opérateur autorisé. Consulter beacon/peer/README.md.

Place only approved configuration files in STATE / Fichiers approuvés à placer dans STATE

| File / Fichier | Meaning / Fonction |
| --- | --- |
| pins.json | Authenticated first-block pins / Références authentifiées du premier bloc |
| target.json | Independently confirmed node-native-target-1 / Cible confirmée séparément |
| trust.json | node-native-trust-1, two HTTPS bootstrap origins and directory public key / Deux sources HTTPS et clé publique |
| placement.json | node-native-placement-1, provider role, peer ID, approved private listen and optional relay / Rôle provider, écoute privée autorisée et relais facultatif |
| policy.json | JSON with exactly four lowercase SHA-256 values keyed pins, target, trust, placement / Quatre empreintes SHA-256 des fichiers précédents |

Authenticate the SHA-256 of policy.json separately as POLICY_SHA256. Restart with `sh run.sh panel "$STATE" "$POLICY_SHA256"`. Freeze app and policy files against unintended changes. The provided proof-mirror.service is an opt-in systemd template using /opt/sovereign/mirror, /var/lib/sovereign-mirror and /etc/sovereign/mirror.env containing PATH and POLICY_SHA256. Only after operator acceptance, install the unit under /etc/systemd/system, check it with systemd-analyze verify, reload systemd and enable it with `systemctl enable --now proof-mirror.service`. Ensure no earlier panel is running. Start sharing explicitly in the panel. After reboot, check the last verified height and a real external receipt retrieval.

Vérifier séparément POLICY_SHA256, empreinte de policy.json. Relancer le panneau avec la commande ci-dessus. Protéger le logiciel et les politiques. Le modèle systemd fourni est facultatif. Après autorisation, installer l’unité avec les chemins ci-dessus, configurer PATH et POLICY_SHA256, vérifier l’unité, recharger systemd et l’activer. Éviter un second panneau. Lancer le partage dans le tableau de bord. Après redémarrage, vérifier la hauteur et récupérer un reçu depuis un autre réseau.

Only the proof socket STATE/run/proof.sock may feed an approved HTTPS gateway. It serves GET /ipfs/CID for committed proof objects and original v1 receipt links. The gateway operator must provide the domain, TLS, allowed browser origins and independent route. No IPFS admin API is exposed. “Recent direct read” and “Recent relayed read” indicate a completed peer stream within two minutes. They do not establish public Internet availability. “Unconfirmed” is expected until an independent peer retrieves content. Check HTTPS separately from a clean browser.

Seul le canal de preuves STATE/run/proof.sock peut alimenter une passerelle HTTPS autorisée. La passerelle fournit domaine, TLS, origines permises et voie de relève. Aucun accès d’administration IPFS. Une lecture directe ou relayée récente signifie un transfert réussi entre pairs depuis moins de deux minutes. Elle ne confirme pas la disponibilité publique. Vérifier HTTPS séparément dans un navigateur vierge.

## 4 · Recovery and upgrade / Reprise et mise à niveau

Stop the service before copying. Keep independent pins, the latest certified target, directory version and known receipt CID outside the host. Back up the complete ipfs and routes directories with settings.json and the approved public metadata. Protect the transport identity separately. Never include dashboard.url, sockets, temporary work, wallet files, validator material or signing journals. For a replacement machine enroll a new transport identity and approve a new placement. Restore to a fresh private location. Keep the latest traffic counters or apply a smaller remaining allowance. Use a separately verified new program directory for an upgrade. Keep one active instance. Confirm the same chain, latest retained floor and original early receipt after full native replay. On damage, sharing stops until exact replacements are fetched and checked. Missing surviving providers means recovery remains paused. Never reset the history or reuse an older certified floor.

Arrêter le service avant copie. Garder hors machine les références indépendantes, la dernière cible certifiée, la version de l’annuaire et le CID d’un reçu. Sauvegarder ipfs, routes, settings.json et les métadonnées publiques autorisées. Protéger séparément l’identité de transport. Exclure jetons, canaux, données temporaires, portefeuilles et journaux. Pour un remplacement, faire approuver une nouvelle identité et une nouvelle affectation. Restaurer dans un dossier privé neuf. Respecter le budget restant. Installer toute mise à jour dans un autre répertoire vérifié. Une seule instance active. Vérifier chaîne, hauteur et reçu après la relecture native. En cas de dommage, le partage attend la récupération et la vérification des preuves. Sans autre fournisseur, la reprise reste suspendue.
