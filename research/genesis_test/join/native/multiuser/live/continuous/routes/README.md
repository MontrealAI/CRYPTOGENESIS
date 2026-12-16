# SOVEREIGN Ω ∞ · Join TESTnet / Rejoindre le réseau TEST

**Private, valueless TEST · Essai privé sans valeur monétaire.** The public room stays read-only. This kit cannot start a validator or move real SOV. It preserves existing receipt URLs. Run the website in a new, dedicated origin. Never replace an existing room, client, wallet database or history with these files.

## Open a receipt in the Website package

On an isolated Linux machine with Python 3.12, aiohttp 3.14.5 and cryptography 50.0.0 installed, extract the Website ZIP. From its directory run the following commands. All three listeners bind only to 127.0.0.1. Stop with Ctrl+C.

~~~sh
sha256sum -c SHA256SUMS
python3 preview.py
~~~

The local preview opens the last of three payments. Select FR or EN to switch languages. The terminal prints individual links for blocks 3, 5 and 7. A new preview creates a temporary route authority only, with a six-hour route list. It never creates a ledger. These are local viewing links for this process. The live view will pause because no signers or live feed are attached. Never share these localhost links as a public network.

**En français.** Dans le dossier Website décompressé, lancez les deux commandes ci-dessus. Le navigateur rejoue les preuves sans portefeuille. Choisissez FR. Les trois reçus proviennent du même historique. Les liens locaux ne fonctionnent que pendant cette séance. Pour arrêter la consultation, appuyez sur Ctrl+C. Aucun validateur ni service public ne démarre.

## Roles and boundaries

| Role | Capability | Limits |
|---|---|---|
| Browser | Watch, verify and, in a commissioned private trial, get TEST and pay | WebRTC proof sharing starts unchecked. Peers may see network addresses. Hiding the tab closes sharing. |
| Gateway | Expose the public projection and one admission slot | No voter mount. A successful POST only queues or recognizes the original ID. |
| Proof mirror | Pull, verify, retain and serve raw CIDs | No write path to the ledger. No session, profile backup or validator authority. |
| Directory and signaling | Serve offline-signed routes and coordinate optional peer connections | No vote, witness, receipt authority or wallet key. |
| Validator | Run the separately pinned native TEST service, verify and vote automatically after admission | Out of package. Only the existing controller has custody. Never clone a profile or start a second writer. |

Only a native certificate under the roster authorized at that height plus successful history and settlement verification can produce Finalized. The wallet checks freshness before admission. The watcher shows Ready · waiting for transactions on a quiet, verified chain. Below quorum, preserve the original ID and use Check again. If delivery was ambiguous, the wallet synchronizes under its lock before offering the original signed transfer with its original unused nonce. An acknowledged payment uses lookup. Never sign a substitute just because a tab slept. Stop writes on disagreement. Only resume a clean, authenticated controller handoff.

## Configure an isolated trial

Use a new dedicated HTTPS website origin. Serve **only client/** as the static web root with application/wasm for Wasm, no redirects on data endpoints and no shared caching of routes or feeds. Place trust.json at the web root separately. No active trust descriptor or public endpoint is included. The website can operate separately from every API node. Keep the canonical page origin constant. The session digest commits to it, the first certified root, chain and witness policy. Changing this origin changes the session identity.

1. Authenticate the original pins and first certified history by independent native replay. Take a separate 32-byte Ed25519 route public key and at least two separately operated discovery origins. In the Gateway-Node folder, call directory.trust(pins, origin, bootstrap, public, minimum=1, ice=()) and write the returned bytes to trust.json without reformatting. Optional STUN entries must be operator-approved. Keep route signing material offline, separate from voters. No website needs the private key.
2. Distribute the **exact link and client hashes through a separately trusted channel**. Use `https://<site>/?net=<SHA256 of trust.json>` and optionally append `&fr` or `&en`. A clean profile requires the externally supplied digest. Browser code checks the file before route discovery. The link protects against data substitution while the verifier is trusted. A compromised origin can also replace JavaScript. A bare URL cannot independently authenticate the executing code. No independent first-load code trust or public invitation is claimed.
3. Prepare a private JSON object with three arrays named gateways, proofs and signals. Each contains distinct canonical HTTPS origins with no path. Supply surviving routes from separate failure domains. Signals may be empty. Compute the room as SHA-256 of canonical session JSON with sorted keys and compact separators. Use native-verified height and history CID, never an unverified head. Run the offline command below and replicate identical bytes to /routes.json on each bootstrap origin. The authority may move transports. It cannot finalize anything.
4. Increase VERSION on every change and renewal. The tool defaults to one hour. Renew well before expiry and test from a clean browser. The browser refreshes on demand after 30 seconds, checks signatures, time, room, chain, root ancestry and version conflicts, and retains the high-water mark under a browser lock. A brand-new device cannot detect suppression of a still-valid newer version if all reachable sources withhold it. Keep overlapping lifetimes short. The initial bootstrap set and key are pinned. Retiring all pinned origins or rotating that key requires a new authenticated invitation. Ordinary gateway and proof changes do not.
5. If a route disappears, do not lower quorum or roll back history. Serve only intact objects. Retain old versions for audit outside the live route. A signer outage closes writes. A reader can still verify a saved receipt through surviving providers while a valid directory is available.

~~~sh
python3 directory.py trust.json OFFLINE_TEST_ROUTE_KEY origins.json VERSION HEIGHT ROOT_CID > routes.json
~~~

## Gateway-Node package

Check SHA256SUMS first. Python 3.12 and aiohttp 3.14.5 suffice for the listener. The offline utility additionally uses cryptography 50.0.0. Select each role explicitly. These examples use independent processes. The origin is the canonical website origin, ROOM its verified session digest. Use one dedicated account per role. Restrict each process to the named public directory. Do not place signing files, logs, secrets or operator directories under the site.

~~~sh
python3 node.py "$ORIGIN" "$ROOM" 8771 --gateway "$PUBLIC_SPOOL"
python3 node.py "$ORIGIN" "$ROOM" 8772 --mirror "$ARCHIVE"
python3 node.py "$ORIGIN" "$ROOM" 8773 --directory "$SIGNED_ROUTES" --signal
~~~

The gateway reads out and may write in only. The local publisher lock requires the same filesystem as the current controller. Multiple such gateways still depend on that machine. This adapter does not move the validator quorum to new physical hosts. A separately administered proof host needs only its local archive. All listeners are loopback only. Any future TLS edge must enforce the approved origin, body and traffic limits, WebSocket support for /mesh, and a hard zero-overage policy. No port forwarding, public service activation or paid dependencies are authorized.

## Proof-Mirror package

Use Linux, Python 3.12, OpenSSL 3.5, aiohttp 3.14.5 and Wasmtime 51.0.0 importable under Python -I. Extract the core into this package's own empty working directory alongside port.py. Keep the archive outside the served site. Do not use Python optimization flags.

~~~sh
sha256sum -c SHA256SUMS
unzip -q core.zip
python3 accounting.py evidence/room7.json.xz | cmp - evidence/room7.json
python3 proof_mirror.py pull "$ARCHIVE" "$ORIGIN" "$ROOM" "$BYTE_LIMIT" --transport "$SURVIVING_HTTPS_GATEWAY"
python3 proof_mirror.py audit "$ARCHIVE" "$TRUSTED_PINS_FILE" "$VERIFIED_ROOT_CID"
python3 proof_mirror.py read "$ARCHIVE" 8780
~~~

The first three commands need no live source. Pull can use a different transport while authenticating the original room. Retry a failed pull via a different approved transport. Never copy a head alone. Audit with the original source offline and independently pinned root. It checks every prefix manifest, profile, seal, receipt and checkpoint, plus native replay. A byte cap limits object storage only. Optional offline Helia checks use Node 24, helia 7.2.1, blockstore-fs 4.0.1, datastore-fs 12.0.1 and multiformats 14.0.8.

~~~sh
node pin_history.mjs pin "$HELIA" "$ARCHIVE"
node pin_history.mjs check "$HELIA" "$VERIFIED_ROOT_CID"
~~~

## Reproduce in PR #200

Start with the parent continuous runbook and verified pinned base kit. From live/continuous include this directory, live, multiuser, native/web and the checkout root in PYTHONPATH. Use a clean private Linux environment, Chromium 158.0.8127.0 and Playwright 1.62.0. Use new paths and an absolute CHROMIUM. The drill creates a private TEST fixture only once. A real installation must use resume exclusively after commissioning.

~~~sh
set -eu
umask 077
export PYTHONPATH="$PWD:$PWD/..:$PWD/../..:$PWD/../../../web:$(git rev-parse --show-toplevel)"
D=$(mktemp -d)
python3 ../standing/assemble.py "$D/base"
python3 ../restart/prepare_bounded.py "$D/base" "$D/kit" > "$D/kit.json"
cmp "$D/kit.json" evidence/bounded.json
python3 assemble_work.py "$D/base" "$D/site"
python3 routes/build.py "$D/site/client" "$D/web" > "$D/client.json"
cmp "$D/client.json" routes/evidence/client.json
python3 -m unittest test_gateway test_replica test_proof_mirror routes.test_roles
python3 routes/peers_trial.py "$D/web"
mkdir -p "$D/trial/spool/in" "$D/trial/spool/out"
python3 ../restart/service.py commission-room "$D/kit" "$D/trial/room" "$CHROMIUM"
python3 -u routes/pause.py "$D/kit" "$D/trial" "$CHROMIUM" > "$D/log" 2>&1 &
pid=$!
until grep -q '^Renewed 1 ' "$D/log"; do kill -0 "$pid"; sleep 2; done
python3 -u routes/trial.py "$D/web" "$D/trial"
touch "$D/trial/room/STOP"
wait "$pid"
python3 ../restart/service.py verify "$D/kit" "$D/trial/room" "$CHROMIUM"
xz -2c "$D/trial/room/reader.json" > "$D/room7.json.xz"
python3 routes/accounting.py "$D/room7.json.xz"
~~~

On interruption, request an orderly STOP and inspect the authenticated checkpoint. Preserve incomplete histories without resuming an active marker. In a clean environment, extract the separate JOIN-1-96-TEST.tar.xz included in the mirror package and run `TEST_HELIA=1 python3 routes/long_mirror.py EXTRACTED_DIRECTORY`. Its SHA-256 is d9702688f872720c384622dfe90e693cb571f016dadf7eaf34b3cc3158587929. This older history uses the native payment profile with a roster change. The seven-block history activates Compute. Never splice them.

## Acceptance record and next outage

See routes/evidence for the exact builds, public projection, accounting, boot, payments, peer and mirror observations. The original payment run used payment-client.json. The later client.json changes only discovery.js for late opt-in and pinned ICE. The direct test runs two desktop Chromium contexts with loopback ICE explicitly allowed, a local STUN responder and a temporary TLS certificate pinned to that test browser. A fresh worker replays the block 3 proof from WebRTC with the 11 required provider objects removed, then through HTTPS with the peer closed. No TURN or public NAT result. The peer trial uses the same signed history at a distinct private reader origin.

**Gateway outage** was exercised on one machine. The combined A listener was stopped before new contexts. B supplied the old receipt. A signed version moved requests to C. All shared a public spool, machine and administration. The site stayed available. **Physical host outage** remains open. No physical phone, independent network, independent human or unattended deployment was tested.

Before enabling any public capability, record a C$0 operating decision in #184. Require separate administrative, storage, power and network domains. Inventory every raw CID and prove recovery with the primary isolated. Retain a certified quorum outside the host scheduled for removal. Stop the original discovery, gateway and proof service before opening a clean physical iPhone over cellular. Repeat uncoached on another desktop network. Verify the earlier receipt, Get TEST, Send and Verify, record actual selected paths, and reconcile the ID, nonce, recipient and fee on the same chain. Demonstrate direct and fallback independently. Repeat after powering off the entire original host and report separately in #188. Stop at the first unsupported capability. Keep the single-host demo separate.

**Ouverture publique suspendue.** Les essais sur un seul ordinateur ne démontrent ni l’indépendance des opérateurs ni la survie à la perte de la machine. Vérifier séparément Safari sur iPhone en réseau cellulaire, un ordinateur sur un autre réseau, la conservation hors site et le quorum indépendant. Ne jamais utiliser de SOV réels.
