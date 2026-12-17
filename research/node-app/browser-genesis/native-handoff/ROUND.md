# Browser round transport / Transport du premier tour

Private disposable TEST only. Localhost only. No installation changes.
Essai privé et jetable sur boucle locale. Aucun accès public.

Run python check_round.py here with Python 3.12, websockets 16 and Node 24.
It tests four synthetic clients, partial batches, wrong Origin and a spent slot.
It cannot certify any payment.

For native qualification follow README.md with websockets 16 installed and append
--ws-first to the native_handoff.py command, using a fresh receipt directory.
Only h1 step traffic moves over sockets. Four page-local pumps exchange the
existing worker frames. Forwarding sees opaque JSON and has no voting role.
The driver still provisions the fixture, submits the same intent, takes the
first candidate seal through the existing finish and audit checks and runs
the remaining heights as before. Require all seven heights and independent
replay before counting this as a native rehearsal. Never publish socket paths.

A lost socket aborts this experiment. No reconnect, remote identity, TLS,
independent hosts or Internet availability is implied. Do not expose this relay.

## Slow browsers and burst tests

The native sustained peer publishes progress snapshots for its current round
(qualification/sustained_peer.py, publish and receive_progress). This adapter
is specific to those snapshots. Over the reliable ordered connection it skips
consecutive identical encoded progress and retains one pending snapshot per
relay-assigned slot. The worker still validates every selected frame. Never
apply this policy to transaction submissions, certificates or incremental logs.
A slot is a scheduling hint only. It cannot confer voting authority.

Run node check_burst.cjs for supersession and aggregate budget rejection.
Run CHROMIUM=/path/to/chromium python -B check_browser_round.py for four
distinct browser processes using a real temporary loopback page origin.
The synthetic probes do not exercise the native ledger. A mocked navigation
may trigger browser local-network restrictions. Keep those protections on.
