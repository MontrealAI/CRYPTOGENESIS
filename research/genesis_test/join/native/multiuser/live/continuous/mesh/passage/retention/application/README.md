# SOVEREIGN Ω NODE ∞ · Help preserve the network

**Unsigned engineering review · Valueless TEST · No public activation.** This optional console role lives beside the [NODE retention service](../README.md). The packaged explorer and wallet stay offline without an independently provisioned TEST network descriptor. The sample reader can check block 7 immediately. Never enter an existing recovery secret into a review build.

**Aider à préserver le réseau.** Version expérimentale non signée. TEST sans valeur. Le lecteur vérifie le reçu témoin du bloc 7 hors ligne. Le portefeuille et l’explorateur nécessitent une configuration TEST authentifiée séparément. Ne saisissez aucun secret de récupération existant. La conservation est facultative et le partage local exige un second consentement. Aucune ouverture publique.

## Reproduce

Use a clean checkout based on #216 at e6a9839ca940667f8bb2ee30cd9f795681cfdf69. Use Debian 13 amd64, Node 24.24.0, npm 11.21.3, Python 3.12.16 with zlib 1.4, OpenSSL 3.5.10, Wasmtime 51.0.0, cryptography 50.0.0, aiohttp 3.14.5 and Playwright 1.62.0. Use a disposable account. ASSETS is the directory of five files from [the Debian TEST release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-demo-test-v0.1.0-pre.1). Its pinned index and every file are checked before staging. Only the exact static client inventory, named explorer assets and the self-contained #216 sample reader enter the CAR. Never publish the work directory.

From this folder, with an approved dependency cache or registry for npm ci, run

~~~sh
set -eu
umask 077
D=$(mktemp -d)
C=$(realpath ../../../..)
(cd .. && npm ci --ignore-scripts --no-audit --no-fund)
bash "$C/commission/single_host/prepare.sh" "$ASSETS" "$D/base"
WEB="$D/base/builds/candidate/web"
python -I -B "$C/commission/node_access/build.py" "$WEB" "$D/static"
node "$C/commission/node_access/test_transport.mjs" "$D/static"
node build.mjs "$D/static" "$D/one"
node build.mjs "$D/static" "$D/two"
cmp "$D/one/app.car" "$D/two/app.car"
cmp "$D/one/manifest.json" "$D/two/manifest.json"
export CHROMIUM="$D/base/private/chromium"
node test.mjs "$D/one" "$D/lab" --browser
~~~

For an independent parser check, copy check-unixfs.mjs to an empty directory with @ipld/car 6.2.1, ipfs-unixfs-exporter 16.2.7 and multiformats 14.0.8 installed and run it with "$D/one" as its argument. It traverses the root and compares every reconstructed file with its raw chunks. The importer rebuilds intermediate blocks itself. It trusts neither CAR headers nor directory blocks supplied by peers.

### Disposable payment extension

Use the independently checked [mirror2 lab reader](../../../../commission/node_access/README.md) as READER. The lab verifies its 8,575-file inventory and runtime. Keep all operator prerequisites local. Use an isolated environment with certutil and free loopback ports 8765 and 8871–8875. No installed guest, existing signer or real wallet may be used.

~~~sh
python -I -B -u outage.py "$D/run" "$D/base/fronts" "$WEB" "$READER" "$CHROMIUM" "$D/lab/verified" --disposable-test-only
cat "$D/run/observations.json"
~~~

The second HTTPS site reads the reassembled client from the receiver and checks the upstream static inventory again. The separately pinned ephemeral network descriptor is provided by the fixture. Two visitors arrive before the primary site stops. The third uses a clean browser context on the secondary site, verifies the first grant and obtains TEST. The second visitor exports a disposable encrypted wallet before the outage. A clean context at the surviving HTTPS origin rejects a wrong passphrase and damaged backup, then restores the original account without a new submission. The direct gateway and proof origin stop before the restored wallet pays via the relay. The successor changes only an HTML comment. A new context restores an in-memory encrypted backup at the surviving origin and checks account, balance, height and nonce. Finally the seats stop and a cold Helia proof store supplies both historical receipts. No claims of a second administrator, machine, Internet route or public trust ceremony follow from this test. The reviewer runs on one host. The browser trusts local HTTPS and an independently run verifier. An arbitrary browser visiting an untrusted gateway alone lacks that assurance.

## Operator console

Run node control.mjs STORE POLICY ENVELOPE SOURCE with a dedicated private directory, separate from validator and proof custody. Supply a local CAR or a trusted operator-selected HTTPS origin supporting /ipfs/CID?format=raw. Use a dash for ENVELOPE to recheck the retained version, repairing missing chunks from SOURCE on demand. No enrollment, keys, background download or listener at installation. Choose Help preserve the network, then independently decide whether to offer raw chunks on loopback. Enter stops serving. The local browser link hides routing details. No public listener or remote administration. The [optional desktop integration](../../../../../../../../../../node-app/desktop/FIELD.md) packages a separate loopback control for this fixed review distribution.

POLICY is independently provisioned JSON. It holds keys (three distinct Ed25519 SPKI PEM public keys), start (SHA-256 hex of the exact initial manifest bytes), optional payloadBytes (default 96 MiB across retained versions) and serveBytes (default 128 MiB per session). ENVELOPE holds body (the manifest object in original property order) and signatures (base64 Ed25519 signatures of UTF-8 JSON.stringify(body)). Two distinct approvals are a laboratory assumption. No release keys or authority are assigned here. The supplied review manifest is deliberately unsigned.

A fresh store requires the externally pinned starting manifest. Reopening revalidates the stored approvals. Each update needs the next integer version, previous manifest digest, changed root and compatible profile. Failed downloads leave the prior release active. Pins are audited before activation. Reservations survive interrupted imports. Payload quotas exclude metadata, backups and wire overhead. Apply host quotas separately. No automated pruning. A rolled-back whole disk or stale first-install anchor requires an independent current version floor and conflict witnesses before public use.

## Access and succession decisions for review

- Keep Pages as an interchangeable static entry. Serve relative assets at a CID origin or beneath a trailing-slash gateway path. Restrict shared path gateways to public reading. Use isolated HTTPS origins for wallet custody. Never transfer storage between origins behind the user's back. Restore with explicit encrypted export and verify the account and certified history before spending.
- Treat DNSLink, IPNS and signed peer directories as discovery hints. Prefer independently installed NODE verification before opening a wallet. A service worker can verify later loads after trusted installation. Its first script cannot authenticate its own origin. A browser-only verified retrieval client needs an independent initial verifier and release floor.
- WebRTC and WebTransport may carry CID blocks after browser interoperability, privacy, consent, relay limits and replacement tests. This role implements raw HTTPS retrieval and loopback serving only. No automatic swarm advertisement. Existing gateway transport and native finality remain separate.
- If an authorized constitutional procedure exists, consider a finalized commitment binding network, channel, sequence, root CID, manifest hash, predecessor, compatibility and activation height. Require independent native verification, key transition rules, revocation and equivocation handling. No new transaction, authority or consensus change is introduced.
- Record individual operating approvals in #184 and redacted results in #188. Qualify an independent bootstrap, two separately operated stores, clean devices, removal of original routes, a real update and a custody recovery drill before claiming public resilience. Continue existing Community commissioning independently.
