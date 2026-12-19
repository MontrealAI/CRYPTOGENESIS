# Helia receipt delivery over libp2p · isolated TEST

Only on a disposable engineering host. No network service is enabled in NODE by this test. Start with the extracted reviewed package, the repository at the same commit and an isolated environment containing the qualification dependencies. From the desktop source directory, point UPSTREAM at an offline source directory containing the names and digests from the mesh sources.json plus engine.py and worker.py pinned in prepare.mjs. The preparation step checks every source digest before use.

```sh
MESH=../../genesis_test/join/native/multiuser/live/continuous/mesh
python -I -B transport/trial.py "$DISPOSABLE_PACKAGE_ROOT/opt/sovereign-node-test-mirror/run" "$MESH" "$UPSTREAM"
```

The script retains the public TEST graph, pauses, exits and reopens a software copy with no bundled staging directory. The sender must pass native replay with zero input reads. A temporary directory service supplies signed, expiring loopback routes. The test rejects absent and altered routes and checks the route version floor. GossipSub provides the expected block 11 hint. A matching hint alone cannot establish finality.

The bridge fetches one fixed receipt from the consented app and streams the proof over a negotiated protocol. Each fresh subscriber checks the actual connection, relay identity, payload length and digest. Direct TCP and two successive Circuit Relay v2 peers use one mirror identity. Only a returned matching challenge counts as an acknowledgement. Stop must prevent the next retrieval even on an existing connection. After the provider, relays and sender exit, each fresh receiver reconstructs its inputs exclusively from its response and replays the package verifier. Keep the JSON results together.

This is one computer, a temporary root and one provider. There is no independently enrolled directory or authenticated external client. Both sides use the same verifier implementation. This harness cannot establish Internet reachability, independent browser finality, a non-bundled historical receipt, human operation, a physical outage or fresh settlement.

The hosted qualification job explicitly substitutes `--fetch-pinned` for the source directory. Only the build preparation uses that option to obtain hash-checked code from pinned repository revisions. No proof, route or receipt comes from those requests. The transport exercise continues to bind only to loopback.
