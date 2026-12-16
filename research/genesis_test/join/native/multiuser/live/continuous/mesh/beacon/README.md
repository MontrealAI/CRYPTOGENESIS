# SOVEREIGN Ω NODE ∞ · Beacon 1

**Private TEST only · Public payments and production NODE on hold.** [Operator guide](START-HERE.md) · [Peer and relay setup](peer/README.md) · [Build record](candidate.json) · [Payment trial](../fronts/README.md) · [Website preview](../entry/README.md) · [Operating handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) · [Evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188)

**Essai privé uniquement.** Les paiements publics et la qualification terrain restent en attente. L’observateur suit les certificats et vérifie les reçus sans droit de signature. Les essais se déroulent sur une seule machine. Un second processus sur cette machine ne démontre pas la survie du réseau après une panne physique.

Candidate record SHA-256 · `bf72b693172dce678be00a98602378cd0144e34d980d15c79f35dc6f80f05007`

The [manifest](candidate.json) pins the exact browser and #205 relay bytes, Debian release inputs, observer, public proof graph and test measurements. The final audit matched the rebuilt application manifest, installed station1 and stream2 files, all 45 proof objects through block 11 and the original receipt at block 2. An incorrect candidate digest was refused. The actual deployment and independent review fields are empty.

## What the package verifies

The [previous observer](../stream/README.md) polled an approved target digest. Beacon authenticates a starting chain, discovers an available route from a signed directory, follows signed GossipSub hints, then independently checks the witness checkpoint, roster, quorum, ancestry, execution and every settlement. A directory may replace routes. It cannot approve a block. Both transport and proof services are optional. The follower is signer-free and reports verified history with a null current balance. The browser still has to verify its own receipts and demand fresh evidence before spending.

A running observer executes only new heights. It keeps one in-flight proof read, one pending hint per authorized publisher and disk-backed indexes. The first run walks the chunk chain backwards, then verifies forwards. After a cold restart it re-executes from block 1. Rejected proposals cannot move the committed head. Partial objects remain subject to the byte quota. New storage requires an explicit capacity decision. Filesystem overhead, native ledger state, temporary indexes and independent backups are additional costs. A 1 MiB raw object limit and 4 KiB chunk header limit remain. The v1 browser and feed still have their own history limits. The node does not promise unbounded browser operation.

Le lecteur exécute uniquement les nouveaux blocs tant qu’il reste actif. Après redémarrage il reprend les preuves conservées et rejoue les blocs depuis le début. Le quota protège le disque sans supprimer l’historique. La limite de 1 Mio par objet demeure. Les limites de l’ancien portefeuille et du flux v1 doivent être traitées séparément.

## Downloaded package · 16 December 2026

Unsigned SOVEREIGN-NODE-TEST-beacon1.zip, 56,512,142 bytes. Two builds matched. A fresh private download matched [the outer digest](evidence/ZIP.sha256). [All package checksums, clean installation and systemd syntax](evidence/readback.txt) passed. No installed system service was started. [Transport checks](evidence/peers.txt) passed 6/6. [Native controls](evidence/controls.txt) include a damaged retained object, quorum shortfall, conflicting root, incorrect settlement, disk quota, stale target, lost peer and simultaneous writer. Earlier development tests used the wrong expected text for a quorum refusal and tried to replace a receipt already cached from a prior control. The corrected test checks the native exception and exercises a cache miss. The h13 reader initially refused unavailable Wasmtime. The pinned 51.0.0 module in an isolated environment resolved that dependency.

Both cold stores started empty. The loopback driver stopped a bootstrap endpoint and a peer before discovery. Each subscriber got a height-515 hint over real GossipSub and fetched 2,062 objects with no HTTPS proof fallback. Only the provider and test assertions were given the target. Both readers verified the original h1 transaction fc5983d7eea7dedf34077fbe6fb22d7bff114f805ea3a80e64b2e159ecfc69d2 at receipt CID bafkreia5cjdrcibbexai2b6r4qngvbmm46v5syaizxf5snjzvfjkmdt6ki. All retained bytes, including both final markers, matched. The h515 fixture has a separate identity from the payment trial.

| Concurrent cold reads | Wall s | Native CPU s | Transport CPU s | Native peak KiB | Transport peak KiB | Failed object attempts | Accepted bytes | Allocated bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [Direct-only](evidence/direct.jsonl) | 115.920 | 21.440 | 93.736 | 50,048 | 211,144 | 12 | 284,551,591 | 289,050,624 |
| [Circuit Relay v2 only](evidence/relay.jsonl) | 119.735 | 21.307 | 103.635 | 49,644 | 200,308 | 15 | 284,551,591 | 289,050,624 |

The transport process includes multiple local peer roles. Measurements cover the run, excluding installation. Allocated space covers final files, excluding transient indexes. Accepted bytes are raw proof payload, excluding attempted transfers, control traffic, encryption and transport overhead. The two runs overlapped. They are not a latency comparison or operating-cost guarantee. Failed attempts include deliberately missing routes. No independent host or operator participated. The loopback driver uses signed records via local HTTP and ephemeral transport keys. The approved-private-network HTTPS configuration has not been exercised off-host.

## One payment history across readers

[Three browser clients](../fronts/evidence/observations.json) used the same signed room and two distinct HTTPS origins. Both front ends forwarded to one fixed admission process. [The downloaded reader](evidence/v1-payment.json) reconstructed the exact h2 grant link from its own proof store after h7. A different v1 receipt check used the bundled [h13 Compute history](evidence/v1-h13.json) and [h96 roster history](evidence/v1-h96.json). Their receipts and balances do not belong to the payment trial.

The [live projection monitor](observe_payment.sh) runs the installed project command against a public-only TEST feed. It feeds a second independent instance via a real loopback transport. The initial prefix uses direct reads. The next event changes the signed directory to a replacement peer reachable by relay. Each new head must reproduce the original h2 receipt link. Repeating an announcement cannot increase the accepted height. This path exercises live propagation and independent replay on the same computer. The original service and upstream proof store remain on that computer. No independent placement or physical outage follows from this test.

### Block 7 to block 11

The [incremental reader trace](evidence/payments.jsonl) records 30 direct object reads to verify the initial seven blocks, then four relayed reads for each of four newly certified blocks. Five announcements and two directory versions were observed. Independent propagation and verification took 0.304–1.172 seconds per extension from the local projection event. This excludes block formation and the polling delay. All five accepted heads reproduced the original block-2 receipt and prefix. The [archived graph](evidence/h11.json.xz) reconstructs the original 45 public v1 objects, 6,930,970 bytes. No signing journal, browser profile or backup is included.

The [same wallet history](../fronts/gap/README.md) shows how delivery paused at block 9. The wallet hid its balance, retained its payment ID and confirmed one settlement on resumption at block 10. A fresh English context restored the encrypted wallet, verified the same receipt and sent 3 TEST at block 11. Native replay found all 10,000 TEST including 110 fees. This was a controlled signer stop with a held request at the edge. The separate [launcher checks](../fronts/evidence/fence.txt) used an inert mailbox on a closed projection. They confer no credit for field fencing, loss of a gateway during an active write or cross-device recovery.

Le lecteur a vérifié les sept premiers blocs par connexion directe, puis quatre nouveaux blocs par relais. Le reçu du bloc 2 est resté identique. Le paiement suspendu au bloc 9 a été réglé une seule fois au bloc 10. Après restauration, le portefeuille a envoyé 3 TEST au bloc 11. Ces résultats concernent une seule machine.

### Succession and synthetic recognition

The [installed observer](evidence/succession.json) also verified two other independent histories across a restart. The [transition audit](../../commission/continuity/README.md) found 40 TEST in escrow for the same Job throughout a validator replacement at block 9 and Commerce admission at block 10. The Job settled once at block 13. A second replacement, a storage change and a subsequent payment were preserved. A deliberately restricted reader policy stopped before block 18. This tests a specific policy and cannot certify every older binary or authorize future rules. Separately the observer reproduced the block-2 recognition receipt from the [new synthetic browser proof](https://github.com/MontrealAI/CRYPTOGENESIS/tree/f8aae9d02ef69515a6547262d474faeb629f0615/research/genesis_test/join/native/multiuser/live/continuous/mesh/legacy/browser). No allocation, beneficiary or financial state was used.

To repeat these checks use REGISTRY from the transition audit and LEGACY from that exact browser revision. BUNDLE is the verified extracted NODE. Compare results excluding elapsed seconds.

~~~bash
python -I -B succession.py "$BUNDLE" "$REGISTRY" "$LEGACY" > "$WORK/replayed.json"
diff <(jq -S 'del(.[].seconds)' evidence/succession.json) <(jq -S 'del(.[].seconds)' "$WORK/replayed.json")
~~~

## Reproduce / Reproduire

Use Debian 13 amd64 with the versions in [START-HERE](START-HERE.md). Authenticate inputs before extraction. The [base source](https://github.com/MontrealAI/CRYPTOGENESIS/commit/1c072fa60265850f676771a2a9e9bcc1080a9558) contains the stream2 builder. Use that exact stream2 ZIP or build it with ../stream/pack.py on the pinned station1 input. Use the four Debian release assets and SHA256SUMS as ASSETS. Build FRONTS using [the two-front instructions](../fronts/README.md) through the manifest comparison only. No signers are needed to audit an archive. Use the independently confirmed SHA-256 of candidate.json as RECORD. NODE is a new absolute output filename. Follow START-HERE to install it and set BEACON_HOME before the audit.

~~~sh
set -eu
umask 077
python -I -B package.py "$STREAM2" "$NODE"
sha256sum "$NODE"
python -I -B audit.py "$RECORD" "$ASSETS" "$FRONTS" "$NODE"
~~~

The audit checks exact input and installed bytes, checks the recorded measurements for internal consistency, reconstructs the original payment proof objects and re-executes the native chain. This does not independently establish the observer’s physical environment or when a person tapped. To measure long recovery anew use the separately retained public-proof-only SOVEREIGN-TEST-h515-proofs.zip with SHA-256 3d3d63b06c4d62342f16f5e2c730b19a24713ca9c5c1522e3664f083f8585976. Use its unzipped directory as SOURCE and a new private WORK directory. Run in the extracted Beacon directory.

~~~sh
export BEACON_MESH="$BEACON_HOME/station1/research/genesis_test/join/native/multiuser/live/continuous/mesh"
BEACON_FIXTURE="$SOURCE" node --test --test-timeout=45000 peer/checks.mjs
sh run.sh controls "$SOURCE"
sh run.sh qualify "$SOURCE" "$WORK/direct" direct
sh run.sh qualify "$SOURCE" "$WORK/relay" relay
~~~

For the ongoing payment check, use the repository's observe_payment.sh after the closed h7 checkpoint and before the [quorum interruption](../fronts/gap/README.md). Set BUNDLE to the extracted Beacon directory. Provide the approved public projection only, a fresh working path, independently retained pins file with its digest, the first grant's receipt CID and v1 root, the SHA-256 of that original v1 manifest, and the stopping height. The callback reads no signer directory. Keep the original signing journals exclusive.

~~~sh
export BUNDLE BEACON_HOME
bash observe_payment.sh "$PUBLIC" "$WORK/observe" "$PINS" "$PIN" "$GRANT_CID" "$V1_ROOT" "$V1_SHA256" 11
~~~

Le contrôle compare le contenu de l’installation et des archives aux empreintes authentifiées, reconstitue les objets publics et vérifie les règlements. Le moniteur en continu ne reçoit que le flux public en lecture seule. Les données du terrain et les approbations indépendantes restent absentes. Ne pas lancer un nouveau réseau, publier un lien ou déplacer les journaux pour reproduire un essai.

## Scope and remaining decisions

There is no public endpoint or installed field fingerprint. One memory-resident admission queue serves the two tested front processes. Loss of that service pauses new intake. Multiple allocators, replacement of that process and fencing of earlier ingress remain operational concerns. The tested #205 bytes differ from [the separate exclusive-inbox design](../../commission/README.md). Do not transfer results between builds. Preserve a single fenced authority across gateways. Review the exact deployment, authenticate software and trust delivery, verify issuer renewal, test the real phone and desktop, remove the original host, and check the same public URL the next day. Extended Jobs, governance, Compute, synthetic recognition and full NODE field qualification have separate scopes. No change to protected commitments, issuance or founding releases.
