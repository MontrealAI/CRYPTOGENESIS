# SOVEREIGN Ω NODE ∞ · Static wallet and NODE access

**Private TEST only · Essai privé sans valeur.** [Operating decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7793802711) · [Native quorum](../quorum/challenge/README.md) · [Proof Mirror](../../mesh/passage/mirror/README.md)

The browser downloads a static English/French wallet, the native verifier and a trust descriptor. It contacts NODEs for signed directories, live tips, content-addressed proofs and submission. A static host can disappear after the wallet is loaded. A new browser still needs a trusted copy of the client. The test serves a second copy under the same project path at a different origin. Browser storage stays origin-specific. Never copy a wallet profile to the site.

**Le site ne fait que livrer les fichiers du portefeuille et du vérificateur.** Le navigateur découvre les NODEs à partir d’un répertoire signé. Il vérifie lui-même les preuves et la finalité. La première page peut disparaître après le chargement. Une autre copie fiable permet de vérifier un reçu sans ouvrir de portefeuille. Un changement de site ne déplace pas les clés du navigateur. Aucun accès public, partage extérieur ni lancement de validateurs réels.

## Roles and custody

Building the site enables no roles. The only launcher requires an explicit disposable TEST flag and a new private directory. Every socket binds IPv4 loopback. All role assignments below refer to the private rehearsal.

| Role | What runs | Limits |
| --- | --- | --- |
| Validator | The [four-seat fixture](../quorum/challenge/seats.py) uses fresh TEST journals in a separate worker. | No signing API. No existing signer, journal, wallet or station import. |
| Observer | The [signer-free exporter](../quorum/forward.py) replays each certificate into a separate store before publication. | Only the verified marker and referenced public objects feed Helia. |
| Gateway | [Direct HTTPS](access.py) uses the existing gateway, compact header index and admission queue. | One room. Exact browser origins. No cookies or credentials. No public listener. |
| Relay | The [bounded front](../../mesh/fronts/front.py) can forward requests to that same admission process over pinned loopback TLS. | No second allocator, transaction signing, fan-out or automatic write retries. |
| IPFS | A [separate Helia child](mirror.mjs) imports verified history and returns raw CID bytes over a private pipe. | 64 MiB payload quota. No public swarm, pinning service, feed or write API. A cold start audits a retained target without a source path. |

The direct listener works without the relay. Both write routes still share the same admission process and physical host. Losing it stops new payments. One TEST process owns the signing simulation and its journals. Separate processes and directories in this trial do not establish separate OS users, custody domains, network independence or host survival. Keep operational signing disks exclusive to the authorized operator. A gateway or proof provider needs no validator keys.

## Browser rules

* Start with independently authenticated client bytes and the network digest. A digest from an arbitrary link cannot authenticate the site serving its own verifier. The rehearsal generates a temporary directory key unrelated to distribution or validator keys.
* The client checks the trust digest, room, chain, Ed25519 signature, freshness, versions and pinned history. Only a signed directory selects transports. A static-host path prefix such as `/CRYPTOGENESIS/` is preserved. A gateway may be replaced without replacing the chain.
* An available direct peer can supply CID-checked proof data through the existing opt-in WebRTC path. This run advertises no signaling or ICE service. It exercises direct NODE HTTPS, self-hosted Helia reads and relay fallback. No browser peer sharing or WebRTC transaction transport is claimed.
* Acquire a turn from the selected ready endpoint. Bind submission to that endpoint and directory version. A lost acknowledgement leaves the original pending ID for reconciliation. The native browser worker checks certificates, replay, witness freshness and receipts. A queue response, gateway tip or IPFS object alone cannot establish settlement.

## Evidence from the private run

[Aggregate observations](observations.json) · Static inventory SHA-256 `f2ca287c6a5ba40dd9d0b8a4bf71044d10c0341b3af9068443fe15b123676470`

| Exercise | Observed |
| --- | --- |
| One shared turn | Reservation on either endpoint returned busy on the other. Unlisted origins, credentialed writes, proof-only writes and static-site submissions were refused. |
| Direct NODE | Three different English/French browser wallets each verified a 100 TEST grant. The first ran with both relay sockets stopped. |
| Lose the UI, direct endpoint and proof listener | The loaded wallet submitted once through the remaining relay. Native execution verified block 5, 7 TEST sent, 9 TEST fee and 84 TEST left in 22.096 s. One observation, no latency guarantee. |
| Stop both write paths, all seats and the exporter | Restart Helia from local custody. Two fresh French browser contexts at the other static origin verified h2 and h5 in read-only mode with 27 retained proof reads. |
| Offline transport fixtures | Rejected invalid signatures, expired or conflicting directories, rollback, conflicting tips and wrong-turn submissions. A damaged proof fell back to its intact copy. A lost reply produced one submission. |

This five-block rehearsal is separate from the 516-block archive. Earlier development runs exposed an HTTP keep-alive connection surviving listener shutdown and a Chromium tab crash. The fixture now closes each response for outage tests. The crash cause was not established. Two subsequent clean runs passed, with the final one also stopping the relay before the first grant and stopping the validator worker before receipt replay. This is not a sustained availability measurement.

## Reproduce privately

Use a disposable Debian 13 x86-64 environment with the [installed mirror2 reader and pinned dependencies](../archive_trial/README.md), Node 24.24.0, Python 3.12.16, OpenSSL 3.5.10, certutil, cryptography 50 and Chromium 158.0.8127.0. This is the reference test environment for the combined fixture. It establishes no new operating-system requirement for the separate Ubuntu archive reader.

From this directory set KIT to the verified integration1 ZIP, APP to the checked reader directory and CHROMIUM to the browser executable. Use absolute paths. The [FRONTS](../../mesh/fronts/README.md) and [Passage](../../mesh/passage/README.md) builds verify their inputs. Do not use a live host or operational volume.

~~~sh
set -eu
umask 077
: "${KIT:?}" "${APP:?}" "${CHROMIUM:?}"
work=$(mktemp -d)
python -I -B ../../mesh/fronts/prepare.py "$KIT" "$work/fronts"
python -I -B ../../mesh/passage/app/assemble.py "$work/fronts" "$work/builds"
web="$work/builds/candidate/web"
python -I -B build.py "$web" "$work/static"
node test_transport.mjs "$work/static"
python -I -B -u trial.py "$work/run" "$work/fronts" "$web" "$APP" "$CHROMIUM" --disposable-test-only
cat "$work/run/observations.json"
~~~

The disposable lab uses localhost ports 8765 and 8871–8875, a temporary browser trust store and a fresh history. Keep all scratch files private. Only aggregate observations belong in review. Discard the test environment after evaluation. Preserve mesh1 and the separate closed 516-block archive.

## Initial HTTPS choice

Use the NODE's existing HTTPS gateway first. A separately authorized relay is optional for reachability. Keep wallet hosting replaceable. GitHub Pages needs no signing, RPC proxy, database, proof store or access to the private spool.

Public access remains on hold. Record the approved route, accountable operator, renewable TLS and enforceable zero-incremental-cost limits for traffic, storage and backups through [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7793802711). Origin checks enforce browser policy. Admission needs its own controls. The lab uses temporary TLS, fixed loopback origins and one-hour routes. It supplies no public configuration. Qualify the actual guest, separate service accounts, bounded public admission, cross-origin access, concurrent wallets, restart, restoration and next-day service before opening. The closed archive and TEST distribution signing have separate gates.

**Accès initial proposé** — conserver la passerelle HTTPS du NODE et le site statique séparés. Le relais reste facultatif. La voie publique, son responsable, les plafonds de coût, la relève des certificats et les essais sur la machine réelle restent à confirmer. La perte de cet hôte unique interrompt les paiements.
