# Independent IPFS retention · Conservation IPFS indépendante

**Operator C · Private, unsigned, valueless TEST.** [Operating record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7782865666) · [Evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188) · [Browser and NODE inputs](../bounded/inputs.json)

This optional role consumes a separate [Beacon follower](../../beacon/START-HERE.md) store on C. The follower can discover a sender over signed routes and receive proofs directly or through a relay. Run that verifier independently of the publisher. Only the local follower's committed marker and public CID objects enter this archive. Helia Light pins each raw object offline. The archive neither requests data from unknown peers nor interprets a pin as a vote. The browser or native verifier must authenticate every payment.

**Rôle facultatif de C, essai privé sans valeur monétaire.** Installer le lecteur Beacon sur C avec ses propres références de confiance. Il vérifie les preuves avant leur conservation. L’archive Helia lit uniquement les objets publics du lecteur local. Elle ne signe rien et ne décide jamais du solde ni du règlement. Le service de preuves est facultatif et limité à un connecteur Unix privé. Aucun accès Internet n’est activé.

## Installation and recovery · Installation et reprise

Use Node 24.24.0 and a separate unprivileged account with no signing, wallet, relay or admission directories. Authenticate the exact release inputs and the [dependency lock](package-lock.json) independently. An approved offline npm cache is required for the command below. No package lifecycle scripts run. Use absolute paths and a dedicated local filesystem. STORE is private to this single archive. SOURCE is the local read-only verified NODE store. Never point it at a validator. Provide an independent current verified TARGET in node-native-target-1 format and its approved SHA-256. Use the canonical native pins SHA-256 for PIN. These digests must come from outside the mirror.

Utiliser un compte sans privilèges, Node 24.24.0 et un cache npm approuvé. Authentifier séparément le code, les dépendances et la cible certifiée. SOURCE désigne uniquement le magasin public vérifié de NODE. Réserver STORE à cette archive. PIN est l’empreinte du fichier canonique de confiance. Conserver une référence certifiée récente hors de la machine.

~~~sh
set -eu
umask 077
npm ci --offline --ignore-scripts --no-audit --no-fund
mkdir -m 700 "$STORE"
node operator.mjs copy "$STORE" "$BYTES" "$TARGET" "$TARGET_SHA256" "$SOURCE"
node operator.mjs audit "$STORE" "$BYTES" "$TARGET" "$TARGET_SHA256"
~~~

The byte allowance BYTES applies to unique raw payloads including incomplete imports. Retain additional capacity for the follower, SQLite, temporary files, pin metadata, filesystem allocation and backups. Reserve separate hard limits for storage and traffic. This tool cannot enforce provider billing. After interruption repeat the same copy with the same verified target. Committed data stays available across a failed extension. An interrupted copy reserves space before writing. Unreferenced reservations count against the budget. Avoid automatic pruning.

BYTES couvre les objets bruts, y compris les réservations incomplètes. Prévoir séparément les index, le système de fichiers, la copie native, les sauvegardes et le trafic. Répéter la copie interrompue avec la même cible vérifiée. Aucune suppression automatique. Les limites de facturation dépendent du fournisseur.

For continuous private operation, supervise the following command after the initial audited copy. On every launch it checks the independent floor and audits the retained graph before following the local verified marker. A changed chain, missing pin, conflicting ancestor, invalid object or exhausted quota stops advancement. Watch alone opens no listener. Supervise restart after failure and check the cause before resuming. A complete storage rollback to an old but valid floor requires a newer independent reference to detect it.

~~~sh
python -I -B standalone.py watch "$STORE" "$BYTES" "$TARGET" "$TARGET_SHA256" "$SOURCE" "$PIN"
~~~

Use Python 3.12 on Debian for supervised runs. The standalone launcher checks the pinned operator bytes, locks the private runtime directory until the process exits and recovers an abandoned proof.sock only when the same owned socket refuses connection. A busy lock, live listener, unknown file, link or inconclusive error stops startup. Do not remove the socket by hand. Stop any legacy process before switching commands. Keep the launcher beside operator.mjs. Original packages remain unchanged. Direct invocation of the legacy Node entry point lacks this recovery.

Pour les exécutions supervisées sous Debian, utiliser Python 3.12 et placer standalone.py à côté de operator.mjs. Le lanceur vérifie le programme et verrouille le répertoire privé pendant toute l’exécution. Seul un connecteur abandonné du même compte qui refuse la connexion peut être retiré. En cas de conflit, arrêter l’ancien service et vérifier son état. Ne pas supprimer le connecteur manuellement. Aucune archive publiée n’a changé.

An authorized proof operator may append an absolute, dedicated mode-0700 runtime directory to watch, or use serve below without a source. This opts into a private HTTP socket at RUNTIME/proof.sock, with eight active GET responses maximum. It serves only committed /ipfs/CID objects, including the browser's format=raw request. It has no TCP binding, activity feed, key interface or write route. Any separately approved HTTPS ingress must handle browser origin policy, traffic caps, TLS and replacement outside A. The field installation and its HTTPS ingress still need testing.

~~~sh
python -I -B standalone.py serve "$STORE" "$BYTES" "$TARGET" "$TARGET_SHA256" "$RUNTIME"
~~~

Pour suivre les nouvelles preuves sans écoute réseau, utiliser watch après la première copie contrôlée. Le mode serve permet uniquement la lecture par connecteur Unix dans un répertoire privé de mode 0700. Il reste à vérifier ce connecteur sur l’installation prévue. La passerelle HTTPS, sa relève et les plafonds de trafic exigent des affectations distinctes.

Stop the archive before taking a consistent filesystem backup. Restore the entire archive, including the database and both Helia directories, to a new private directory. Verify the current independent floor and run audit before serving. If damaged, rebuild to a separate store from a verified surviving provider. Keep the old evidence intact. To replace an operator, have the successor obtain current anchors independently and run its own native verification. Never transfer a signing journal.

Arrêter l’archive avant de sauvegarder le répertoire complet. Restaurer dans un nouveau répertoire privé, puis vérifier la référence et exécuter audit. En cas de dommage, reconstruire ailleurs depuis une source vérifiée. Le successeur vérifie lui-même les preuves. Aucun journal de signature ne doit être transféré.

## Reproducing the measurements · Reproduire les mesures

Use the retained proof-only ZIP with SHA-256 a96c9ee1963c241003058d86978851bda27ef78089f660c1c45a4ff18ef589e0, GNU coreutils, Python 3.12 and the [authenticated Beacon environment](../bounded/README.md). PINS is the pins.json from that archive. Use a new OUT path. The checker removes only its own temporary copy. For a separate socket check on an approved host append --socket to the node command.

~~~sh
node check.mjs "$ARCHIVE" ../native/evidence/target-515.json "$OUT"
python -P -B verify_receipt.py "$OUT" "$PINS"
python -I -B capacity.py "$ARCHIVE"
~~~

- [Retention](evidence/storage.txt) recovered from a byte limit, an interrupted initial import and an interrupted extension. The first pass pinned 2,066 objects across the original history. One new block required four unique additions. One was already pinned when the extension stopped. With the input copy removed, all 2,066 objects were checked offline and 515 original prefix aliases checked by CID. The aliases avoid storing 24,884,285 bytes of duplicate v1 manifests. Legacy reconstruction stops at the old per-object limit. The linked history remains independent of that format.
- [Native receipt](evidence/receipt.txt) used only nine fetched graph objects plus the separately pinned trust information. It checked the block-2 grant including execution, settlement and quorum. The private socket bind was denied by the execution environment. The recorded request checks called the real handler in process. No operating endpoint, physical recovery, independent host or live payment is claimed.
- [Layout](evidence/layout.json) counts bytes using the released Debian publisher’s serialization of this archived history. It excludes controller state, logs, journals, operating system, filesystem overhead, archive metadata and backups. Cumulative logical writes assume one projection per height. They are neither observed device writes nor a storage reservation. The scratch import timing includes ZIP validation, extraction and fault checks. It is unrelated to cold browser sync.
- Le contrôle porte sur des preuves historiques. Il confirme l’intégrité des objets et le reçu du bloc 2. Il ne mesure ni le temps de reprise d’un téléphone ni la disponibilité du réseau en cas de panne physique.

## Private socket / Connecteur privé

[Restart regression](check_restart.py) runs with check_socket.py in this directory. It kills only its own isolated serving child, restarts both serve and watch with the same store and verifies the original receipt twice per process. It also checks that concurrent starts and another listener are protected. No machine outage or network independence is inferred.

Le contrôle de reprise arrête brutalement son propre processus isolé, relance les deux modes et vérifie le reçu conservé. Cet essai local ne démontre pas la survie à la panne d’une machine.


[Two-boot check on the standard Linux runner](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49894771115/job/153764930742) at 3125b5758dcc70756e74e8f4afc1392fd76f0df0 verified the exact archive, operator and dependency pins. The check removed its temporary source before opening the socket. Two separate serving processes each returned 46 archived objects and 10 original links. Each pass transferred 5,072,142 response body bytes for the 6,921,852-byte raw object set. The test repeated an old receipt, checked identity and gzip, and rejected writes. It opens a private Unix socket only. Neither an independent IPFS provider nor field operation is established.

Le test Linux a relancé le service privé deux fois après suppression de la copie source. Les 46 objets et les 10 anciens liens ont été récupérés à chaque démarrage. Les essais publics, hors hôte et sur appareil physique restent à faire. [Sauvegarde facultative](../incremental/README.md).

~~~sh
python -I -B check_socket.py . ../../beacon/evidence/h11.json.xz
~~~
