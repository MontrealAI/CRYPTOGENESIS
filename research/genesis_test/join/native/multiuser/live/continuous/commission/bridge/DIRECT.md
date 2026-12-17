# Direct NODE reader · private TEST

No public listener or deployment configuration. This trial uses two disposable
roots, each with its own budget, certificate and mobile Chromium process.
All sockets are loopback. Each pair of app and proof listeners uses one family.
The application, service worker, release files and historical proofs come
from the local fixture. No Pages origin, tunnel, hosted gateway, public relay
or remote API participates. Normal issuer trust and mobile connectivity require
a separate field trial.

From this directory, use the #233 pinned h516 archive, candidate web folder
and Chromium in the #232 Linux environment as a normal user.

    python -I -B test_archive_window.py
    python -I -B test_utc.py
    python -I -B test_entry_meter.py
    python -I -B direct_trial.py "$H516_ZIP" "$CANDIDATE_WEB" "$CHROMIUM"

Each case binds the browser to the test certificate public key. An independent
TLS client checks the certificate with its IP address, the app bootstrap and
wrong-Origin refusal. The trust digest is supplied by the fixture. Never
treat a digest obtained only through the link as independent authentication.
An explicit stop closes both browser listeners. The trial's two independent
budgets must never be pooled or substituted for a field budget.

## Field handoff · HOLD

Use #184 comment 7816228868 only. Record a consenting operator and an existing
direct HTTPS NODE origin reachable on the witness networks, plus an independently
operated replacement. Prefer existing operator-controlled IPv6 and provide
an existing IPv4 path for IPv4-only networks. No port changes on the founder's
equipment. Keep app and proof origins separate, using ordinary browser-trusted
TLS, no exceptions. Pin the exact release, boot code and chain through an
independent authenticated channel. Test expiry, visitor recovery and denial
before opening. The private certificate and test trust exception cannot ship.

Confirm zero incremental ISP, traffic, storage, backup and certificate cost.
The 128 MiB static response and 36 read / 36 MiB proof caps cover application
bodies only. Confirm separate network limits, isolated signer-free custody,
no private routes or logs of participant details, exact UTC window and
independent shutdown. Freeze artifact hashes after binding real origins.
Obtain separate owner approval before exposure. Skip any unconfirmed window.

Only in the approved window, stop the disposable publisher with consent.
On cellular Safari and a fresh unrelated desktop, verify block 2, 100 TEST.
Record family, delivery path, browser version, result and anonymized timings.
Exercise replacement, real interruption and retry within the same allowance.
Verify external refusal at cutoff. Abort on a trust, resource or isolation
failure. No payment, validator changes or public invitation.

**Sur iPhone après autorisation** · Coupez le Wi-Fi. Ouvrez le lien vérifié
dans Safari, puis touchez « Vérifier le reçu ». Confirmez le bloc 2 et les
100 TEST. En cas d’alerte de certificat, arrêtez. Aucun secret à saisir.
Ce reçu historique ne donne pas le solde actuel.

## Cutoff and reproduction

Run the installed-reader check separately with the same archive and the
verified mirror2 installation root.

    python -I -B family_cutoff.py "$H516_ZIP" "$READER_ROOT"

This second test exercises the 30-second absolute expiry on an idle HTTPS
proof listener for each family. It checks three fresh connection refusals,
then independently replays the downloaded objects. It measures elapsed time
through cleanup, not the exact instant the last packet left the socket.
Do not use process cleanup timing as the external shutdown authority.

## Negative results retained

The first resolver configuration blocked literal loopback navigation. Removed
that override. A concurrent cold run returned no verified result on IPv4
after 87.071 seconds and cancelled IPv6. A separate run returned no verified
result on IPv6 after 119.059 seconds. Both downloaded all nine objects.
The exact source of the delays is unresolved. The follow-up trial serializes
browser launches, allows 45 seconds per service worker request and 300 seconds
for verification within a 360-second trial. The server's absolute deadline,
digest, receipt, origin and chain checks remain mandatory. These timeouts
are experimental. No claim about iPhone speed, concurrent capacity or WAN
availability follows from a local pass.
