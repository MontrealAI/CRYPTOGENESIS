# SOVEREIGN Ω NODE v3.3.3 ∞

Unsigned Linux x86-64 TEST observer. No value, no SOV conversion, no rewards and no admission by installing. Wallet and faucet remain in their own lane. The independent pilot is pending. No production or founding action.

Open **RUN-EN.html** or **RUN-FR.html** locally. Separate enrollment guides are **VALIDATE-EN.html** and **VALIDATE-FR.html**. Verify the downloaded ZIP digest from #188 before extraction. In a fresh private folder as an ordinary user with CPython 3.12, OpenSSL 3.5+, libsodium and venv, run the following commands.

```bash
umask 077
bash node install
bash node setup
bash node start
bash node status
bash node stop
```

The installer is offline. Open the printed file URL on the same host. The browser reads a timestamped snapshot and never provisions, starts or commands a server. Status reports the last certified roster and a timestamp. A muted or silent peer does not establish a global outage. Recheck after refresh. The local CLI uses an operator-owned directory, no HTTP listener. For persistence beyond logout or reboot, supervise `bash node follow` in a private user service with the same OMEGA_HOME. The supplied start command detaches from the browser and terminal only. Do not run two writers.

## Inputs and continuity

The wallet-compatible source layout uses profile.json, 1.json through N.json, head.json and the corresponding seal-N.json files on a private read-only volume. Keep full history, publish head last. Supply the witness profile pin and SHA-256 of canonical first and current signed checkpoints independently. Local TEST enforces the fixed four-seat replacement profile. setup defaults to the bundled history at issuance. It cannot become a live feed. New feeds require fresh witnesses. A new height is accepted only after verifying its complete native round, pre-state authority, ledger execution and witnessed state. Same-height renewal cannot change the block or state root. Missing, conflicting or stale updates do not advance durable state.

For the authorized observer transport, use a private topology and observer credential as described in RUN-EN.html. Each new height requires the exact approved seal from at least one enrolled peer. A different seal, even a different quorum for the same block, stops the update for reconciliation. Checkpoints are polled every five seconds plus work time. Matching idle seals are probed at most once per five minutes. Last observation time is shown separately. The relay command writes verified public evidence into a new private handoff folder. Native bidirectional relay and signing require the separately commissioned native service. This adapter never enrolls or binds a listening peer. Do not deploy the fixture topology.

### Revision 2 · retaining a peer requirement

To require matching peer evidence from block one, include `--peer "$TRANSPORT" "$TOPOLOGY_SHA"` on setup or native journal upgrade. For existing unbound v2 data, stop first and run `bash node sync --peer "$TRANSPORT" "$TOPOLOGY_SHA"`. Binding starts only after successful verification at the retained tip or new heights. Earlier witness-only history stays witness-only. Confirm `peer_required` is true, create a fresh backup and retain the new FLOOR. Previous versions did not record this choice. Do not resume a bound store with older software.

Use the same option on start, follow, sync, restore, relay and possession. The backup contains the approved topology digest only. Keep transport credentials separate. A topology change needs separate approval and a reviewed migration. No automatic rotation or fallback. Relay and possession require the current witness head to match the retained one. Sync first if it moved. Setup, upgrade and restore verify in a private sibling folder before renaming. On failure keep the original intact and retry the same unused destination.

The panel uses local files only. Its clock can flag expiry or an active reading older than 45 seconds. Without scripts, check the printed time. Reload for updates. Use `bash node status` for writer presence. It exits nonzero on absent heartbeat, unavailability, refusal or expiry. Sync progress is provisional. Height and roster refer to the last committed checkpoint. The timeline shows up to four transactions per block. Use the exact receipt command for any other transaction. Historical inclusion is independent of current connectivity.

To exercise outbound peer checks separately, run `env/bin/python -B test_transport.py` from the installed kit. The test uses temporary loopback TLS and the archive clock for historical checkpoint checks. It does not connect to external peers or enroll anyone.

Save the current FLOOR and backup digest independently. Cold restart replays all retained blocks. Restore compares the external recovery pin before resuming. A checksum alone cannot detect rollback of both local storage and its pins. The backup limit is 256 MiB. Monitor disk use and stop before the limit. A stale source must be renewed under the original policy. Never delete a journal or reset to genesis as a repair.

## Native observer upgrade with a pending transfer

An existing stopped native finality_observer journal (certificates.sqlite3, SQLite user_version 0) can be migrated into this version 2 observer store on a matching authenticated snapshot. The original payment is still held by the native admission queue. The observer tracks its exact ID and never resubmits. Supply externally checked pins, an existing signed TEST transfer, its canonical transaction ID and an unused private home. The old directory is opened read-only. Never pass validator or faucet state.

Pour migrer un journal d’observation natif arrêté, utilisez la même hauteur attestée, les empreintes indépendantes et un nouveau répertoire. Le paiement signé reste dans la file native. Le nœud suit son identifiant sans le renvoyer. Ne fournissez jamais le journal d’un signataire.

```bash
export OMEGA_HOME="$HOME/.omega-upgraded"
bash node upgrade "$OLD_OBSERVER" "$JOURNAL_SHA" "$PENDING_ENVELOPE" "$TX" \
  --source "$FEED" --profile "$PROFILE_PIN" --first "$FIRST_SHA" --head "$HEAD_SHA"
bash node start
bash node status
# After inclusion, save the canonical proof to a new private path
bash node receipt "$TX" "$HOME/verified-receipt.json"
```

For compatible observer updates, use a new installation and restore a cold backup to an empty directory. Unknown versions fail closed. This exercise upgrades the observer software and journal format, leaving the pinned ledger and consensus unchanged. The TEST history contains no funded Jobs. No continuity claim is made for obligations absent from that history.

## Reproducibility and provenance

Built on merged #196 e555d866a85fbebf918fcf0761ec62bbf0dba388. The unmodified unsigned TEST wheel is from f1451c5747db481977bc0b1bf2aac89130108ad7, [artifact 16789633410](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49353825547/artifacts/16789633410). The wheel and Wasmtime 51.0.0 SHA-256 values are enforced in pack.py. Use the two wheels from the received package to rebuild offline. Use an independent source checkout and compare the output with #188.

```bash
sha256sum -c evidence.sha256
python3 -IB pack.py "$WHEELS" "$NEW_OUTPUT_ZIP"
# In the extracted, installed package
bash smoke.sh
```

The six-block evidence ZIP contains only allowlisted public proof material. Its events.json consists of local observations, not independently witnessed outage or custody evidence. Verify the ZIP digest before extraction and check SHA256SUMS inside it. Run `bash node verify` against the identical bundled sample. The native round verification and full archive replay must agree with all three canonical receipts and the terminal state. To repeat with new ephemeral TEST keys on approved isolated loopback, run `env/bin/python -B exercise.py "$NEW_PRIVATE_DIRECTORY"`. Never publish this working directory. Only pack.py --proof exports the allowlisted files. New runs intentionally have different identities, pins and timing. Use `env/bin/python -B test_registration.py` for a separate local disposable possession check.

For browser receipt testing use the separate #197 checkout at 3d49d794b4e1c2559652bfdaeede2ff63ab0ae67 and its app.js SHA-256 04fb3d2b615cb67fbf8512e9d38df819ef121f87595388227facc5873937af70. From an isolated development interpreter with Playwright, h11 and the exact installed runtime packages, run `python -B browser.py "$COMMUNITY" sample "$JS" "$CHROMIUM"`. This uses historical browser time, temporary loopback HTTPS and a read-only worker. No wallet or faucet code ships in the observer. The [pilot procedure](https://github.com/MontrealAI/CRYPTOGENESIS/blob/3d49d794b4e1c2559652bfdaeede2ff63ab0ae67/research/genesis_test/community/PILOT.md) defines the private operational evidence still required.
