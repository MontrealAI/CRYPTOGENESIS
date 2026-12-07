# Exploiter un réseau d’essai natif sans valeur financière sous Ubuntu

[English](UBUNTU-TESTNET-SERVICES.md) · [Parcours de déploiement](START-HERE-FR.md#deploy)

La trousse d’exploitation prépare un validateur inscrit sur un hôte Linux doté de systemd, ainsi qu’un observateur inscrit séparément et authentifié par TLS mutuel (mTLS). L’observateur n’a aucune clé de signature de consensus. Une minuterie horaire vérifie et sauvegarde les certificats publics jusqu’à un point de contrôle conservé indépendamment. L’administrateur du poste décide quand activer les services. Plusieurs validateurs sur un même poste partagent l’alimentation, le stockage, l’administration et le risque de panne.

## Préparer l’hôte et les données publiques

Procurez-vous la trousse d’exploitation authentifiée par une voie distincte et le paquet Python wheel de la même publication. Vérifiez le manifeste signé, l’étiquette et la révision du code au moyen du [guide de vérification pour l’exploitant](../deploy/OPERATOR-START-HERE.md#français). Lancez l’installation à la racine de la trousse. Conservez par une voie de confiance distincte la révision publiée, l’empreinte SHA-256 du wheel, l’identifiant de chaîne, le SHA-256 de la topologie et le SHA-256 du fichier PEM de l’autorité de certification (CA). Chaque validateur et chaque observateur doit posséder son propre certificat mTLS valide. La cérémonie de genèse fournit les preuves de possession signées. [Vérifications préalables au déploiement natif](CONTINUUM-NATIVE-DEPLOYMENT.md)

Prévoyez un environnement Python 3.12 ou ultérieur avec pip sous le contrôle du superutilisateur, les services et minuteries système de systemd, une version d’OpenSSL qui fournit les suites ML-DSA et SLH-DSA du projet, ainsi que libsodium. Certaines versions d’Ubuntu proposent un OpenSSL plus ancien. Vérifiez les primitives réellement disponibles sur l’hôte cible. Si la genèse active Compute, installez dans cet environnement les dépendances compatibles aux versions fixées par la publication source, puis exécutez les essais des fournisseurs. La validation ordinaire mobilise le processeur, le disque, la mémoire et le réseau. Isolez les charges de recherche gourmandes en GPU dans un groupe de ressources distinct.

Affectez aux variables suivantes les chemins de l’installation et les valeurs vérifiées indépendamment. `INPUT` contient les fichiers publics nommés ci-dessous. `PYTHON` désigne l’interpréteur ou l’environnement virtuel qualifié sous le contrôle du superutilisateur. `ROLE` est l’identité inscrite. `LISTEN` est l’adresse numérique d’écoute autorisée. L’empreinte du wheel et la révision publiée doivent correspondre à la provenance authentifiée.

```sh
: "${ROLE:?}" "${LISTEN:?}" "${INPUT:?}" "${PYTHON:?}" "${WHEEL:?}"
: "${RELEASE:?}" "${WHEEL_SHA256:?}" "${CHAIN_ID:?}" "${TOPOLOGY_SHA256:?}" "${CA_SHA256:?}"
"$PYTHON" -V
openssl version
systemd --version
df -h /var/lib /var/log /var/backups
sudo "$PYTHON" -IB deploy/install-ubuntu-testnet.py \
  --role "$ROLE" --listen "$LISTEN" --python "$PYTHON" \
  --release "$RELEASE" --wheel "$WHEEL" --wheel-sha256 "$WHEEL_SHA256" \
  --chain-id "$CHAIN_ID" --topology-sha256 "$TOPOLOGY_SHA256" --ca-sha256 "$CA_SHA256" \
  --genesis "$INPUT/genesis.json" --possession "$INPUT/genesis-possession.json" \
  --topology "$INPUT/topology.json" --ca "$INPUT/ca.pem" --certificate "$INPUT/$ROLE.pem"
```

Pour préparer les fichiers sans privilèges, reprenez la commande sans `sudo` et ajoutez `--root "$STAGE"`, où `$STAGE` est un répertoire vide existant. Une nouvelle exécution avec les mêmes entrées vérifie et réutilise les fichiers installés. Si les données publiques, les octets du moteur d’exécution ou les définitions de services diffèrent, l’installation s’arrête avant d’écraser un fichier en conflit. Une première installation interrompue peut reprendre à partir des fichiers concordants. Le programme vérifie les consentements signés de la genèse et l’inscription des identités de transport, puis écrit les fichiers publics. L’activation des services demeure une décision de l’administrateur.

Pour une nouvelle installation avec une version compatible, ajoutez `--watchdog-seconds` et choisissez l’intervalle en fonction de l’itération la plus lente mesurée sur ce matériel pendant la qualification. Le service se déclare prêt après avoir terminé sa première itération. Si la boucle se bloque, les notifications cessent et systemd peut redémarrer le même rôle local avec son journal de signature existant. Le délai de démarrage vaut deux fois l’intervalle du chien de garde, avec un minimum de trois minutes. Après cinq démarrages sur une fenêtre de six intervalles plus une minute, systemd bloque les tentatives suivantes pour permettre à l’exploitant d’intervenir. Maintenez la surveillance indépendante des points de contrôle. Le chien de garde suit l’état de la boucle locale et l’observateur établit la progression certifiée.

## Mettre en place la garde des clés et démarrer

```sh
sudo systemd-sysusers "/etc/sysusers.d/sovereign-testnet-$ROLE.conf" /etc/sysusers.d/sovereign-testnet-observer.conf
sudo systemd-tmpfiles --create "/etc/tmpfiles.d/sovereign-testnet-$ROLE.conf"
sudo systemctl daemon-reload
sudo systemd-analyze verify "cryptogenesis-native-peer@$ROLE.service" \
  "sovereign-testnet-watch@$ROLE.service" "sovereign-testnet-backup@$ROLE.service" "sovereign-testnet-backup@$ROLE.timer"
```

Installez le portefeuille du validateur déjà inscrit sous `/var/lib/cryptogenesis-native/$ROLE/wallet-1.json` et sa clé privée mTLS sous `peer-key.pem` dans ce même répertoire. Utilisez le mécanisme de transfert de clés approuvé par le site. Les deux fichiers appartiennent à `cryptogenesis-$ROLE`, ont les permissions 0600 et se trouvent dans son répertoire privé de mode 0700. Lors de la première installation, créez les fichiers en mode exclusif afin qu’un fichier existant fasse échouer l’opération. Un répertoire de signataire existant exige les portefeuilles originaux, le journal de signature à jour et l’état de ronde validé. Une nouvelle instance qui réutilise la clé d’un ancien validateur pourrait signer un historique contradictoire. Le programme de préparation ne lit que des fichiers publics. L’installation des clés privées relève de leur dépositaire, et les clés existantes doivent être préservées.

Installez le certificat inscrit séparément de l’observateur sous `/etc/sovereign-testnet/observer/$ROLE.pem` et sa clé TLS sous `$ROLE.key` dans le même répertoire. Réservez l’accès à la clé privée à `sovereign-watch`. Déposez le point de contrôle JSON public obtenu indépendamment sous `/etc/sovereign-testnet/checkpoints/$ROLE.json`, sous le contrôle de l’administrateur. Il doit comprendre `chain_id`, `height` et `tip` (ou `block_id`). Un miroir vide peut démarrer au point de contrôle de la genèse fiable. Pour démarrer à un point ultérieur, placez dans le répertoire `seals/` du miroir le préfixe public complet vérifié indépendamment, dans des fichiers numérotés à partir de `00000001.json`. Attribuez aux certificats publics le mode 0644 et à leur répertoire le mode 0755 afin que l’identité distincte chargée des sauvegardes puisse les lire. Approuvez séparément chaque mise à jour du point de contrôle. La minuterie de sauvegarde consulte cet engagement indépendant. Ses propres observations ne deviennent jamais une source de confiance.

N’autorisez vers le port TCP déclaré dans la topologie que les adresses sources des pairs et observateurs inscrits. Avec UFW, vérifiez chaque règle de la forme `sudo ufw allow proto tcp from "$ENROLLED_SOURCE" to "$LISTEN" port "$PEER_PORT"` avant son application. Consultez `sudo ufw status numbered` et préservez la voie d’administration autorisée avant de modifier un pare-feu en service. Gardez privés les sockets locaux d’admission, les magasins de clés, les commandes d’administration et les diagnostics. Synchronisez l’horloge. Prévoyez de l’espace pour l’historique signé et les points de contrôle conservés, ainsi qu’un support de sauvegarde distinct. Sur un même système de fichiers, la sauvegarde utilise des liens physiques pour partager les fichiers immuables du préfixe. Surveillez les octets disponibles et les inœuds. La capacité nécessaire dépend du travail signé et de la durée de conservation.

```sh
sudo systemctl enable --now "cryptogenesis-native-peer@$ROLE.service" "sovereign-testnet-watch@$ROLE.service"
sudo systemctl start "sovereign-testnet-backup@$ROLE.service"
sudo systemctl enable --now "sovereign-testnet-backup@$ROLE.timer"
systemctl status "cryptogenesis-native-peer@$ROLE.service" "sovereign-testnet-watch@$ROLE.service"
systemctl list-timers "sovereign-testnet-backup@$ROLE.timer"
sudo journalctl --namespace=sovereign-testnet -u "cryptogenesis-native-peer@$ROLE.service" --since today
sudo journalctl --namespace=sovereign-testnet --disk-usage
sudo cat "/var/lib/sovereign-history-input/$ROLE/health.json"
```

Le moniteur consigne l’heure UTC de l’interrogation, la hauteur et la tête qu’il a vérifiées indépendamment, les sources du bloc suivant et les preuves manquantes ou rejetées. Une chaîne inactive peut avoir fait récemment l’objet d’un contrôle sain. Comparez le reçu à un point de contrôle indépendant actuel. Si des travaux acceptés cessent d’avancer, vérifiez que les sources en amont sont joignables. Si deux suites valides se contredisent, l’observateur conserve les deux preuves et inscrit une mise en quarantaine. Faites examiner l’incident avant la reprise. La sauvegarde s’exécute sous une identité système dynamique sans accès au répertoire du signataire. Les journaux font l’objet d’une rotation dans un espace de noms réservé, avec un budget de 256 Mio, 16 Mio par fichier et une limite de conservation de 14 jours. Adaptez ces réglages initiaux à la politique de conservation du poste.

L’administrateur peut lancer les tâches de recherche avec `sudo systemd-run --slice=sovereign-research.slice --uid="$RESEARCH_USER" -- "$RESEARCH_PROGRAM"` après avoir approuvé les chemins, les identités, les limites de processeur, de mémoire et de GPU ainsi que les données. Le validateur installé reçoit une pondération supérieure en cas de concurrence pour les ressources et une limite de 128 tâches. Appliquez à la recherche un plafond de mémoire mesuré dans sa tranche systemd et réservez des ressources au consensus. [Admission publique et mandataire TLS](SOVEREIGN-RELEASE-OPERATIONS.md)

## Vérifier une sauvegarde et restaurer un observateur

L’unité écrit dans le répertoire géré par systemd `/var/lib/private/sovereign-testnet-backup-$ROLE`. Le chemin public `/var/lib/sovereign-testnet-backup-$ROLE` est un lien symbolique destiné à l’administrateur. Pour une sauvegarde manuelle, fournissez un répertoire réel appartenant à l’opérateur. Le programme refuse les destinations symboliques. Après la première exécution planifiée, vérifiez `Result=success` et `ExecMainStatus=0` avec `systemctl show "sovereign-testnet-backup@$ROLE.service" -p Result -p ExecMainStatus`. Vérifiez l’instantané par rapport au point de contrôle indépendant avant de le copier hors du poste.

Selon le calendrier du site, copiez le répertoire d’archive qui ne contient que les données publiées et les points de contrôle authentifiés séparément vers un support hors ligne ou administré indépendamment. Les répliques et liens physiques sur un même disque sont tous exposés à sa perte. Sous le contrôle du responsable du validateur, conservez séparément la sauvegarde chiffrée des clés, la procédure de reprise avec quorum et les données permettant d’établir la continuité jusqu’à la dernière hauteur signée. L’archive publique permet de rétablir un observateur sans clé de signature de consensus.

```sh
: "${RESTORE_PARENT:?}" "${ARCHIVE_ROOT:?}" "${PIN_FILE:?}"
test -d "$RESTORE_PARENT" && test ! -e "$RESTORE_PARENT/observer"
"$PYTHON" -IB qualification/testnet_history_ops.py health \
  --genesis "$INPUT/genesis.json" --seals "$PUBLIC_SEALS" --pin "$PIN_FILE"
"$PYTHON" -IB qualification/testnet_history_ops.py recover \
  --archive-root "$ARCHIVE_ROOT" --pin "$PIN_FILE" --observer "$RESTORE_PARENT/observer"
```

Exécutez ces commandes depuis la trousse authentifiée, avec son wheel vérifié et les dépendances facultatives approuvées. Pour une sauvegarde manuelle, utilisez `backup --genesis "$INPUT/genesis.json" --seals "$PUBLIC_SEALS" --pin "$PIN_FILE" --archive-root "$ARCHIVE_ROOT"`. Le système refuse tout point de contrôle antérieur ou contradictoire, vérifie chaque ronde certifiée et l’état terminal restauré, puis publie l’instantané complet en une seule opération atomique. Le répertoire de destination de la restauration doit être neuf.

Après la première sauvegarde, obtenez un reçu ponctuel de disponibilité à partir du point de contrôle conservé indépendamment et du répertoire réel de sauvegarde. Choisissez `MAX_POLL_AGE_SECONDS` selon l’objectif de fraîcheur du site et la durée prévue du rejeu. La commande exige un accès en lecture à l’archive.

```sh
: "${MAX_POLL_AGE_SECONDS:?}"
"$PYTHON" -IB qualification/testnet_history_ops.py readiness \
  --role "$ROLE" --directory "/var/lib/sovereign-history-input/$ROLE" \
  --genesis "$INPUT/genesis.json" --archive-root "$ARCHIVE_ROOT" --pin "$PIN_FILE" \
  --max-poll-age "$MAX_POLL_AGE_SECONDS"
```

La vérification exige une horloge UTC synchronisée, des services de validation et d’observation actifs et une minuterie de sauvegarde active. Elle rejoue les certificats publics jusqu’au dernier bloc annoncé par l’observateur, confirme le point de contrôle indépendant dans cet historique, puis rejoue la sauvegarde jusqu’au même point. Une mise en quarantaine ou une donnée manquante, périmée ou incohérente bloque le reçu. Le résultat décrit l’état local au moment de la vérification. Consignez séparément l’accessibilité des pairs indépendants, le traitement des charges, les exercices de reprise et l’exploitation soutenue.

Pour la maintenance locale, arrêtez dans l’ordre la minuterie, l’observateur puis le validateur. Pour que l’arrêt d’urgence persiste après redémarrage, utilisez `sudo systemctl disable --now "sovereign-testnet-backup@$ROLE.timer" "sovereign-testnet-watch@$ROLE.service" "cryptogenesis-native-peer@$ROLE.service"`. Arrêtez aussi toute sauvegarde en cours. Avant une mise à niveau planifiée, approuvez la nouvelle source signée, préparez-la dans un répertoire distinct, rejouez la sauvegarde publique conservée et comparez le résultat aux engagements obtenus indépendamment. Avant tout remplacement, mettez l’ancien signataire hors service et empêchez-le de signer de nouveau. Ne restaurez jamais un ancien journal de signature sous une clé de validateur encore active. La réinscription, la rotation de clé et le remplacement autorisé passent par le protocole natif. [Garde et migration](CONTINUUM-NATIVE-DEPLOYMENT.md)

La trousse permet un exercice local contrôlé sans valeur financière. La mise en service du poste exige un accès autorisé à l’hôte, la qualification de sa version d’Ubuntu, du stockage et du pare-feu, des points de contrôle indépendants et une garde opérationnelle des clés. Consignez les contrôles réellement effectués par l’opérateur sur cet hôte avant de le déclarer qualifié.
