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
