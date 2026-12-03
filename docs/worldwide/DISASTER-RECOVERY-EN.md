# Disaster recovery

<a id="scheduled-backups"></a>

## Ubuntu backup by release and installation

On 3 December 2026, an Ubuntu 24.04.5 QEMU guest ran systemd 255 as PID 1. Its unmodified RC.6 hourly timer for `validator-1` was enabled, active and waiting. Starting the associated backup service returned `Result=exit-code` and `ExecMainStatus=1`. With `DynamicUser=yes`, systemd exposed its `StateDirectory` through a symlink. The released helper refused it with `choose a real backup directory` before recording a verified backup. A second pristine guest then let the unmodified hourly timer launch that service. It again exited 1 and left no snapshot. Keep the stock scheduled path and physical commissioning on hold. [Original hourly failure](../evidence/ubuntu-systemd-backup/original-hourly-failure.json) · [Original service journal and exit status](../evidence/ubuntu-systemd-backup/rc6-original-failure.json) · [Authenticated guest materials](../evidence/ubuntu-systemd-backup/guest-materials.json)

For valueless RC.6 recovery, use the manual procedure below with a real, dedicated archive directory and an independently retained public head. A separate Debian 13 rehearsal of the installed RC.6 tools backed up and recovered a keyless observer through height 14. Check the archive contents and restore the selected head to a new destination before recording success. The manual rehearsal and hosted platform checks retain their original scope. [Manual backup and restore receipt](../evidence/ubuntu-systemd-backup/rc6-manual-restore.json)

**Two corrected configurations were exercised under systemd.** With the released RC.6 wheel, a digest-bound local drop-in created the first height-14 snapshot on a direct service start. In a separate pristine guest, the unchanged RC.6 timer also created the first snapshot in an empty state directory using that drop-in. [Scheduled RC.6 first snapshot](../evidence/ubuntu-systemd-backup/override-hourly-first-snapshot.json)

The candidate unit from source `8afe70a48e6d276420866bfbb45ef0377221a727` then revalidated its 16 public files on an actual firing of the unchanged hourly timer. In the first-creation trial, the candidate’s timer also wrote a new height-14 snapshot after the prior complete snapshot had been preserved in another directory. Both scheduled creations exited 0 and produced the same 16 file hashes. A fresh keyless observer recovered the independently recorded tip and state root. A substituted checkpoint failed without changing the archive, and the writer refused an arbitrary symlink. Only the RAM-backed guest’s clock was advanced before each deadline. The guest had loopback only, with the signer and network watcher inactive. Power-loss durability requires a physical storage trial. [Two first-snapshot timer receipts](../evidence/ubuntu-systemd-backup/first-scheduled-backups.json) · [Real service, timer and restore receipt](../evidence/ubuntu-systemd-backup/full-system-guest.json) · [Source, template and independent checkpoint](../evidence/ubuntu-systemd-backup/correction-verification.json)

For a successor such as RC.7, authenticate its own published tag, release assets and installed unit. The candidate changed the backup service template’s archive destination while preserving the released installer, timer and history helper bytes. The RC.6 override below is bound to RC.6. Rehearse on the target host before accepting unattended operation. Physical Montréal hardware, off-site recovery, external alerts and independent custody still require site evidence. [Corrected service template](../../deploy/sovereign-testnet-backup@.service.in) · [Ubuntu unit and recovery procedure](../UBUNTU-TESTNET-SERVICES.md) · [Release selector](VALIDATOR-OPERATOR-GUIDE-EN.md#select-release)

### Reproduce the source tested in the guest

The [candidate source record](../evidence/ubuntu-systemd-backup/candidate-public-source.json) identifies a public commit with the same complete tree as the candidate’s recorded parent. Applying the [focused source patch](../evidence/ubuntu-systemd-backup/source-correction.patch) to that base must produce the recorded candidate tree. Set SOURCE_CHECKOUT to a local Git checkout containing the public base and PATCH_FILE to the absolute path of the raw patch. A temporary index keeps the checked-out files and existing staging area intact.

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

### Render a local override for the exact published RC.6 installation

Use this procedure only for the authorized valueless RC.6 installation. Have the approved installer’s original release record and base service at hand. Set ASSETS to the separately authenticated release downloads, ROLE to the enrolled role, SITE_PYTHON to the exact administrator-controlled interpreter recorded in that installation, and OVERRIDE_HELPER to your downloaded copy of the [digest-checked RC.6 generator](../evidence/ubuntu-systemd-backup/RC6_Backup_Override.py). In the authenticated worldwide ZIP, the file is `sources/docs/evidence/ubuntu-systemd-backup/RC6_Backup_Override.py`. From the public GitHub source page, download the raw Python file. Run the blocks in the same Bash session. The first block writes a proposed drop-in to a new review directory. On Debian, the original installer staged 532 files. The generator refused a changed kit, source, wheel pin, interpreter and base unit. [Cold rendering receipt](../evidence/ubuntu-systemd-backup/rc6-cold-drop-in-render.json)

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

During an approved maintenance window, review the original service and all existing drop-ins. The proposed command must differ only in its final archive argument, now `--archive-root /var/lib/private/sovereign-testnet-backup-$ROLE` with the enrolled role substituted. If another local setting replaces the command, pause for a site decision. Install the reviewed file, then inspect the effective command and its sandbox settings.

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

Once the effective command matches, start the corrected service directly and confirm `Result=success` and `ExecMainStatus=0`. Enable the timer for the site trial and record the scheduled deadline.

```bash
sudo systemctl start "$BACKUP"
systemctl show "$BACKUP" -p Result -p ExecMainStatus -p ExecMainStartTimestampMonotonic
sudo systemctl enable --now "$TIMER"
systemctl list-timers --all "$TIMER"
```

After the deadline, record a new timer trigger and an increased service start timestamp, a successful exit and a restorable snapshot. Keep the original hourly schedule.

```bash
systemctl show "$TIMER" -p LastTriggerUSec -p NextElapseUSecRealtime
systemctl show "$BACKUP" -p Result -p ExecMainStatus -p ExecMainStartTimestampMonotonic
```

For this check, transfer the timer’s public archive to the recovery custodian and set ARCHIVE_ROOT to that copy. Set PIN_FILE to the independently retained checkpoint and RESTORE_PARENT to a writable directory on the receiver. KIT and PYTHON are the authenticated operator kit and its paired interpreter. Run only recovery against this copy. To demonstrate creation by the timer, start the trial with no snapshot at the selected, independently approved height. A timer firing at an existing height demonstrates revalidation.

```bash
: "${KIT:?}" "${PYTHON:?}" "${ARCHIVE_ROOT:?}" "${PIN_FILE:?}" "${RESTORE_PARENT:?}"
test -d "$RESTORE_PARENT"
test ! -e "$RESTORE_PARENT/from-timer"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" recover \
  --archive-root "$ARCHIVE_ROOT" --pin "$PIN_FILE" --observer "$RESTORE_PARENT/from-timer"
```

Retain the reviewed drop-in and its hash with the site record. Before upgrading, disable the timer and stop the backup service in an approved window. Compare the installed `30-managed-backup-directory.conf` to the reviewed file, then move that file to rollback storage outside the unit directory. Reload systemd and inspect the effective successor command, wheel and helper before running a new site trial. The drop-in embeds the RC.6 launcher and helper paths.

For a site acceptance trial, record the unit hash and any local drop-in, the actual timer trigger, the service invocation and exit status, and the hashes of the snapshot files. Have the recovery custodian restore to a new destination and compare the chain, height and tip against the separately retained checkpoint. Enter the custodian’s control domain and public receipt in the [site evidence worksheet](site-evidence-template.json).

<a id="recovery"></a>

## Back up and restore public history

Use the authenticated operator kit and its paired wheel. GENESIS is the approved native genesis file, SEALS the directory of public certified rounds, PIN_FILE the separately retained public head with chain ID, height and tip, ARCHIVE_ROOT the chosen public backup location, and RESTORE_PARENT a writable recovery workspace. Native public seal archives and the witnessed JSONL ledger format have distinct verifiers. Confirm this site uses the native seal profile.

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

Confirm the recovered chain ID, certified height, tip and state root against the retained checkpoint and independent observer. Copy the public backup off-site, then restore it on another authorized system into a new destination; record actual RPO (maximum evidence lost), RTO (elapsed recovery time) and operator cost. A hard link or snapshot on the same disk shares its loss risk. Never restore a signer from the public backup. Keep private recovery material with its enrolled custodian.

<a id="incident"></a>

## Contain, recover and upgrade

1. Preserve the signed inputs, last independently accepted head, observation time, precise command and open financial obligations. Hash the public incident evidence. Send restricted details through enrolled channels.
2. If the observer reports conflicting certified successors, stop admission and quarantine the conflicting proofs. If signer continuity is uncertain, fence that signer before starting any replacement. Notify the incident lead and independent witnesses.
3. Rebuild a keyless observer from off-site public evidence, compare its retained head, then verify the open obligations and exactly-once outcomes. Require an independent custodian’s confirmation and an authorized decision to resume.
4. For an upgrade, verify and stage the separately signed new source in a separate root. Back up the public history, rehearse rollback of software and compatibility with finalized state, and retain a recovery point. Restore software only when it understands current certified state. Where a governed transition has activated, recover forward under its rules. Never rewind a signer or an epoch transition. [Governed recovery](../NATIVE-PROTOCOL-CONTINUITY.md) · [Validator replacement](../VALIDATOR-REPLACEMENT.md)
