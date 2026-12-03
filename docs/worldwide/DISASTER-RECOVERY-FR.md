# Reprise après sinistre

<a id="scheduled-backups"></a>

## Sauvegarde Ubuntu selon la version et l’installation

Le 3 décembre 2026, un invité QEMU Ubuntu 24.04.5 exécutait systemd 255 comme PID 1. La minuterie horaire RC.6 d’origine pour `validator-1` était activée et attendait sa prochaine échéance. Le démarrage du service de sauvegarde associé a donné `Result=exit-code` et `ExecMainStatus=1`. Avec `DynamicUser=yes`, systemd présentait le répertoire `StateDirectory` par un lien symbolique. L’utilitaire publié l’a refusé avec `choose a real backup directory` avant de consigner une sauvegarde vérifiée. Dans un second invité neuf, la minuterie horaire d’origine a ensuite déclenché le service. Il a de nouveau quitté avec le code 1 sans créer d’instantané. Maintenez en attente la sauvegarde planifiée d’origine et la mise en service physique. [Échec de la minuterie d’origine](../evidence/ubuntu-systemd-backup/original-hourly-failure.json) · [Journal du service d’origine et code de sortie](../evidence/ubuntu-systemd-backup/rc6-original-failure.json) · [Éléments authentifiés de l’invité](../evidence/ubuntu-systemd-backup/guest-materials.json)

Pour une restauration RC.6 sans valeur, suivez la procédure manuelle ci-dessous avec un véritable répertoire d’archive dédié et une tête publique conservée indépendamment. Un essai distinct sous Debian 13 a sauvegardé puis restauré un observateur sans clé jusqu’à la hauteur 14 avec les outils RC.6 installés. Vérifiez l’archive et restaurez la tête choisie dans une destination neuve avant de consigner le succès. L’essai manuel et les contrôles hébergés des plateformes conservent leur portée initiale. [Reçu de sauvegarde et de restauration manuelles](../evidence/ubuntu-systemd-backup/rc6-manual-restore.json)

**Deux configurations corrigées ont été exercées sous systemd.** Avec le paquet Python RC.6 publié, un complément local lié aux empreintes vérifiées a créé le premier instantané à la hauteur 14 lors d’un démarrage direct du service. Dans un autre invité neuf, la minuterie RC.6 d’origine a également créé le premier instantané dans un répertoire d’état vide avec ce complément. [Premier instantané RC.6 créé par la minuterie](../evidence/ubuntu-systemd-backup/override-hourly-first-snapshot.json)

L’unité issue de la révision candidate `8afe70a48e6d276420866bfbb45ef0377221a727` a ensuite revalidé ses 16 fichiers publics lors d’un déclenchement réel de la minuterie horaire d’origine. Lors de l’essai de première création, la minuterie de l’unité candidate a également écrit un nouvel instantané à la hauteur 14 après conservation de l’instantané complet précédent dans un autre répertoire. Les deux créations planifiées ont donné le code 0 et les mêmes empreintes pour les 16 fichiers. Un observateur neuf sans clé a retrouvé la tête et la racine d’état consignées indépendamment. Un point de contrôle substitué a été refusé sans modifier l’archive, tout comme un lien symbolique arbitraire. Seule l’horloge de l’invité en mémoire vive a été avancée avant chaque échéance. L’invité disposait uniquement de l’interface de bouclage. Le signataire et la surveillance du réseau sont restés inactifs. La tenue à une panne électrique exige un essai sur stockage physique. [Reçus des deux premières créations par minuterie](../evidence/ubuntu-systemd-backup/first-scheduled-backups.json) · [Reçu d’exécution, de déclenchement et de restauration](../evidence/ubuntu-systemd-backup/full-system-guest.json) · [Révision, unité et point de contrôle indépendant](../evidence/ubuntu-systemd-backup/correction-verification.json)

Pour une version ultérieure comme RC.7, authentifiez sa propre étiquette publiée, ses fichiers et l’unité installée. La révision candidate modifie la destination de l’archive dans le modèle de l’unité. L’installateur, la minuterie et l’utilitaire d’historique conservent les octets publiés dans RC.6. Le complément ci-dessous est propre à RC.6. Répétez l’essai sur l’hôte visé avant d’accepter une exploitation sans intervention. La machine physique de Montréal, la reprise hors site, les alertes externes et la garde indépendante exigent encore des preuves sur site. [Modèle de service corrigé](../../deploy/sovereign-testnet-backup@.service.in) · [Unité Ubuntu et procédure de reprise](../UBUNTU-TESTNET-SERVICES-FR.md) · [Sélection de la version](VALIDATOR-OPERATOR-GUIDE-FR.md#select-release)

### Reproduire la source testée dans l’invité

Le [relevé de la source candidate](../evidence/ubuntu-systemd-backup/candidate-public-source.json) identifie une révision publique dont l’arbre complet est identique à celui du parent enregistré. L’application du [correctif source ciblé](../evidence/ubuntu-systemd-backup/source-correction.patch) à cette base doit reproduire l’arbre de la révision candidate. SOURCE_CHECKOUT désigne un dépôt Git local contenant la révision publique et PATCH_FILE le chemin absolu du correctif brut. Un index temporaire préserve les fichiers de travail et l’index habituel.

```bash
(
  set -euo pipefail
  : "${SOURCE_CHECKOUT:?}" "${PATCH_FILE:?}"
  BASE=2cac66b797d044c3d6ba751f424926f1819c352b
  EXPECTED_TREE=fef270ad7ea5ca19beea9107e7bb1139d607b21a
  test "$(git -C "$SOURCE_CHECKOUT" rev-parse "$BASE^{tree}")" = 04323cc64c458bdaef3ac37bc68628822879b325
  printf '%s  %s\n' d920e94c8422fdacc6d1d41f0a454fc6f71dce69ef7ae24427468c7edc438709 "$PATCH_FILE" | sha256sum --check --strict -
  INDEX_DIR=$(mktemp -d)
  trap 'rm -f -- "$INDEX_DIR/index"; rmdir -- "$INDEX_DIR"' EXIT
  export GIT_INDEX_FILE="$INDEX_DIR/index"
  git -C "$SOURCE_CHECKOUT" read-tree "$BASE"
  git -C "$SOURCE_CHECKOUT" apply --cached "$PATCH_FILE"
  test "$(git -C "$SOURCE_CHECKOUT" write-tree)" = "$EXPECTED_TREE"
  printf '%s\n' "$EXPECTED_TREE"
)
```

### Préparer un complément local pour l’installation RC.6 publiée

Cette procédure s’applique à une installation RC.6 sans valeur et autorisée. Munissez-vous du reçu de l’installateur approuvé et de l’unité de service d’origine. ASSETS désigne les téléchargements de la version authentifiés séparément, ROLE le rôle inscrit, SITE_PYTHON le chemin exact de l’interpréteur administré consigné à l’installation et OVERRIDE_HELPER votre copie du [générateur RC.6 à empreinte vérifiée](../evidence/ubuntu-systemd-backup/RC6_Backup_Override.py). Dans le ZIP international authentifié, le fichier se trouve à `sources/docs/evidence/ubuntu-systemd-backup/RC6_Backup_Override.py`. Depuis la page source publique de GitHub, téléchargez le fichier Python brut. Exécutez les blocs dans la même session Bash. Le premier bloc crée un complément à examiner dans un nouveau répertoire. Sous Debian, l’installateur d’origine a préparé 532 fichiers. Le générateur a refusé une trousse modifiée ainsi que la substitution de la révision, de l’empreinte du paquet Python, de l’interpréteur et de l’unité d’origine. [Reçu de préparation hors ligne](../evidence/ubuntu-systemd-backup/rc6-cold-drop-in-render.json)

```bash
set -euo pipefail
: "${ASSETS:?}" "${ROLE:?}" "${SITE_PYTHON:?}" "${OVERRIDE_HELPER:?}"
BACKUP="sovereign-testnet-backup@$ROLE.service"
TIMER="sovereign-testnet-backup@$ROLE.timer"
UNIT="/etc/systemd/system/$BACKUP"
NEW=$(mktemp -d)
NAME=30-managed-backup-directory.conf
printf '%s  %s\n' 4c36327ae446c5da940ddb0746c2e0dcbed7fb0c4a97ed42c1230c818bbfa3a4 "$OVERRIDE_HELPER" | sha256sum --check --strict -
systemctl cat "$BACKUP"
python3 -I "$OVERRIDE_HELPER" --kit "$ASSETS/operator-deployment.zip" --unit "$UNIT" \
  --release-record /etc/cryptogenesis-native/release.json --role "$ROLE" \
  --python "$SITE_PYTHON" --output "$NEW/$NAME"
cat "$NEW/$NAME"
```

Pendant une fenêtre de maintenance autorisée, examinez l’unité d’origine et tous ses compléments. Seul le dernier argument de la commande doit changer. Il devient `--archive-root /var/lib/private/sovereign-testnet-backup-$ROLE`, en remplaçant ROLE par le rôle inscrit. Si un autre réglage local remplace la commande, attendez la décision du site. Installez le fichier examiné et vérifiez la commande effective ainsi que ses protections.

```bash
sudo install -d -o root -g root -m 0755 "$UNIT.d"
if sudo test -e "$UNIT.d/$NAME" || sudo test -L "$UNIT.d/$NAME"; then
  sudo test ! -L "$UNIT.d/$NAME"
  sudo cmp "$NEW/$NAME" "$UNIT.d/$NAME"
else
  sudo install -o root -g root -m 0644 "$NEW/$NAME" "$UNIT.d/$NAME"
fi
sudo systemctl daemon-reload
sudo systemd-analyze verify "$BACKUP" "$TIMER"
systemctl show "$BACKUP" -p ExecStart -p FragmentPath -p DropInPaths -p DynamicUser -p PrivateNetwork -p ProtectSystem -p NoNewPrivileges
```

Une fois la commande effective confirmée, démarrez directement le service corrigé et vérifiez `Result=success` et `ExecMainStatus=0`. Activez la minuterie pour l’essai sur le site et consignez son échéance.

```bash
sudo systemctl start "$BACKUP"
systemctl show "$BACKUP" -p Result -p ExecMainStatus -p ExecMainStartTimestampMonotonic
sudo systemctl enable --now "$TIMER"
systemctl list-timers --all "$TIMER"
```

Après l’échéance, relevez un nouveau déclenchement et un horodatage de démarrage du service supérieur au précédent. Vérifiez le code de sortie et la présence d’un instantané restaurable. Conservez la planification horaire d’origine.

```bash
systemctl show "$TIMER" -p LastTriggerUSec -p NextElapseUSecRealtime
systemctl show "$BACKUP" -p Result -p ExecMainStatus -p ExecMainStartTimestampMonotonic
```

Pour cet essai, transférez l’archive publique de la minuterie au dépositaire chargé de la reprise et affectez le chemin de cette copie à ARCHIVE_ROOT. PIN_FILE désigne le point de contrôle conservé indépendamment et RESTORE_PARENT un répertoire accessible en écriture sur la machine de reprise. KIT et PYTHON désignent la trousse opérateur authentifiée et son interpréteur. Exécutez uniquement la restauration sur cette copie. Pour démontrer que la minuterie crée l’instantané, commencez l’essai sans instantané à la hauteur approuvée indépendamment. Un déclenchement à une hauteur déjà archivée démontre une revalidation.

```bash
: "${KIT:?}" "${PYTHON:?}" "${ARCHIVE_ROOT:?}" "${PIN_FILE:?}" "${RESTORE_PARENT:?}"
test -d "$RESTORE_PARENT"
test ! -e "$RESTORE_PARENT/from-timer"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" recover \
  --archive-root "$ARCHIVE_ROOT" --pin "$PIN_FILE" --observer "$RESTORE_PARENT/from-timer"
```

Conservez le complément examiné et son empreinte avec le dossier du site. Avant une mise à niveau, désactivez la minuterie et arrêtez le service de sauvegarde pendant une fenêtre autorisée. Comparez le fichier `30-managed-backup-directory.conf` installé à la copie examinée, puis déplacez-le dans l’espace de repli hors du répertoire de l’unité. Rechargez systemd et vérifiez la commande effective, le paquet Python et l’utilitaire de la nouvelle version avant un nouvel essai sur site. Le complément contient les chemins du lanceur et de l’utilitaire RC.6.

Pour la réception d’un site, consignez l’empreinte de l’unité et de tout complément local, le déclenchement réel de la minuterie, l’identifiant d’exécution du service, son code de sortie et les empreintes des fichiers de l’instantané. Le dépositaire de la reprise restaure dans une destination neuve et compare la chaîne, la hauteur et la tête au point de contrôle conservé séparément. Inscrivez son domaine de contrôle et le reçu public dans la [fiche de mise en service](site-evidence-template.json).

<a id="recovery"></a>

## Sauvegarder et restaurer l’historique public

Utilisez le kit opérateur authentifié et son paquet Python associé. GENESIS désigne la genèse native approuvée, SEALS les rondes publiques certifiées, PIN_FILE la tête publique retenue séparément avec identité, hauteur et tête, ARCHIVE_ROOT la destination des sauvegardes publiques, RESTORE_PARENT un répertoire de relève accessible en écriture. Les archives de rondes natives et les registres JSONL attestés ont des vérificateurs distincts. Confirmez que le site utilise ce profil natif.

```bash
: "${KIT:?}" "${PYTHON:?}" "${GENESIS:?}" "${SEALS:?}" "${PIN_FILE:?}" "${ARCHIVE_ROOT:?}" "${RESTORE_PARENT:?}"
test -d "$RESTORE_PARENT"
test ! -e "$RESTORE_PARENT/observer"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" health --genesis "$GENESIS" --seals "$SEALS" --pin "$PIN_FILE"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" backup --genesis "$GENESIS" --seals "$SEALS" \
  --pin "$PIN_FILE" --archive-root "$ARCHIVE_ROOT"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" recover --archive-root "$ARCHIVE_ROOT" \
  --pin "$PIN_FILE" --observer "$RESTORE_PARENT/observer"
```

Comparez identité, hauteur certifiée, tête et racine d’état au point de contrôle et à l’observateur indépendant. Copiez la sauvegarde publique hors site puis restaurez-la sur un autre système autorisé dans un nouvel emplacement. Mesurez la perte de données maximale (RPO), le délai de rétablissement (RTO) et le coût opérateur. Un lien physique ou instantané sur le même disque en partage le risque. La sauvegarde publique sert à un observateur. La garde conserve séparément les données de reprise privées.

<a id="incident"></a>

## Contenir, rétablir et mettre à niveau

1. Préservez les entrées signées, la dernière tête acceptée indépendamment, l’heure, la commande précise et les obligations ouvertes. Calculez l’empreinte des preuves publiques. Communiquez les éléments restreints par les canaux inscrits.
2. Si l’observateur détecte des successeurs certifiés incompatibles, suspendez l’admission et mettez les preuves en quarantaine. Si la continuité d’un signataire est incertaine, neutralisez-le avant tout remplacement. Avisez le responsable d’incident et les témoins indépendants.
3. Reconstruisez un observateur sans clé de signature depuis les preuves hors site, comparez sa tête, puis vérifiez les obligations ouvertes et leur règlement unique. Exigez la confirmation du dépositaire indépendant et une décision de reprise autorisée.
4. Pour une mise à niveau, vérifiez la nouvelle version signée et préparez-la sous une racine distincte. Sauvegardez le registre public, testez le repli logiciel et la compatibilité avec l’état finalisé. Si la transition gouvernée est activée, reprenez vers l’avant selon ses règles. Ne rembobinez ni le signataire ni une transition d’époque. [Reprise gouvernée](../NATIVE-PROTOCOL-CONTINUITY.md) · [Remplacement d’un validateur](../VALIDATOR-REPLACEMENT.md)
