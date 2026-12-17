# SOVEREIGN Ω ∞ · TEST viewing room

This is a temporary, valueless, single-host session. Use the link supplied with the viewing window. Opening the page does not start the demonstration. Select **Join with a wallet** to create or restore a wallet for this session. Only the same chain can recognize the same wallet. Never enter a financial seed. During a pause preserve pending IDs, check the certified history and avoid resending.

**Séance TEST temporaire, sans valeur monétaire.** Le lien ouvre le fil partagé sans démarrer la démonstration. Sélectionnez **Participer avec un portefeuille** pour créer ou restaurer un portefeuille de cette chaîne. En cas de pause, conservez les identifiants en attente et vérifiez les reçus avant toute nouvelle opération.

## Scope and evidence

[Separate preflight](evidence/preflight.json) has eleven scripted changes, the Compute bootstrap and two visitor actions. It contributes zero to a watched run. [Cold retrieval](evidence/cold.json) and [identical retry](evidence/retry.json) refer only to the preflight. The [operator](evidence/kit.json) and [deployment](evidence/hosted.json) manifests cover distinct directories. Site commit `1a3641c2cc54983571b9c41ca92c4f3e6754a070`. The 27 non-HTML public assets matched. Both HTML pages matched around an additional hosting-provider script before the closing body tag. Preserve both previous archives as deployed.

* Scope is bound into the session digest. The shared URL carries this digest. The bare origin discovers a single immutable viewing pointer. A preflight does not bind that pointer. The heartbeat, pending ID, track labels and retry note are controller metadata. Browsers authenticate the session digest, validate the height-one anchor, reconstruct each CID prefix, check signatures, execute and match every settlement before displaying a finalized row. A new reader needs the independent session digest to check first use. Time is checkpoint issuance.
* Four isolated WebKit contexts on one machine, three signatures required. The relay serves signed requests and proof bytes. Fixtures control governance, sponsorship, work and review. An identical duplicate checks admission in all four queues and rejection at the advanced nonce. The audit requires one matching transaction and unchanged tip. No claim of independent operators, production Wasmtime parity, physical recovery or durable signers.
* [Capability inventory](../../inherit/CAPABILITIES.md) and [room-specific restrictions](../ROOM.md) apply. Supported here are participant grants, signed transfers, the ordinary Job panel and independent receipt replay. The pilot exercised a funded Job across a seat change and governed progression. Contract submission, general-purpose execution, durable genesis and protected operations are outside this build. The 40-block session limit is separate from the [long-history research](../../inherit/journey/README.md).

## Reproduce on a separate authorized TEST origin

Use the [existing prerequisites](../README.md), WebKit 26.5, Python 3.12, Wasmtime 51.0.0 and Node 24. Work under live/ with the same PYTHONPATH as its README. SITE is an empty checkout with a new HTTPS origin, BUCKET storage binding and hosting manifest. D is a fresh private working directory outside all served paths. The relay credential stays private. Never serve the operator kit. Only the binding digest is embedded in the Worker.

~~~sh
umask 077
export JOIN_WEBKIT=1
python window/test_window.py
node --test standing/room.test.mjs standing/relay.test.mjs
python window/build.py "$D/kit" "$SITE" "$(sha256sum "$D/owner" | cut -d' ' -f1)"
# Publish the isolated dist output, then verify the asset hashes.
python window/session.py "$D/kit" "$D/pilot" "$D/owner" "$ORIGIN" --preflight
~~~

Use a second terminal to check the independent wallet. After DONE and final visitor reconciliation, create STOP in that pilot directory. Run `python window/audit.py "$D/pilot" --preflight` and `python cold.py "$D/pilot/link" "$D/cold"`. Pin all entry CIDs from entries.json with the [Helia utility](../../inherit/retain.mjs), stop it and check all roots offline. Local retention alone cannot prove survival of a host outage.

For an authorized viewing use the same session command once with a fresh view directory and no --preflight. Supply the digest link after the first certificate and a fresh health check. Confirm the entire twenty-minute window fits. Only after the viewer confirms watching, create WATCHING inside that running view directory. The original controller checks four seats, both deadlines and reserved capacity. At completion run `python window/audit.py "$D/view"` and cold retrieval as above. A successful audit confirms the script, not human attendance. Keep the observer connected and quorum monitored through the agreed end. Archive each history independently, including incomplete runs. Never reuse a stopped signer, change the pointer, or migrate old balances.

Ongoing service still requires a separate operating decision in #184, exclusive durable signer journals, redundant hosted and IPFS copies, cost limits and incident coverage. A successor must verify the pinned software, reconstruct from surviving copies and qualify same-chain continuation before inviting reliance. An expired session leaves proofs readable.

## Offline reconstruction without a relay

Use [the independent pilot digest and receipt list](evidence/preflight.json), [compressed public evidence](evidence/preflight.json.xz) and [recover.py](recover.py) from the pinned commit. SHA-256 of the compressed file is `13be6e94bfba8a3c64785de9de38758625722a7cfde34e51654c2d591ab83efd`. No invitation, wallet, controller, local validator database or browser storage is needed. With the same native Python environment, run from live/ into a new directory.

~~~sh
python window/recover.py "$D/reconstructed"
roots=$(python -c 'import json;print(" ".join(e["root"] for e in json.load(open("window/evidence/preflight.json"))["events"]))')
node ../inherit/retain.mjs pin "$D/new-store" "$D/reconstructed" $roots
node ../inherit/retain.mjs check "$D/new-store" $roots
~~~

The compressed file contains 44 objects. Rebuilding the intermediate manifests should yield 57 unique objects, 14 roots, 9,007,751 bytes. Each root must match its original receipt link. The local IPFS store can be restarted for reading. It cannot sign or resume the chain.
