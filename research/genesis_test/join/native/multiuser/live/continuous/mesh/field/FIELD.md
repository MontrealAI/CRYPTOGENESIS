# SOVEREIGN Ω NODE ∞ · Private TEST field candidate 1

**Field acceptance pending.** This unsigned Linux x86-64 kit adds an opt-in private-network transport to the original signer-free mesh1 reader. It cannot commission a chain, produce a certificate or replace a validator. START.md describes the historical reader. This guide applies to field.sh only. No #202 service, failed Ubuntu volume or signing profile belongs here.

**Essai privé seulement.** Aucun lancement public. Les historiques de 13 et 96 blocs servent de témoins distincts. Ils ne permettent pas de créer de nouveaux paiements. Garder les journaux de signature et les portefeuilles hors du nœud. En cas de doute, suspendre les écritures et préserver les preuves.

## Check the download

Compare the ZIP SHA-256 with the independent #188 handoff before extracting into a new private directory. Use Node 24.24.0 and Python 3.12.16 on PATH, Linux flock, OpenSSL 3.5.10, Python wasmtime 51.0.0, aiohttp 3.14.5 and playwright 1.62.0. The JS tree is included. The Python and system runtimes are external. Record the downloaded ZIP hash, OS, installed versions, administrator, storage, power and network domains privately.

~~~sh
sha256sum -c SHA256SUMS --quiet
sha256sum -c FIELD.sha256 --quiet
sh field.sh test
sh node.sh h96 audit
~~~

The last command checks 385 public objects. The tests include an expected native rejection of a misplaced receipt. Neither command proves independent operation.

## Provision only after the #184 assignments

1. Obtain the existing TEST network's independent browser verifier digest and the SHA-256 of its exact join-trust-1 file through the approved channel. The web app and NODE use the same trust file and join-routes-1 signature. Use the #200 routes/directory.py format. Include at least two separately administered HTTPS bootstrap origins. The replacement gateway must point at surviving native ingress with its own fresh checkpoints. List the mirror before the gateway under proofs. Include the gateway there for detached renewals. Avoid self-referential routing. No authority key belongs on a serving machine.
2. On each approved private-network host reserve a dedicated OS account, an empty persistent directory with mode 0700 and an absolute transport identity path outside it. Run `sh field.sh identity "$IDENTITY"` once. It emits the public libp2p ID, refuses replacement and has no validator role. Pin the peer IDs and IPs across operators. No new listener is enabled by unpacking the kit. No router, residential or paid service changes.
3. Administrators distribute a private topology file bound to the trust digest. Set binding to that digest, protocol to /sovereign/test/raw/1.0.0, allowed to a list of approved RFC1918 host addresses, listen to one exact /ip4/IP/tcp/PORT on this host, routes to a list of peer addresses of the form /ip4/IP/tcp/PORT/p2p/ID. Include the mirror address via a circuit as /ip4/RELAY_IP/tcp/PORT/p2p/RELAY_ID/p2p-circuit/p2p/MIRROR_ID. On that mirror set via to the relay's address ending at RELAY_ID to request a reservation. A relay uses an empty routes list and no via. A pull-only sync uses no listen or via. Keep topology and transport keys private. Route changes for private peers need an operator update and restart. Participants never enter peer addresses.
4. Use the following commands on the appropriate separate machines. Supply absolute paths. Keep the manifest, host approval and independent latest certified root off the archive disk as well. Bind only existing approved HTTPS edges to the indicated local ports. The gateway needs its own approved upstream HTTPS origin, separate from the edge fronting it. The original single-host spool cannot supply independent quorum.

~~~sh
sh field.sh relay "$STATE" "$TRUST" "$PIN" "$PEERS" "$IDENTITY"
sh field.sh mirror "$STATE" "$TRUST" "$PIN" "$PEERS" "$IDENTITY" "$EDGE_PORT"
sh field.sh gateway "$TRUST" "$PIN" "$NATIVE_ORIGIN" "$GATEWAY_PORT"
~~~

The mirror exposes only GET /ipfs/<raw CID> to its loopback edge. The gateway forwards the pinned room's feed, checked raw objects and a single grant or signed transfer per request. It refuses Jobs and governance, forwards no signing keys, and never automatically repeats a POST. Keep native admission policy restricted independently. Only the browser's verified current history and authenticated roster determine finality. A healthy upstream response alone is insufficient.

Run mirror under the approved supervisor with standard output retained privately. The mirror checks the signed directory, polls for extensions and wakes on head hints. A missing or expired route pauses synchronization. The signed route is retained before fetching objects so a first interrupted sync can resume after a restart. Already verified historical proofs remain available. The 512-height, 128 MiB and 1 MiB object bounds are private trial limits. On a damaged read stop sharing. SIGTERM or Ctrl+C requests a stop. Keep the whole field store, including route.json and field.json. After stopping, run `sh field.sh check "$STATE" "$TRUST" "$PIN" "$PEERS"` on an independent copy and compare its root with the latest independently authenticated root. Check is historical. A whole-disk rollback cannot be detected from that disk alone.

## What counts as a field pass

Record every stage in UTC, the build hash and the chain pin. Keep credentials and addresses private. Preserve failures. Stop if any necessary signer's custody or journal history is uncertain.

- Establish the same chain and surviving authorized quorum. Verify each retained object before isolating the primary. Stop the original bootstrap, gateway and proof source before opening a fresh invitation on a physical cellular iPhone and independently networked desktop. Verify the old receipt from the mirror. Get TEST, send, verify. Repeat with fresh participants after witnessed physical power-off of the original machine. Do not power off the only signer.
- Correlate the old receipt CID with mirror served logs and browser requests. Match direct and circuit received events to corresponding peer served events, byte counts and UTC times. Block the direct route for a separate approved relay test. An HTTPS read, directory entry, listener stop or browser viewport emulation cannot attest to a circuit or physical failure. Distinguish NODE paths from the browser's own selected WebRTC candidate pair. Record a relay candidate and relay logs to claim browser relay use.
- For the quorum pause, record the original pending transaction ID, certified tip and wallet nonce before loss. Confirm Paused and no new certified debit. Recover only by authorized signer procedure. Reconcile the exact original ID and preserve both the pre- and post-recovery proofs. After stopping the mirror, run the command below with the old verified receipt's transaction ID, the original pending ID and independently confirmed final root. The auditor checks one ordinary transfer in its block, both native receipts, sender and recipient deltas, nonce and fee. An archive alone cannot establish outage chronology.

~~~sh
sh field.sh reconcile "$STATE" "$TRUST" "$PIN" "$FINAL_ROOT" "$OLD_TX" "$PENDING_TX"
~~~

This package is separate from the website and native validator controller. No automatic public opening, service installation, DNS, certificate issuance, remote host operation or signing is included. Report accepted evidence in #188 and resource gaps in #184.
