# SOVEREIGN Ω 3.3.3 · Browser TEST

**Local engineering evidence only. Field qualification is open.** The former reduced protocol remains at `0ca8c2b8edf6e14e375c97d109b375a14a83b34f`. Do not issue an invitation for either lab. This is a separate experiment with no dependency on launch, hybrid TEST, production enrollment or release.

**Résultats locaux seulement. Qualification sur le terrain en attente.** Le prototype réduit est archivé. Aucune invitation pour ces laboratoires. Essai indépendant du lancement. Les fonds TEST sont sans valeur.

## Fixed target / Cible

- Native commit `e555d866a85fbebf918fcf0761ec62bbf0dba388`, Git tree `c9b99aa3a7310a58aede60b46272f4d7eaf24dd8`. See pyproject.toml and cryptogenesis/reader_identity.py. A different wheel carrying the same version was excluded because source blobs differed.
- Protocol 1, `pq-only-valueless-v1`, `standard-dual-pq-rounds-v2`, `fixed-cardinality-replacement-v1`, `survivors-v1`. Native four-seat roster and four governors. TEST, zero decimals, 10,000 units, fees 9 for transfer and 14 for sponsored registration. Each experiment generates new identities and a new genesis. No real assets. No extra financial or committee profile.
- Deterministic archive of 770 unchanged Python modules, SHA-256 `61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd`. Two desktop-only utilities are excluded by bundle.py. CPython 3.12.7 compiled to WebAssembly runs the Python modules in Pyodide 0.27.7. No source rewriting. Native rules select proposals, timeouts, votes, finality and execution. See LiveNode._start_round, SustainedPeer, TransferQueue, StandardNativeStore, StandardNativeLedger and verify_certified. The browser provides storage, transport, the UI and the primitive cryptography adapter. StandardCrypto retains native key formats, contexts and signed messages. The primitive backend uses noble 0.5.4 ML-DSA-65 and SLH-DSA-SHA2-128f. The offline reference uses OpenSSL 3.5.
- The browser verifies the module digest before import. Check app.json against a separately authenticated source. The app CAR holds raw chunks up to 512 KiB, indexed by file and SHA-256. Each history CAR contains public profile, per-height native seals and signed checkpoints as raw CIDv1 blocks. The reader regenerates native settlement packets and compares receipt digests. No keystore, session handle or signing database belongs in any CAR.

## Reproduce locally / Reproduction locale

Run from this directory on a clean checkout of the TEST branch. Use Node 24, CPython 3.12.16 with zlib 1.4 and OpenSSL 3.5, curl, Playwright for Python and an existing Chromium executable. Set CHROMIUM to its path if needed. Dependency retrieval is build-time only. Use an empty working output directory per run. All listener addresses are loopback.

```sh
npm ci --ignore-scripts --no-audit --no-fund --prefix ..
npm ci --ignore-scripts --no-audit --no-fund
python3 packages.py
node_modules/.bin/esbuild pq.js --bundle --platform=browser --outfile=web/pq.js
python3 bundle.py ../../../..
node app-car.mjs
git diff --exit-code -- app.json
mkdir run-ref
python3 -m zipfile -e web/core.zip run-ref
export PYTHONPATH="$PWD/run-ref:$PWD/web"
python3 -B reference.py
python3 -B mesh.py run-local
python3 -B verify.py run-local/browser.json native.json
python3 -B parity.py native.json run-local/browser.json
python3 -B safety.py
python3 -B smoke.py run-local/browser.json
```

For the private evidence kit, use the included web directory and skip the build. Extract web/core.zip as above. Run `python3 -B verify.py evidence/browser.json evidence/native.json evidence/six.json` for offline replay. Check the digests against the published record and compare each result against evidence/parity.json. The included six-block NODE sample is supplementary. Generate this input from an existing NODE sample directory with `python3 sample.py PATH`. Never run reference.py as a service. It creates a fresh fixture offline only. A rerun produces different keys and tips. Compare the two runtimes on identical inputs within each run.

For the bilingual interface serve web/ on loopback with `python3 -m http.server 8090 --bind 127.0.0.1 --directory web`. Open the local origin. By default there are no keys. Verify a public history file or explicitly opt into local validators. The interactive lab uses worker messages on one device. The separate mesh.py exercise uses WebSockets and IPFS. A public file can establish internal consistency only. Historical replay uses issuance time. Fresh signing additionally checks the current clock. A CID cannot authenticate currentness or select a chain.

En mode lecture seule, importer un historique public pour vérifier les signatures et les soldes. Pour lancer les validateurs locaux, ouvrir le laboratoire puis choisir « Lancer les validateurs TEST locaux ». La fermeture détruit les clés. Les anciennes attestations sont vérifiées à leur date d’émission. Une invitation réelle exige une authentification externe du réseau et du point de contrôle.

## What the exercise measures

1. A static origin serves bytes. Four dedicated browser workers generate disposable dual-family validator identities. A fifth worker stages a replacement. A separate lab worker owns test accounts, governors and fixture witnesses. The controller supplies inputs, relays frames and collects certified outputs. The Python driver manages processes, transports and outages. It never receives signing material or executes a live transition.
2. Two seats submit a payment and remain pending. Reopen native SQLite stores and the round journals in the same workers, retry the identical envelope, then restore quorum. Replace a validator under governance. Carry a previously signed payment across this change. Reopen three stores at height two. Require the incoming seat to certify height three.
3. Load the same history into two Helia stores. Stop origin A, provider A and relay A while the validator workers remain loaded. The fresh Chromium process loads from origin B. The local driver supplies fixture pins separately. The reader fetches raw blocks from B, checks each CID and replays native seals, checkpoints, validator changes and settlement packets. The newcomer authorizes a sponsored account, receives 100 TEST and signs a 7 TEST payment. Withdraw the scheduled proposer so the three remaining validators need a native timeout and round change. Verify the exact payment under the same chain ID.
4. Terminate all browsers. A third browser retrieves from B and checks the last receipt without keys. A complete loss of ephemeral keys is a safe halt. No automatic signer recovery. A same-worker store reopen does not prove a full process restart.
5. Compare both runtimes per height, including block receipts, certified state commitments, governance nonce, roster, every account balance and nonce, fees and canonical wallet settlement SHA-256. Test stale, conflicting, malformed and insufficient evidence. Inspect parity.json for exact verdicts. Cases involving conflicts mutate an anchor or proposal. They do not demonstrate two independently signed forks.

The driver uses explicit loopback routing. Port 18963 serves A and 18964 serves B, with GET /ipfs/{cid}?format=raw and the separate /mesh WebSocket fan-out. The parent provider utility also has a legacy landing page which the exercise never loads. No transaction API, native validator, native signer or server ordering. The driver switches the configured route. Loss of both relays stops live messaging. No NAT traversal, cellular discovery, autonomous peer failover or independent control has been shown. Pin app.car in a fresh local provider directory and run `python3 app-check.py PORT` to compare every static file by CID. Local pins do not establish external availability.

## Limits / Limites

- Each worker holds an exclusive origin Web Lock. MEMFS uses an exclusive descriptor adapter. A private IndexedDB snapshot of the SQLite journals must complete before outbound results. Missing or altered storage stops the worker. No secret keys are serialized. A new page starts read-only. Never import journals to revive signing. Retire lost signers by native governance while lawful quorum exists, otherwise halt. No all-browser restart claim.
- The browser host APIs, native OpenSSL provider internals, POSIX process isolation and native HTTP daemon are outside the protocol port. No substitute consensus or quorum rule is selected. Only the stated TEST profile and measured cases are covered. No exhaustive equivalence, independently commissioned witness policy, live verifier upgrade or full-device restart is claimed.
- Hold external testing until Site Coordination confirms a single protected C$0 window covering independent operators, actual provider pins, routes, authenticated checkpoints, the surviving HTTPS entry and permitted outage. Field admission and distribution remain separate from this operator lab. No public deployment.

## Reading the evidence

See local-evidence.json for the selected input and artifact hashes. A second browser and the offline reference must both agree for parity.py to emit a report. Compare result fields because timings change. The sample exported as six.json was produced by the earlier NODE tooling. Its independent verification on the pinned source is additional regression coverage. Only native.json is newly produced on the pinned reference. Only browser.json is used for the outage exercise.

The measured recovery interval starts before the CID requests and includes reader initialization and verification. It excludes loading the landing page, installation of providers, human interaction and network setup. Bytes for IPFS mean response payloads only. The separate socket count covers inbound UTF-8 ASCII frames observed by the newcomer, including traffic it does not use. Neither figure includes transport overhead. There were no independent trials, commercial pins, production services or field timings.

Development findings included differing sources under a matching version string, no native fcntl or OpenSSL PQ implementation in the WebAssembly environment, and an unsupported direct ZIP import for the native namespace packages. Reconstruct the core from the pinned modules, use the browser adapters, and extract the verified ZIP on the offline reference. A verifier returning agreement on these fixtures cannot establish every possible protocol execution. Preserve the original reduced-study results separately.
