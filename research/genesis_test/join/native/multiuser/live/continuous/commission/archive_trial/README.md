# Start here · Démarrer ici

**SOVEREIGN Ω NODE ∞ · Valueless TEST · Essai sans valeur**

**Waiting for approval · En attente d’autorisation.** [Operating decision / Exploitation](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7788740760) · [Proof Mirror guide / Guide du miroir](../../mesh/passage/mirror/START-HERE.md) · [Evidence / Résultats](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188)

The archive is closed. The original receipt proves a 100 TEST grant at block 2. It gives no current balance. An operator keeps public proofs available without a wallet, validator key or hosted IPFS account. Two new operators and a cellular iPhone witness can run the archive trial independently of Host B and all live validators once the archive assignments and approvals are accepted.

L’archive est close. Le reçu d’origine prouve un versement de 100 TEST au bloc 2. Il ne donne aucun solde actuel. Un opérateur conserve les preuves publiques sans portefeuille, clé de validation ou compte IPFS hébergé. Dès que les autorisations propres à l’archive sont réunies, deux nouveaux opérateurs et un témoin sur iPhone utilisant le réseau cellulaire peuvent procéder sans attendre l’hôte B ni les validateurs.

## 1 · Check the package / Vérifier le logiciel

An administrator supplies a dedicated Debian 13 amd64 account, the [listed prerequisites](../../mesh/passage/mirror/START-HERE.md), libsodium.so.23 and independently authenticated copies of these tools, the ZIP, the TEST distribution public key and a detached signature of the **exact** [mirror2.json](mirror2.json) bytes. Require independent review on this exact build. Keep approvals separate from the download. No signer or signature has been supplied. Never accept a key suggested by a download page or route.

L’administrateur prépare un compte Debian 13 amd64 distinct, les prérequis du guide, libsodium.so.23 et les outils vérifiés. Confirmer séparément la révision indépendante, la clé publique de distribution TEST et la signature détachée du fichier mirror2.json exact. Ne jamais prendre la clé du site de téléchargement. Aucune signature fournie à ce jour.

From this folder / Dans ce dossier

~~~sh
python -I -B release.py inspect "$ZIP"
~~~

Inspection checks bytes only. Mirror2 carries Helia 7.2.1. The ZIP name remains unchanged. It contains 8,575 indexed files plus the index itself. SHA-256 of the ZIP is `10b6cb0f5ea6da9858d3609f9959c2766398ee1cce10ced03e57f0f752074c1f`. The detached signature uses Ed25519, 64 raw bytes, and the public key is unpadded base64url. A signature here covers this private TEST archive package only. It grants no network placement, production release, voting authority or approval of the separate publisher.

Cette inspection vérifie uniquement les octets. L’archive contient Helia 7.2.1, 8 575 fichiers indexés et l’index. La signature Ed25519 de 64 octets et la clé publique en base64url sans remplissage concernent exclusivement ce paquet privé. Elles ne donnent aucun droit de déploiement ou de vote.

## 2 · Set up once / Configurer une fois

After authorization, choose a new private folder. Keep your previous installation. Record the start time before the first step and note any assistance needed.

Après autorisation, choisir un nouveau dossier privé. Garder l’installation précédente. Noter l’heure de départ avant la première étape et toute aide reçue.

~~~sh
python -I -B release.py setup "$ZIP" "$SIGNATURE" "$PUBLIC_KEY" "$DEST"
~~~

Open the private link in `$DEST/state/dashboard.url` on this machine. **Never share that link.** Under **Help preserve the network**, choose full history or selected proofs and your space and daily transfer limits. The dashboard starts with sharing off. To opt in, use the [approved placement and restart procedure](../../mesh/passage/mirror/START-HERE.md). A full store pauses new intake. Confirm operating system and network limits, backups and zero overages with the administrator. The dashboard by itself cannot cap a provider bill.

Sur cet appareil, ouvrir le lien privé dans `$DEST/state/dashboard.url`. **Ne jamais partager ce lien.** Sous **Aider à préserver le réseau**, choisir l’historique complet ou les preuves choisies et fixer les limites de stockage et de transfert quotidien. Le partage est désactivé au départ. Utiliser la [procédure approuvée](../../mesh/passage/mirror/START-HERE.md) pour l’activer et redémarrer automatiquement. Un disque plein suspend l’ajout de preuves. Confirmer les quotas du système, le trafic, les sauvegardes et l’absence de dépassements facturables.

## 3 · Witness the receipt / Vérifier le reçu à distance

Only after the authorized administrator has confirmed physical shutdown of the original source, run each command from an independent cold reader using the same approved mirror. The operator supplies public chain pins, signed-directory trust, its independent SHA-256 and the independently recorded SHA-256 of the approved mirror’s public peer ID. No peer address is entered. Only approved private routes are supported. Discovery requires at least two HTTPS origins. Separate administration needs external confirmation.

Une fois la mise hors tension physique de la source confirmée, utiliser un lecteur indépendant à froid et le même miroir autorisé. Fournir les ancrages publics, les paramètres de confiance de l’annuaire signé, leur empreinte indépendante et celle de l’identifiant public du miroir. Aucune adresse de pair à saisir. Deux origines HTTPS au minimum sont nécessaires. Faire confirmer séparément leur indépendance.

~~~sh
python -I -B witness.py "$DEST/app" "$ZIP" "$SIGNATURE" "$PINS" "$TRUST" "$PUBLIC_KEY" "$TRUST_SHA256" "$MIRROR_SHA256" direct
python -I -B witness.py "$DEST/app" "$ZIP" "$SIGNATURE" "$PINS" "$TRUST" "$PUBLIC_KEY" "$TRUST_SHA256" "$MIRROR_SHA256" relay
~~~

Each invocation starts without a proof or route cache. It requires the requested transport on all nine reads, then checks the original receipt with the installed native verifier. Keep the JSON output private until redacted. Time to a verified receipt includes package checks. Payload bytes and peak memory exclude some overhead. Measure actual host counters, disk allocation and backups separately.

Chaque commande commence sans cache. Les neuf lectures doivent emprunter le chemin demandé. Le vérificateur natif contrôle ensuite le reçu d’origine. Garder les résultats privés avant anonymisation. La durée inclut la vérification du logiciel. Mesurer séparément les compteurs réels du réseau, du disque et des sauvegardes.

**Also test Safari over cellular.** On a fresh physical iPhone use the independently authenticated browser and the original receipt link through approved HTTPS. Collect the verifier result, CID, surviving gateway and mirror readback. Reboot the mirror with the source still off. Repeat all three paths and record restart and catch-up time. Neither the native tool nor a stream count proves browser verification, different operators or a power outage. Record public-safe evidence in #188, decisions in #184. No manual archive upload. No private addresses, tokens, wallet data, credentials or journals in evidence.

**Vérifier aussi Safari sur le réseau cellulaire.** Sur un iPhone physique sans cache, ouvrir le lien du reçu d’origine dans le navigateur authentifié par HTTPS. Relever le résultat de vérification, le CID et la provenance confirmée par la passerelle et le miroir. Redémarrer le miroir en gardant la source éteinte. Répéter les trois parcours et chronométrer le rattrapage. Le compteur de flux ne prouve ni la vérification dans Safari, ni l’indépendance des opérateurs, ni la panne physique. Consigner les résultats anonymisés dans #188 et les décisions dans #184. Aucun téléversement d’archive, renseignement privé, secret ou journal de signature.

### Observe one unavailable origin at a time · Vérifier chaque origine séparément

Use the same approved trust digest throughout. Number origins from **1** in the order in that file. Keep the source physically off. At each stage run both commands above with all origins available. During each separately authorized interruption, append `--expect-unavailable 1` to **both** commands for the first origin, restore it and repeat for each other index. Repeat the entire sequence after the surviving mirror reboots. Obtain separate cold reads from each operator’s mirror and keep the same mirror fingerprint within each sequence. Each invocation probes every origin. It never interrupts a service or suppresses a response.

Pour chaque miroir, effectuer les deux lectures avec toutes les origines actives, puis pendant chaque interruption autorisée. Ajouter `--expect-unavailable 1` aux deux commandes pour la première origine dans le fichier de confiance, la rétablir et recommencer avec chaque autre numéro. Répéter après redémarrage du miroir, la source toujours hors tension. Garder la même empreinte de confiance. Le programme interroge toutes les origines sans en désactiver aucune.

The report lists only ordinal positions and observed directory results. In this mode the named position must return no parsed document. Every other position must supply a current signed record at the selected version. An unreadable response, a timeout or a failed request can all produce `no-document`. That observation cannot establish an outage. Correlate it with the administrator’s independent start and stop record, the surviving mirror’s actual deliveries, and separate Safari results. A repeated read never adds an operator.

Le rapport indique les positions et les réponses observées. Une absence de document lisible ne démontre pas une panne. Conserver séparément la confirmation de l’administrateur, les mesures du miroir et les résultats Safari. Ne jamais compter deux lectures comme deux opérateurs.

### Local software check · Contrôle local du logiciel

In an isolated Debian review environment, use the checked mirror2 installation as APP, the original closed 516-block public proof directory as PROOFS and the pinned Python environment on PATH. Run from this directory.

~~~sh
node check_routes.mjs
python -I -B check_bootstrap.py "$APP" "$PROOFS"
~~~

This separate regression uses only disposable loopback peers and signed local directories. The installed Helia store selects the original prefix through height 2. A fresh subscriber receives an archived GossipSub hint and reads nine objects for each direct and relayed case. Both listeners serve the baseline. One at a time, the listeners return HTTP 503. The second mirror process reopens the same store with no source path. The native verifier checks all twelve results and the mirror’s cumulative delivery counters must match. The process uses a fresh test identity after restart. The publisher, real authorities and field witness are absent.

Ce contrôle local utilise un seul ordinateur. Deux répertoires signés annoncent des chemins vers le même miroir. Le contrôle reprend le préfixe du bloc 2 après redémarrage du processus, vérifie les douze lectures et compare les compteurs de livraison. Aucun arrêt physique, réseau externe, serveur HTTPS de terrain ou téléphone réel n’intervient. Le contrôle n’autorise aucune diffusion.
