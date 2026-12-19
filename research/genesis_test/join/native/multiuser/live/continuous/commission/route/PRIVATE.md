# Private proof gateway · Passerelle privée

Disposable, valueless TEST only. No daemon or standing service. No Ubuntu guest connection. Do not forward this listener. This is a TLS loopback test with a disposable participant.invalid certificate and a synthetic route identity. No public DNS, subscription or renewal. The harness audits a copy before binding and again after the listener closes.

From the commission directory with the #217 dependencies, a fresh temporary directory and the pinned private kit from single_host/prepare.sh, run

~~~sh
umask 077
OUT=$(mktemp -d)/audit
python -I -B sustain/replay.py "$KIT" "$OUT"
python -I -B route/check_readonly.py "$KIT" "$OUT/height13"
~~~

Only exact approved IPFS GETs from the configured origin and authority reach the frozen in-memory dataset. No upstream lookup. 53 objects, 8031816 bytes. Each admitted read reserves 1 MiB even for smaller objects. 64 MiB and 64 requests per disposable database, 8 simultaneous application slots. The exercise leaves 11 reservations. This excludes TLS, rejected requests, disk overhead and connection traffic. It cannot guarantee a provider spending cap. A repeated run creates a fresh synthetic budget. Never use these defaults as public quotas.

**Stop immediately** by interrupting the foreground check. No autostart. Normal completion sets off, closes the socket, tests closure and replays the received objects. If interrupted, keep the fixture and rerun in a fresh temporary directory. Do not touch guest journals. If an audit differs, leave the service stopped.

**Arrêt immédiat** — interrompez le contrôle au premier plan. Aucun redémarrage automatique. En cas d’écart, gardez la passerelle arrêtée et conservez les preuves. Ne modifiez jamais les journaux du validateur.

## Physical acceptance, still pending

1. Separate signer-free environment with its own disk quota and no host mounts, credentials or route to management networks. Import only approved public objects through a one-time read-only transfer. Without touching private services, inspect effective mount and network policies and test isolation with disposable canaries. Handler refusals alone do not prove OS isolation.
2. Independently authenticate installed-chain pins. This fixture accepts only the recorded h13 rehearsal, never substitute it for the guest. Record public tip and old receipt before stop, demonstrate fresh private quorum progress during gateway downtime and verify the receipt offline afterward.
3. Before any exposure, record the exact HTTPS endpoint, operator consent, provider terms, enforced ingress/egress and storage ceilings, certificate renewal, shutdown and window in #184. Obtain approval. Test cellular Safari and an independent desktop. Keep writes closed.
4. Separately qualify the deployed payment path and journal recovery. Any ambiguity after submission requires checking the original transaction ID and nonce against verified history before retry. Never regenerate a transaction to resolve a lost acknowledgement.

## Archive check

From commission, with the separately obtained public 34-block fixture from NODE-TEST-Live-Continuity-34-UNSIGNED.zip extracted to LIVE (directory containing history.json and objects/pins.json), run

~~~sh
python -I -B eternal/archived34.py "$LIVE"
~~~

The adapter pins both inputs, reconstructs all legacy roots, uses #219 four-height catch-up, deletes its disposable primary and opens the replica against the saved floor. It requires exact receipt recovery twice at h32, unchanged floor, matching native state and detection of a missing final proof. It tests the grant reserve gate at zero headroom. This is archival reconciliation, no payment resubmission, live faucet depletion or evidence about the guest.
