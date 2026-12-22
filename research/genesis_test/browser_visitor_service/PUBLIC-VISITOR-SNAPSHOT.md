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
