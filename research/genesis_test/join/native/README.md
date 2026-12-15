# SOVEREIGN Ω 3.3.3 · Browser TEST

**Local engineering evidence only. Field qualification is open.** The former reduced protocol remains at `0ca8c2b8edf6e14e375c97d109b375a14a83b34f`. Do not issue an invitation for either lab. This is a separate experiment with no dependency on launch, hybrid TEST, production enrollment or release.

**Résultats locaux seulement. Qualification sur le terrain en attente.** Le prototype réduit est archivé. Aucune invitation pour ces laboratoires. Essai indépendant du lancement. Les fonds TEST sont sans valeur.

## Interrupted payment / Paiement interrompu

**Valueless TEST. Local evidence only.** The current measurements and exact hashes are in [interruption.json](interruption.json). The parent commit 6b2441f796f370d529c8b424cb5ccaf589a2df4e and [qualification.json](qualification.json) preserve the earlier results and failures. Its app CID does not identify this build. Authenticate every new session separately. No participant invitation or network address is part of this record.

**Retour après interruption.** Un seul paiement est enregistré par invitation et par profil. Le navigateur conserve localement la transaction publique déjà signée, sans clé privée. À la réouverture, il recherche le reçu avant de retransmettre exactement la même transaction si nécessaire. Sans cette copie, il peut rechercher la preuve publique à partir d’un lien conservé. Ne renvoyez jamais un paiement à l’aveugle. La perte des clés de validation impose un arrêt si aucun remplacement autorisé n’est possible.

The browser stores one public transfer envelope per authenticated invitation before network submission. A strict IndexedDB transaction refuses an existing slot and a read-back confirms the exact bytes. No signing key, backup, peer address or signing journal is in this record. Return through the same invitation in the same profile. Look up the original ID first. Only retry locally retained canonical bytes after rechecking their transaction ID, transfer type and chain. A native-verified receipt replaces the envelope with its ID and CID. Even an old pending link can then reopen the receipt with no live lookup. A fresh profile cannot discover an unknown prior payment from a generic invitation. It needs the saved payment or receipt link. This is a single-payment trial per profile and invitation. A retained signed envelope authorizes that original submission, so protect local profile access.

The termination regression admits a signed wallet transfer at two voters, confirms Pending and kills only that test wallet browser process. A fresh process opens the original invitation from the same temporary profile. It must recover and retry the identical ID before a third voter reconnects. After finality, open the saved pending link and then the original invitation in a further process. Verify the same settlement with no submission. The offline auditor checks the entire account map before and after, including the sender nonce and fee collector. Receipt digests are SHA-256 over the canonical settlement packet and native certificate.

The signer test closes all browser roles, then restores the original validator profile at its original local origin with its journal still present. A new worker must be idle. Its fresh enrollment must differ from the former public identity. Binding that new identity to the old commission must fail, stop the worker and leave transport unopened. This is a safe halt. No restored signing authority, full-network restart or live successor is claimed.

### Crash record / Registre des arrêts

Both original Playwright failures were operator target crashes while checking progress. One occurred in grant waiting, the other after a wallet reload. Original private log hashes are preserved. Neither trace identifies a kernel kill, a runtime exception, a specific engine or an exact root cause. The instrumented overlap used the parent app with two local broker pairs on distinct ports. The jobs reached 99 processes and 5,324,873,728 bytes of combined proportional set size. Available memory fell from 7,427,469,312 to 2,058,940,416 bytes. The diagnostic stopped both at its 20% host reserve. No new kernel OOM event or target crash was observed before that stop. The earlier crashes remain unresolved. Memory pressure is plausible. This measurement cannot distinguish the original failures conclusively.

The Python harness records aggregate process counts, CPU, threads, RSS, PSS, major faults, free shared memory, available RAM, kernel OOM event deltas and browser crash, disconnect and script-error events. PSS covers a complete local harness process tree. It is neither per-device memory nor a phone estimate. A nonblocking Linux file lock now prevents accidental simultaneous field_test.py fixtures. The intentionally overlapping diagnostic reserves the slot for both children and watches host memory. This safeguard is local to the lab. Never use its infrastructure in a field run.

Two development runs on an intermediate app settled the payment but an old pending link briefly showed a missing-wallet warning. The harness treated the warning as terminal. The current client also checks the saved receipt CID before contacting live peers and clears interim text after successful verification. Recheck exact bytes on each run.

For the additional Linux diagnostics use Python psutil and unique output directories. Run sequentially. Keep all fixture logs private. The optional overlap mode is a stress diagnostic for a dedicated lab machine only.

```sh
python3 -B test_lab_lock.py
python3 -B diagnose.py run-kill --terminate-wallet
python3 -B receipt_test.py run-kill/one
python3 -B recovery_test.py run-kill/one/browser.json
python3 -B diagnose.py run-direct --direct
python3 -B peer_test.py run-direct/one
```

### Local measurements for the interruption build

| Linux fixture | Chromium process killed, WebSocket | WebKit wallet, direct then reload with fallback |
| --- | ---: | ---: |
| First screen script from launch | 745 ms | 937 ms |
| App bytes on first cold load | 19,357,863 | 19,357,863 |
| Initial history verified from app navigation | 4,433 ms | 5,610 ms |
| Funded from app navigation | 11,783 ms | 15,102 ms |
| Intent to verified result including deliberate interruption | 21,168 ms | 15,769 ms |
| History IPFS payload through recovery | 3,631,281 B | 2,390,819 B |
| Wallet WebSocket data in / out | 7,170 / 209,359 B | 5,982 / 153,213 B |
| Additional signaling sampled in / out | 0 / 0 B | 6,933 / 5,326 B |
| Direct public bytes received / intent bytes sent | 0 / 0 B | 1,240,462 / 110,864 B |
| Peak harness process tree PSS | 3,319,289,856 B | 3,783,789,568 B |

These are different failure tests with separate disposable genesis blocks. Each payment stayed on its own chain. In the killed process case, reopening through the launcher required another 19,357,863 app bytes. In the WebKit case, the reload reused the verified local app. Timings include different client and interruption costs. They cannot establish a transport speedup. Bytes cover application payloads and exclude transport overhead. The selected ICE measurements for isolated replay are separate from the wallet run. WebSocket duplicates mean the wallet run cannot prove exclusive direct delivery. No external transport, device memory or cellular performance is inferred. Firefox participates only in the additional signer-free replay.

## Fixed target / Cible

- Native commit `e555d866a85fbebf918fcf0761ec62bbf0dba388`, Git tree `c9b99aa3a7310a58aede60b46272f4d7eaf24dd8`. See pyproject.toml and cryptogenesis/reader_identity.py. A different wheel carrying the same version was excluded because source blobs differed.
- Protocol 1, `pq-only-valueless-v1`, `standard-dual-pq-rounds-v2`, `fixed-cardinality-replacement-v1`, `survivors-v1`. Native four-seat roster and four governors. TEST, zero decimals, 10,000 units, fees 9 for transfer and 14 for sponsored registration. Each experiment generates new identities and a new genesis. No real assets. No extra financial or committee profile.
- Deterministic archive of 770 unchanged Python modules, SHA-256 `61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd`. Two desktop-only utilities are excluded by bundle.py. CPython 3.12.7 compiled to WebAssembly runs the Python modules in Pyodide 0.27.7. No source rewriting. Native rules select proposals, timeouts, votes, finality and execution. See LiveNode._start_round, SustainedPeer, TransferQueue, StandardNativeStore, StandardNativeLedger and verify_certified. The browser provides storage, transport, the UI and the primitive cryptography adapter. StandardCrypto retains native key formats, contexts and signed messages. The primitive backend uses noble 0.5.4 ML-DSA-65 and SLH-DSA-SHA2-128f. The offline reference uses OpenSSL 3.5.
- The browser verifies the module digest before import. Check app.json against a separately authenticated source. The app CAR holds raw chunks up to 512 KiB, indexed by file and SHA-256. Each history CAR contains public profile, per-height native seals and signed checkpoints as raw CIDv1 blocks. The reader regenerates native settlement packets and compares receipt digests. No keystore, session handle or signing database belongs in any CAR.

## Reproduce locally / Reproduction locale

Run from this directory on a clean checkout of the TEST branch. Set PINNED_NATIVE_CHECKOUT to a clean source export of the native commit above. Use Node 24, CPython 3.12.16 with zlib 1.4 and OpenSSL 3.5, curl, Playwright for Python and an existing Chromium executable plus Playwright WebKit and Firefox. Set CHROMIUM to its path if needed. Dependency retrieval is build-time only. Use an empty working output directory per run. All listener addresses are loopback.

```sh
npm ci --ignore-scripts --no-audit --no-fund --prefix ..
npm ci --ignore-scripts --no-audit --no-fund
python3 packages.py
node_modules/.bin/esbuild pq.js --bundle --platform=browser --outfile=web/pq.js
python3 bundle.py "$PINNED_NATIVE_CHECKOUT"
node app-car.mjs
git diff --exit-code -- app.json
mkdir run-ref
python3 -m zipfile -e web/core.zip run-ref
export PYTHONPATH="$PWD/run-ref:$PWD/web"
python3 -B reference.py
python3 -B field_test.py run-local --direct
python3 -B peer_test.py run-local
python3 -B receipt_test.py run-local
python3 -B field_test.py run-off --webkit --repeat
python3 -B browser_matrix.py run-local/browser.json run-local/engines.json
python3 -B verify.py run-local/browser.json native.json
python3 -B parity.py native.json run-local/browser.json
python3 -B safety.py
python3 -B smoke.py run-local/browser.json
```

The single-host tests create disposable keys and different histories on every run. Compare both runtimes on identical inputs within a run. The older mesh.py and operators.html exercises are separate lab tools. The wallet does not load the lab orchestrator. Never run reference.py as a service.

## Evidence / Preuves

See interruption.json for this build. The earlier qualification.json is the 6b2441f record. The original local-evidence.json applies only to 739a1d3. Its 15 blocks and 39 refusal checks remain a regression set. The six-block history originated in earlier NODE tooling. The four-block native history came from the pinned offline reference. The original five-block and new three-block histories came from browsers. Replay compares every row, including account balances and nonces, fees, certified commitments, receipts, validator lists and governance nonce. Conflicting input tests mutate an anchor or proposal. They do not demonstrate independently certified forks.

For the private evidence kit, check its SHA-256 through a separate trusted channel before extracting. From its root, use the included web directory, extract web/core.zip as above and set PYTHONPATH. No signing or network access is needed for the first command.

```sh
python3 -B audit_recovery.py
python3 -B parity.py evidence/native.json evidence/six.json evidence/old-browser.json evidence/browser.json evidence/terminated.json evidence/transport.json
python3 -B browser_matrix.py evidence/terminated.json engines.json
```

A receipt proves historical inclusion. Historical replay checks the signed checkpoints at issuance. Live enrollment also checks current validity. A stale link cannot establish the current head. Finalized requires a verified native certificate and settlement for that exact ID. A saved receipt link remains read-only. A pending link looks up its original ID and can retry only the retained signed envelope. Lost tab keys cannot be recovered from IPFS. Do not repeat a payment just because a response is missing.

## Operator runbook / Fiche opérateur

1. **Hold / Attendre.** Site Coordination must confirm one private C$0 window, independent custody for the four validators, witness and grant roles, two independently retained IPFS copies, two signaling and fallback paths, surviving HTTPS launcher and exact permitted outage. Bind source, package locks, crypto provider, bootstrap, app, genesis and checkpoint via the existing protected process. No public endpoint. No use of hybrid authorization.
2. **Enroll / Inscrire.** Each accepted role independently verifies the app bytes against the approved app.json before opening role.html on a protected origin. Create one disposable role in a separate browser profile. Send only the public policy export through protected intake. Keep the tab open. Collect seat-a through seat-d, witness-1 through witness-3 and sponsor in a private directory outside web and launch. Roles are separate from wallet users. A self-declared role grants no authority.
3. **Bind / Authentifier.** Place routes.json there with providers and relays arrays of distinct approved HTTPS origins, approvers naming two witness roles, direct as a boolean and ice as approved STUN URLs or an empty list. Run python3 -B commission.py PRIVATE_DIR offline. Authenticate the roster and resulting digest separately. Each operator loads commission.json and that digest. All browsers derive and check the same genesis. The sponsor submits the first payment. Both approvers verify the native seal and assemble the checkpoint. Save their matching head and CID as pins.json from the public checkpoint output.
4. **Check copies / Vérifier les copies.** Pin app.car including every raw block. For approved private writers only, distribute.mjs uses raw CID PUT. Witness browsers also require protected writes. Readback uses GET /ipfs/{cid}?format=raw. Run python3 -B readback.py PRIVATE_DIR and python3 -B commission.py PRIVATE_DIR --checkpoint. These check the app and public history, authenticate the witness policy, replay native evidence and bind the session. They cannot establish operator independence or authorize a window. Recheck approved copies independently. Never copy a wallet, signing journal, roster intake, session file, network trace or invitation to IPFS.
5. **Qualify / Qualifier.** The isolated trusted HTTPS origin serves launch and the protected session.json. Authenticate the launcher and session digest independently. The invitation carries the latter in its fragment. The service worker checks every app file before use. A compromised launcher is outside this trust model. Match all hashes to the approved deployment. Only at the agreed outage and window, check the surviving route, a cold retrieval of the original certified receipt, current quorum and no native roles. No lab driver or preloaded archive in a field run. Keep the first attempt uncoached.
6. **Pause / Suspendre.** Disconnect two voters. Keep Pending until three lawfully participate again. Use the same signed intent. Check a single ID, nonce, fee and settlement. Close all signers, retrieve public history from the surviving provider and record live finality paused. This implementation destroys keys on exit. Record a safe halt if authority is gone. Never restore a signer from a copied profile. A real restart, live governed replacement, interrupted verifier upgrade and further successor action remain open.

## What carries the data / Transport

Only browsers sign, propose, vote, execute and check finality. A sponsor browser signs grants. Two designated witness browsers publish certified history. Discovery and delivery use topic subscriptions on the approved WebSocket /mesh routes. Browsers reconnect with backoff. The relay sees topics and public envelopes. It can delay or suppress messages. Its hints cannot establish finality. Both routes lost means cold discovery, grants, checkpoint announcements and live completion stop. Existing DataChannels can still serve verified chunks. Both storage providers lost means cold installation and new checkpoint publication fail. The loopback-only relay.mjs combines Helia stores and a WebSocket broker solely for tests. Never expose its unauthenticated writer. Field provisioning requires independent access control, transport protection and operational acceptance.

WebRTC is optional. Disable direct in the commission or under Network & tools. The browser probes for candidates before advertising. Signed ephemeral P-256 signaling and a DataChannel challenge bind the anonymous session to the TEST chain. They prove possession of that ephemeral key only. Native dual-PQ checks remain mandatory. STUN may help with NAT. Direct peers and signaling infrastructure may learn network addresses, timing, requested public CIDs and public transaction data. Keep connection details private. There is no bundled TURN service. Count TURN and WebSocket as relayed. Without a confirmed selected candidate pair, mark the path unknown.

Direct peers serve verified public chunks first, then the client tries IPFS on a miss. The cache holds up to 64 entries or 8 MiB. Three peer slots, three fragment assemblies per peer, ten outstanding requests, a nominal 16 MiB per peer per minute and bounded outgoing queues limit work. Native intents and round messages use available validator channels with delayed WebSocket duplication for coverage. Deduplicate by message tag, then apply native checks. Certificates, witness traffic, lookups and grants still depend on WebSockets. This is a hybrid transport. The 16-height retrieval limit, serialized grant flow and 1 MiB raw-block limit restrict this build to a small private experiment.

## Scope / Portée

- WebKit and Chromium on Linux exercised the wallet and roles on one host. Firefox coverage is measured separately. The phone viewport is emulated. No iPhone, iPad, Android, physical desktop pair, cellular link, NAT traversal, blocked network, screen lock, independent newcomer observation or physical host outage is established. No field PASS.
- Un seul hôte Linux. Les résultats locaux ne démontrent ni l’indépendance des opérateurs ni une reprise après arrêt complet. Aucun essai sur appareil physique ou réseau cellulaire n’est validé. Le relais reste nécessaire pour la découverte et les attestations. Ne jamais renvoyer un paiement à l’aveugle.
- The worker holds an exclusive Web Lock. Strict IndexedDB writes protect private journal snapshots before results leave the worker. Missing or altered state halts that session. Secret keys stay in memory. Same-worker reopening does not prove a process restart. Native daemon APIs, OpenSSL internals and OS process isolation are outside the browser port. The tests do not prove exhaustive equivalence, durable custody or public-network hardening.

## Historical local runs at 6b2441f / Mesures locales antérieures

Linux, one machine, separate Playwright processes. No participant data. These are individual observations under varying host load. Direct and disabled runs used separate disposable genesis blocks. Each outage and payment stayed on its own continuous chain. The isolated transfer repeated the same three-block history in another pair of browsers.

| Wallet observation | Direct enabled, then off on reload | Disabled throughout |
| --- | ---: | ---: |
| Initial app bytes via raw IPFS, manifest included | 19,354,129 | 19,354,129 |
| Launcher start to first screen script | 602 ms | 1,078 ms |
| App navigation to verified initial history | 4,987 ms | 7,757 ms |
| App navigation to funded wallet | 12,918 ms | 19,017 ms |
| Signed intent to verified result, including deliberate pause and reload | 15,878 ms | 16,087 ms |
| History bytes via IPFS through reload | 2,390,819 | 3,631,281 |
| History bytes via direct peers | 1,240,462 | 0 |
| Wallet WebSocket application payload down / up | 5,982 / 153,213 | 5,982 / 181,123 |
| Additional sampled signaling down / up | 7,633 / 5,323 | 0 / 0 |
| Signed intent copies sent on direct channels | 110,864 bytes | 0 |
| Cold recipient verification from app navigation | 9,836 ms | 9,140 ms |

Topic filtering keeps round traffic off the wallet socket. The older unfiltered study recorded 12,763,552 inbound bytes over a different journey. The new history totals show a shift of 1,240,462 bytes onto peers. Direct mode adds signaling and safety duplicates. This does not establish an overall bandwidth or latency advantage. Payload counters exclude connection setup, subscription writes, failed requests, protocol framing, provider-side traffic and traffic after the sampled interval. Direct sends include fan-out. Check selected-pair byte counters separately. No iPhone timings.

| Linux browser | Native replay on new history | Live local use |
| --- | --- | --- |
| WebKit 26.5 | Pass | Wallet, two validator tabs in separate processes, direct and fallback |
| Chromium 158.0.8127.0 | Pass | Validator and witness roles, sponsor, cold recipient, fallback |
| Firefox 153.0 | Pass | Wallet and direct pairs untested |
| iOS and iPadOS Safari, Android Chrome, macOS, Windows and physical Linux devices | Untested | All mixed physical pairs and networks untested |

The selected non-relay ICE pair received 1,899,286 additional bytes during the isolated repeat, including transport overhead. It carried 1,792,695 bytes of public content. The sender and receiver had exchanged signaling through a local WebSocket, with loopback STUN. After stopping the signaling and fallback process, neither signaling counter moved and the recipient fetched zero IPFS bytes. A fresh browser recovered the same settlement from the second Helia store after both peers closed. The stores were temporary. There is no current availability claim for any CID.

**Failures retained.** Candidate gathering failed in a local Chromium probe despite WebRTC support. Peers now probe before advertising. Two overlapping stress runs lost a browser target during the exercise. Cause unconfirmed. The recorded direct run completed the payment, reload, cold recipient and changed-ID refusal, then an extra test read the original receipt screen before initialization. The test now waits for the page. A separate check of both receipts in fresh Chromium processes used the same archived bytes and a repopulated local store. The extra check first used rendered text from a collapsed panel, then passed using the actual DOM text and exact IDs. The fallback run also opened the original link in another clean browser and granted 100 TEST at height four after refreshing the verified prefix. Its height-four CID is an observation only. The retained fallback replay ends at height three. The controlled interruption exercises reload and lookup. It does not establish recovery from real device suspension or loss of the signer profile.
