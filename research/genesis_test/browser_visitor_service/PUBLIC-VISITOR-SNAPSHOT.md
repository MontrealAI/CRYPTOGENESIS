# Disposable TEST public proof snapshot

This inactive component is a read-only producer, not a network listener,
private gateway, source-of-truth database, or deployment. Its caller must supply
one atomic capture of the exact public profile, certified round seals,
checkpoint packets and receipts. It has no access to operator directories,
private journals, wallet state, keys, access codes, or arbitrary asset files.
The separate request application validates and serves pinned browser assets.

An explicit disposable scope pins chain, Genesis, witness policy, stock reader
and retained checkpoint floor. The stock reader independently replays native
history and receipts, verifies the certificate and history witnesses, and the
producer requires a currently valid latest checkpoint. Only reachable,
content-addressed proof objects and the current feed are returned. Public
native transactions necessarily reveal the fields in their certified proofs;
this component does not anonymize those transactions or authorize their
publication.

With the same pinned authenticated STOCK, BASE_SOURCE_DIR, GRANTS_DIR and
bundled native library settings as the disposable visitor fixtures:

```sh
DISPOSABLE_PUBLIC_SNAPSHOT=1 PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH="$STOCK/candidate/baseline:$GRANTS_DIR" \
  "$STOCK/python/bin/python3.12" \
  research/genesis_test/browser_visitor_service/test_disposable_public_snapshot.py
```

The deterministic interface takes one immutable capture per call. Actual live use
still requires an independently approved public-safe data source with atomic
capture/monotonic publication, fresh witness delivery, exact release policy and
deployment qualification. No production activation path is present.

The existing Chromium/HTTPS harness can also substitute this producer at the
standalone application boundary. With the existing disposable browser harness
environment (including pinned Chromium and staged authenticated browser assets):

```sh
DISPOSABLE_PUBLIC_VISITOR_LOOPBACK=1 DISPOSABLE_VISITOR_APPLICATION_BOUNDARY=1 \
DISPOSABLE_VISITOR_SNAPSHOT_BOUNDARY=1 DISPOSABLE_VISITOR_CID_CACHE=1 \
  bash research/genesis_test/browser_visitor_field/disposable_edge/run_browser_smoke.sh
```

The fixture serializes read capture and certified submission under one lock.
The application rechecks the current tip and never obtains operator files from
the reader. The browser, not the feed, decides finality. The harness still
binds only loopback using a disposable certificate and generates only fresh
disposable identities.

## Durable proof retention (disposable source only)

`PublicVisitorProofStore` stores only the exact publisher-scoped verified
feed/objects in SQLite. A current pointer and its content commit together. On
each process start it refuses reads until a fresh independent observer capture
is stock-verified. A CID from an earlier generation is served only after
hashing its bytes, reconstructing the certified capture, replaying it with the
stock verifier and establishing its lineage under the current trusted capture.
An old verified witness proof is historical, never a fresh feed. The current
witness lease is checked on reads. The store does not mint, admit, bind, obtain
or authorize live proof publication.

With the same stock settings as above:

```sh
DISPOSABLE_PUBLIC_SNAPSHOT=1 PYTHONDONTWRITEBYTECODE=1 \
PYTHONPATH="$STOCK/candidate/baseline:$GRANTS_DIR" \
  "$STOCK/python/bin/python3.12" \
  research/genesis_test/browser_visitor_service/test_disposable_public_proof_store.py
```

This proves reopening after a real process restart, not operational backups,
distribution, throughput, live HTTPS, or availability. Production still needs
an approved public observer and an independently qualified read-only serving
adapter for the current snapshot and immutable historical CID resolution.

To qualify the durable resolver over the existing disposable browser route,
add `DISPOSABLE_VISITOR_WITNESS_RENEWAL=1 DISPOSABLE_VISITOR_DURABLE_PROOFS=1`
to the Chromium harness command above. The archive subprocess uses inherited
pipes and an isolated proof-only SQLite store. The fixture shuts it down at
same-height witness renewal, starts a new process against that file and
requires a fresh certified capture before the same-origin CID route may
retrieve the older proof. There is no public listen address or split-origin
support.
