# Packaged three-seat TEST handoff

Private disposable Debian 13 amd64 rehearsal only. Never point these tools at an installation or an existing participant room. No systemd, Ubuntu host, live custody or public gateway change. Signers use the original Chromium seat workers and IndexedDB journals in one dedicated profile. This tests local process recovery. It cannot demonstrate independent administration or loss of an entire machine.

## Reproduce

Build B using the [single-host instructions](../../single_host/README.md) with the pinned Debian release. Use a new isolated non-root account, a synchronized clock, adequate encrypted scratch space, no network ingress, no existing JOIN services, and free localhost ports 8765, 8871 and 8872. Keep all other activity off this disposable worker. Use Python 3.12 with the original browser harness dependencies and psutil 7.2.2, Linux pidfds, certutil and OpenSSL. Use the absolute path of B. Work in this directory.

~~~sh
set -eu
umask 077
R=$(mktemp -d)
python -I -B build_controller.py "$B/private" "$R/controller"
python -I -B -u commission.py "$B/private" "$R/lab"
python -I -B -u baseline.py "$B/private" "$R/lab"
python -I -B -u rehearse.py "$R/controller" "$B/fronts" "$B/builds/candidate/web" "$R/lab"
~~~

The first two room commands create a new **disposable** history once, verify it, let the original publisher export its pins, enroll the gateway once and require the original signed-state handoff to seal. They are forbidden on an existing network. Verify all original hashes before changing the controller. The builder emits one new service from the #230 generator and replaces only its inventory line. The rehearsal verifies the entire new inventory, checks all three journals at the old tip and refuses an open feed, pending mailbox or changed enrollment. It substitutes the #226 gateway admission factory inside the test process only. No packaged deployment adapter is installed.

| Artifact | SHA-256 |
|---|---|
| Published private tarball | 3c295d8b0e8444cdcac9d8997d30dfd4dd8357724d5ee7c0aac1d34cbbb16501 |
| Original inventory | b34d0b34519c9146f79fd4e625e370b79b9e71d7db9e0e118196a0b07f9503d4 |
| Successor controller | a32e5cafc9f6ed4114e38fe7106ed601a35e9ce80eae30f0f554336e23c63227 |
| Successor inventory | 65f9030904d5b4a515289adc77bd6e49f5e7cc8a6446187fa18823cca366ca90 |

The outage targets only renderer descendants of the child controller's dedicated disposable seats browser. Require one matching profile, the exact browser executable, at least three renderer processes and stable identities. Temporarily suspend them using pidfds while the controller and HTTPS listener continue. Require a closed pulse, no certified extension and HTTP 503. Resume the same workers to finish the original read, drain, exit and independently check all three journals. A hard crash with an unsealed journal remains quarantined. Never clear markers or try a second active copy.

A native visitor creates signed requests through the actual TLS front. After a grant and one payment, discard the response at the client, retain the ID and require inclusion. Seal again, reopen at the precise tip, look up the original in the verified index and submit the same packet as a deliberate duplicate regression. Require a known ID with an empty mailbox and only one inclusion. Pay again and require balance 80, next nonce 2 and a final clean seal. Browser-user recovery is a separate test.

On failure leave the lab private and preserve diagnosis. No automatic retry or re-commission. Only public certified objects, closed proof indexes, externally retained floors and redacted measurements may be shared. Keep the full work directory private.

## Signer-free checks

Run `python -B test_pages.py` with Wasmtime 51.0.0. The [cold verifier](../cold.py) now rebuilds from the separately checked source using at most four chunks and 8 MiB of serialized object payload per page. A single oversized chunk fails. Source decoding still needs space for a complete bounded row. This is a staging transfer budget, not a resident-memory or traffic guarantee. Do not promote a partial result. The entire target must reopen and match the authenticated floor, state, root and transaction index. The legacy publisher, cold replay and manifest reconstruction retain their existing costs.
