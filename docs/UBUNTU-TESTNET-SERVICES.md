# Operate a valueless native testnet on Ubuntu

[Français](UBUNTU-TESTNET-SERVICES-FR.md) · [Deployment profiles](START-HERE-EN.md#deploy)

The operator package stages one enrolled validator on a Linux systemd host and a separately enrolled, keyless mTLS observer. An hourly timer verifies and saves public certificates through an independently retained checkpoint. The workstation operator controls activation. Multiple validators on one workstation share its power, storage, administrator and failure domain.

## Prepare the host and public inputs

Use the separately authenticated operator kit and pure-Python release wheel. Verify the signed manifest, release tag and source revision using the [operator verification instructions](../deploy/OPERATOR-START-HERE.md#english). Run the installer from the kit root. Keep the release commit, wheel SHA-256, chain ID, topology SHA-256 and CA PEM SHA-256 on a separate trusted channel. Each validator and observer needs its own valid mTLS certificate. The genesis ceremony supplies signed possession records. [Native deployment preflight](CONTINUUM-NATIVE-DEPLOYMENT.md)

Provide a root-controlled Python 3.12 or newer with pip, systemd system and timer support, OpenSSL with the project's ML-DSA and SLH-DSA suites, and libsodium. A stock Ubuntu release may ship an earlier OpenSSL. Check the actual provider on the target. Where genesis enables optional Compute, install the exact source release's compatible dependency lock in that Python environment and run its provider tests. Ordinary validation needs CPU, disk, memory and network. GPU-intensive work belongs in a separate resource group.

Set the following shell variables to the administrator's actual paths and independently verified values. `INPUT` contains the public files named below. `PYTHON` points to the qualified root-controlled interpreter or virtual environment. `ROLE` is the enrolled identity, `LISTEN` the authorized numeric bind address. The wheel digest and release commit come from authenticated provenance.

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

A nonprivileged dry staging run uses the same command without `sudo`, adding `--root "$STAGE"` for an existing empty directory. Identical reruns verify and reuse the installed material. Differing public inputs, runtime bytes or service definitions stop the installation before any conflicting file is replaced. An interrupted first installation can resume from matching files. The command verifies signed genesis consents and transport enrollment, writes public files and leaves service activation to the operator.

For a new installation with a release that supports supervisor notifications, add `--watchdog-seconds` with an interval measured against the slowest qualified poll on that hardware. The service reports readiness after its first completed operator poll. A stalled poll stops watchdog notifications, allowing systemd to restart the same local role with its existing signer store. The startup timeout is twice the watchdog interval with a three-minute floor. Five starts within six watchdog intervals plus one minute stop the restart cycle for operator inspection. Keep independent checkpoint monitoring active. Local watchdog receipts establish loop health and the observer establishes certified progress.

## Enroll custody and start

```sh
sudo systemd-sysusers "/etc/sysusers.d/sovereign-testnet-$ROLE.conf" /etc/sysusers.d/sovereign-testnet-observer.conf
sudo systemd-tmpfiles --create "/etc/tmpfiles.d/sovereign-testnet-$ROLE.conf"
sudo systemctl daemon-reload
sudo systemd-analyze verify "cryptogenesis-native-peer@$ROLE.service" \
  "sovereign-testnet-watch@$ROLE.service" "sovereign-testnet-backup@$ROLE.service" "sovereign-testnet-backup@$ROLE.timer"
```

Install the already-enrolled validator wallet and mTLS private key using the site's controlled key transport into `/var/lib/cryptogenesis-native/$ROLE/wallet-1.json` and `peer-key.pem`, owned by `cryptogenesis-$ROLE`, mode 0600, within its 0700 directory. Use exclusive creation for initial custody. An existing signer directory requires its original wallets, current signing journal and validated round state. A fresh identity sharing a former validator's key can sign conflicting history. The staging program reads public files only. It neither provisions nor replaces private keys.

Install the observer's separately enrolled certificate and TLS key as `/etc/sovereign-testnet/observer/$ROLE.pem` and `$ROLE.key`. Grant only `sovereign-watch` access to the private key. Place the independently retained public JSON checkpoint at `/etc/sovereign-testnet/checkpoints/$ROLE.json` under administrator control. It must contain `chain_id`, `height` and `tip` (or `block_id`). A new empty mirror can start at the trusted genesis checkpoint. For a later checkpoint, seed the mirror's `seals/` with the complete independently verified public prefix in files `00000001.json` onward. Set those public seal files to 0644, and their directory to 0755, so the separate backup identity can read them. Approve checkpoint updates separately. The backup timer consumes this separate pin, and never promotes its own observation to a trust anchor.

Allow only the enrolled peer/observer source addresses to the topology's TCP port. For UFW, a reviewed per-source rule is `sudo ufw allow proto tcp from "$ENROLLED_SOURCE" to "$LISTEN" port "$PEER_PORT"`. Verify `sudo ufw status numbered` and preserve the authorized management route before changing a live firewall. Keep local intake sockets, signer stores, administrative controls and diagnostic files private. Synchronize the system clock. Allocate disk for signed history, retained checkpoints and a separate backup medium. The backup hard-links shared, immutable prefix files on one filesystem. Monitor bytes and inodes. Capacity depends on signed work and retention.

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

The monitor records its UTC poll time, independently verified height and tip, sources of a successor, and absent or rejected proofs. A silent idle chain can have a recent healthy poll. Compare the receipt to a current independent checkpoint and check upstream reachability if accepted work stops advancing. Conflicting valid successors preserve both proofs and a quarantine record. Escalate that incident before resuming. The backup runs under a dynamic system identity without signer-directory access. Journal files rotate in a dedicated namespace with a 256 MiB budget, 16 MiB per file and a 14-day retention limit. These are initial operational settings. Adjust them under the workstation administrator's retention policy.

Research processes can be launched under `sudo systemd-run --slice=sovereign-research.slice --uid="$RESEARCH_USER" -- "$RESEARCH_PROGRAM"` with administrator-approved paths, identities, CPU/memory/GPU limits and data. The installed validator has higher contention weights and a 128-task limit. Apply a measured memory ceiling to research through its systemd slice and reserve capacity for consensus. [Public admission and TLS proxy](SOVEREIGN-RELEASE-OPERATIONS.md)

## Verify a backup and recover

The backup unit writes to its systemd-managed directory `/var/lib/private/sovereign-testnet-backup-$ROLE`. The public path `/var/lib/sovereign-testnet-backup-$ROLE` is an administrator-facing symlink. For a manual invocation, supply a real, operator-owned archive directory. The writer rejects symlink destinations. Confirm `Result=success` and `ExecMainStatus=0` with `systemctl show "sovereign-testnet-backup@$ROLE.service" -p Result -p ExecMainStatus` after the first scheduled run. Verify its snapshot against the independent checkpoint before copying it off the host.

Copy the published-only archive directory and separately authenticated checkpoints to offline or separately administered storage on the site's schedule. Replicas and hard links sharing one disk have the same disk-loss exposure. Keep the validator's separate encrypted custody backup, quorum recovery procedures and latest signed-height continuity under its operator's control. A public archive restores a keyless observer.

```sh
: "${RESTORE_PARENT:?}" "${ARCHIVE_ROOT:?}" "${PIN_FILE:?}"
test -d "$RESTORE_PARENT" && test ! -e "$RESTORE_PARENT/observer"
"$PYTHON" -IB qualification/testnet_history_ops.py health \
  --genesis "$INPUT/genesis.json" --seals "$PUBLIC_SEALS" --pin "$PIN_FILE"
"$PYTHON" -IB qualification/testnet_history_ops.py recover \
  --archive-root "$ARCHIVE_ROOT" --pin "$PIN_FILE" --observer "$RESTORE_PARENT/observer"
```

Run these commands from the authenticated kit using an environment containing its paired, verified wheel and reviewed optional dependencies. For a manual backup use `backup --genesis "$INPUT/genesis.json" --seals "$PUBLIC_SEALS" --pin "$PIN_FILE" --archive-root "$ARCHIVE_ROOT"`. The archive refuses a lower or conflicting checkpoint, verifies every certified round and restored terminal state, and publishes the completed snapshot atomically. A recovery destination must be new.

After the first backup completes, collect a point-in-time readiness receipt using the independently retained checkpoint and the real backup directory. Choose `MAX_POLL_AGE_SECONDS` to match the site's observer freshness objective and expected history verification time. Run with read access to the backup archive.

```sh
: "${MAX_POLL_AGE_SECONDS:?}"
"$PYTHON" -IB qualification/testnet_history_ops.py readiness \
  --role "$ROLE" --directory "/var/lib/sovereign-history-input/$ROLE" \
  --genesis "$INPUT/genesis.json" --archive-root "$ARCHIVE_ROOT" --pin "$PIN_FILE" \
  --max-poll-age "$MAX_POLL_AGE_SECONDS"
```

The check requires synchronized UTC, active validator and observer services, and an active backup timer. It verifies a fresh observer poll by replaying public certificates through its reported tip and confirming the independent checkpoint in that history. It also replays the retained backup to the same checkpoint. A quarantine marker or a missing, stale, or inconsistent input blocks the receipt. This is evidence about the local site at the time of inspection. Record independent peer reachability, workload progress, recovery drills and sustained operation separately.

For local maintenance stop the timer, observer and validator in order. For persistent emergency shutdown use `sudo systemctl disable --now "sovereign-testnet-backup@$ROLE.timer" "sovereign-testnet-watch@$ROLE.service" "cryptogenesis-native-peer@$ROLE.service"` and stop any backup currently running. Approve a new signed source, stage it into a separate directory, replay the retained public backup and compare independently retained pins before a planned upgrade. Fence the old signer before any replacement. Never restore an old signing journal under an active validator key. Re-enrollment, key rotation and a governed replacement use the native protocol. [Custody and migration](CONTINUUM-NATIVE-DEPLOYMENT.md)

The operator package supports a locally controlled valueless rehearsal. Workstation commissioning requires authorized host access, the particular Ubuntu runtime, storage, firewall, independent checkpoints and custody. Record the real host and operator checks before describing an installed site as qualified.
