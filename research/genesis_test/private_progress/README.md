# Community TEST 00001 · Private peer qualification / Essai privé

Offline lab only. No signer, Genesis, cloud access, distribution, or deployment approval.
Essai local uniquement, sans signature de validation, genèse, accès infonuagique ni autorisation de déploiement.

Use the separately authenticated f7cd5ed validator archive, SHA-256
`4a6eae01aa42c2e1abd8017e78f0235f6a3527d4d73a2bef744b9fd25a043875`.
First verify its attestation and contents per the packaged START.md. From this directory,
with an absolute path to the verified extracted package in ROOT and openssl on PATH, run

~~~sh
"$ROOT/python/bin/python3.12" -ISB check.py "$ROOT" -v
~~~

The test uses the unmodified native peer_tls, codec and disposable TLS fixture, the
shipped request parser, and four loopback ports. It checks all 12 directed reads and a
3 MiB synthetic progress frame, including refusal under the ordinary 2 MiB budget.
Only the frame of a local poll response is cached. A peer can read /round-sync.
Remote data can only produce a structured poll for the locally selected round.
The trusted caller supplies the current native anchor, clears the cache on transitions,
and must isolate a failed peer read or malformed frame from the local service.
Native validation remains authoritative. A transport success proves no vote or payment.

No production entrypoint. Before any field use, bind approved topology, transport CA,
roles and active-round state to the deployment, qualify the isolated service driver,
witness delivery, admission, restart fencing and settlement, and attest the changed
distribution. Do not use fixture certificates outside this test.
