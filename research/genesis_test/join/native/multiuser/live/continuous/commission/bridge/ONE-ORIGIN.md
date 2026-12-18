# One-origin historical TEST reader

Private adapter for the #248 meter and exact #249 offline input. This module has
no bind, proxy, automatic activation, signing path, browser wallet or live upstream.
Use only a disposable test folder. Never commit the private input or derived assets.

## Reproduce without a listener

From this directory, use the #248 Python 3.12 environment, the original #249
private HTML and the Chromium binary pinned in #233.

```sh
python -I -B test_entry_meter.py
python -I -B test_archive_window.py
python -I -B test_utc.py
python -I -B trial_one_origin.py "$PRIVATE_HTML" "$CHROMIUM"
python -I -B cutoff_one_origin.py "$PRIVATE_HTML"
```

The browser trial intercepts every request in process. It supplies the synthetic
transport and Host. No DNS, TLS, private LAN, iPhone, independent host, real
listener closure or public reachability result follows. The reader extracts the
pinned native worker unchanged. Two Chromium contexts retrieve nine proofs each.
The app inventory contains the bootstrap and compressed runtime. Proof bodies
are excluded from both static assets. The worker checks the original certified
prefix after byte checks. A damaged response must clear the result.

The process trial uses a fresh disposable database for each of two cases.
Separate child processes reuse the same charges and deadline. One case stops
a 30-minute window early. A separate shortened 12-second interval expires
on the clock. Both must refuse the next process. Neither is an overnight test.

## Activation remains on hold

The operator must bring the exact isolated HTTPS origin, normal renewable
certificate chain, permitted C$0 traffic and storage terms, independent release
authentication, assignment references, witness and approved UTC window to #184.
The operator must authenticate the bootstrap and executable dependencies through
an independent channel. Digests inside the delivered page cannot establish that
trust. Check the final response bytes against independent pins. Do not transform
or recompress the payloads. A dedicated cookie-free hostname is required by
this adapter. Serve only GET /, /app.bin and the nine exact proof routes.
Keep the SQLite state on durable private storage. Share a single 36-read,
36 MiB reservation across all clients and retries with separate app metering.
Never invoke inventory or arm on a restart. The original deadline is binding.

For an approved field integration, supervise archive_window.cutoff with the
actual listener close callback. Emergency stop must persist window.stop,
close ingress and the dedicated listener, and verify refusal from the witness
networks before and after restart. No field integration is authorized here.
