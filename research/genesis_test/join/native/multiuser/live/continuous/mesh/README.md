# SOVEREIGN Ω NODE ∞ · Proof reader for private TEST

**Historical verification only · Vérification historique seulement.** Linux x86-64, single machine, unsigned. No value, live enrollment, wallet import, voting or public endpoint. A verified archive says nothing about today's head. The two archives have different Genesis identities. Never concatenate them.

## Start here · Démarrage

Use a private Linux directory. Check the ZIP digest against the independent handoff before extracting it. The kit contains the JS dependency tree and native source. Supply Node.js 24.24.0 and Python 3.12.16 on PATH as node and python, Linux flock, OpenSSL 3.5.10, Wasmtime 51.0.0, aiohttp 3.14.5 and Playwright 1.62.0 in the Python environment. No browser executable is needed for archive inspection. Do not expose a port or mount validator storage.

~~~sh
sha256sum -c SHA256SUMS --quiet
sh node.sh h13 audit
sh node.sh h13 read
~~~

Open the printed dashboard on this machine. Choose FR or EN. The local reader checks every served object again. The dashboard scans the complete object set every 30 seconds. Its /health returns 503 on detected damage. A stalled process needs external monitoring. Stop with Ctrl+C. For the longer history use h96. Start with mirror instead of read only to offer already verified objects to loopback peers. Its temporary peer ID cannot vote. Readers have no write API. Run one role per directory.

**Sauvegarde et reprise.** Conservez séparément le fichier de confiance h13.json ou h96.json. Arrêtez le lecteur avec Ctrl+C. Créez une copie dans un nouveau dossier privé, puis vérifiez-la. En cas de dommage, arrêtez le partage, gardez les preuves et utilisez une copie vérifiée. Pour une mise à jour, vérifiez le nouveau paquet et la même racine avant de changer de version. Aucun transfert de clés.

~~~sh
base=$PWD
sh node.sh h13 copy "$base/backup"
cd research/genesis_test/join/native/multiuser/live/continuous/mesh
sh node-test.sh copy "$base/backup" "$base/h13.json" "$base/restored"
sh node-test.sh audit "$base/restored" "$base/h13.json"
~~~

A backup copies only the public graph, checked before and after the copy. Retain the independent trust file and the latest approved route version outside this volume. Restore into a new path. Compare root and height before switching. An uncertain signer must stay offline. Never recover signing authority from this kit.

## Compatibility and evidence

| Component | Input pinned for the trial | Result |
|---|---|---|
| #200 JOIN-1 | c90efb3ab0f0bb7a89e2908f559776d210834e67 | Original 13-block settlement and recovery graph, unmodified work-client manifest and native replay |
| #200 proof helpers | b016bf5c1c431a8fdf0e861c6aca53edd917b930 | Shared raw CID reader and durable writes. Browser and NODE route records are separate, bound to the same chain pins. |
| #198 NODE | bc0dbcb95898b107495d0f165afa2c1790826a26 | Observer verifies checkpoints and each certified transition, tracks precommits and first votes |
| #197 community | c4c04e7f29b856bb6523f3211d76f7a6c00610c6 | Profile identification accepts the 96-block fixture. Legacy Job v1 gateway refuses v4. No admission or financial service |
| Desktop Chromium 158.0.8127.0 | #200 work-client.json, loopback TLS | FR settlement at 11, EN payment at 13, cold EN payment at 12 |
| Mobile Safari, independent hosts, public HTTPS, Windows and macOS | No run on this build | Unqualified |

[13 blocks](evidence/h13.json) · [96 blocks](evidence/h96.json) · [checks](evidence/tests.txt) · [original settlement](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7775567221) · [96-block source evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7753015166)

Each trial stops a bootstrap peer before sync. All peers, the circuit and browsers run on one Linux host. The direct trial interrupts after seven reads. The resumed metrics exclude the seven earlier payloads. Each path reports two failed attempts on the stopped route. Paths come from the actual connection multiaddress. GossipSub announces the replayed root. The signed descriptor selects the exact target. A hint cannot advance the archive. The browser uses a local HTTPS ingress backed by the recovered files. It does not dial libp2p itself. The cold test shuts down all peers and replays from disk. Checkpoint freshness, live payments, signer custody, below-quorum recovery, field independence, exit or refund and public Job funding remain outside this result.

## Reproduce from the PR source

Use the parent [build instructions](../README.md) for Python and the pinned work client. Export TEST_ROOM_CLIENT and CHROMIUM as absolute paths. Use a separate empty work directory. Node dependencies are locked in package-lock.json. prepare.mjs verifies 32 upstream source files against sources.json and checks both pinned project adapters. It uses Node's experimental TypeScript transform. Give it an optional offline source directory with the original GossipSub src layout, denque.cjs, engine.py and worker.py. See GOSSIPSUB-LICENSE and DENQUE-LICENSE. npm 11.21.3 was used here.

~~~sh
export PYTHONPATH="$PWD/..:$PWD/../..:$PWD/../../..:$PWD/../../../../web:$(git rev-parse --show-toplevel)"
export PYTHONDONTWRITEBYTECODE=1
D=$(mktemp -d)
npm ci --ignore-scripts --no-audit --no-fund
node prepare.mjs
python fixtures.py "$D/paid"
MESH_INPUT="$D/paid" node --test test.mjs
node trial.mjs "$D/paid" "$D/run13"
python fixtures.py "$D/long" "$JOIN_96"
node trial.mjs "$D/long" "$D/run96"
python package.py "$TEST_ROOM_CLIENT/core.zip" "$D/paid" "$D/long" "$D/node.zip"
~~~

JOIN_96 points to the extracted JOIN-1-96-TEST fixture with index.json and blocks. The built kit embeds both validated public graphs. Repack from the extracted kit using its h13 and h96 directories as the two data arguments. The packer uses the checked-in evidence files, so fresh timing results do not affect its bytes. It checks exact dependency trees, archive IDs, final accounts and the native core. It includes no browser profiles, private wallets, operator secrets or release signatures. The launcher exposes only a keyless reader. Browser trial reproduction needs the separate work client. The ZIP pins public objects only.

## Private service interface

The shell wrapper takes an action, directory and independently distributed JSON trust file. For sync or follow add two to six local descriptor file paths supplied by infrastructure. The trust file adds routeKey (Ed25519 public PEM) and minimum (positive serial floor) to pins and root. See trial.mjs for the signed format. Only loopback routes are permitted. Route signatures cover the exact UTF-8 JSON serialization of body. Expiry is at most six hours. The last signed record can bridge missing inputs until expiry. A monotonic serial and prior root are retained on disk. Full disk rollback requires an independent external floor. Never trust a key supplied by the same gateway.

The follower polls every minute. A stopped route gets two attempts, then the next peer, circuit, or verified localhost HTTPS origin. A raw object is at most 1 MiB. The private archive budget is 128 MiB, up to 512 heights. Missing objects resume by CID. Only after native replay and matching the independent prefix is head published. To serve an updated archive, stop the follower and audit the new exact root from an independent handoff first. Live browser routing, automatic external descriptor distribution, persistent peer identity, background service installation, certificate automation and off-host administration are not in this kit.

The h13 and h96 JSON timing samples above were captured on the original c90efb3 helper set. The subsequent integration with b016bf5 only changes which shared module supplies the same raw CID utilities. Consult #188 for the exact integration rerun. On early attempts repeated dials and a short relay time limit interrupted transfers. This revision reuses the established circuit and keeps the library's default duration limit. Each request is still bounded. The observed runs do not establish sustained availability.
