# Concurrent historical readers · Private TEST

Run inside the #246 bridge directory on an isolated unprivileged Linux test host.
Use Python 3.12, aiohttp 3.14.5, Playwright 1.62.0, OpenSSL and Wasmtime 51.0.0.
All sockets bind to loopback. Each invocation uses a new disposable inventory.
Never point these fixtures at an active trial database.

```sh
python -I -B test_archive_window.py
python -I -B test_utc.py
python -I -B test_entry_meter.py
python -I -B burst_trial.py
python -I -B shared_trial.py "$H516_ZIP" "$U1_ZIP"
python -I -B desktop_browser.py "$H516_ZIP" "$DESKTOP_NATIVE" "$CHROMIUM"
```

* The burst fixture holds the first four checks until 24 requests arrive.
  Each family gets an isolated static meter. Four checks run at once,
  16 may wait up to two seconds, and excess requests receive 429.
  Stopping before release must prevent all charges and all successful responses.
  This bounds handler admission, not the number of open TCP sockets.
* The native trial uses the two nested ZIPs in the private 516 kit. Supply
  the original historical proof archive and the unmodified offline u1 ZIP.
  It validates both SHA-256 pins, extracts the reader and verifies the original
  grant separately from each recovered directory after the server closes.
  The two TLS sockets share one authority, meter and window. Requests use
  literal addresses with a fixed Host and synthetic Origin. No DNS test.
* For the browser trial use the native directory extracted from the unsigned
  0.2.0 desktop preservation Debian package. The isolated test selects its
  pinned worker.js in place of the candidate worker. Only its runStrict
  preamble is bundled. The other inventory checks remain unchanged.
  Chromium SHA-256 must match #233. Two fresh contexts share an IPv4 app
  and IPv6 proofs, so each client needs both address families. The trial
  checks displayed transaction IDs, decoded introductions, per-object counts,
  cutoff and remaining proof budget. To run the distinct original candidate
  use shared_browser.py with CANDIDATE_WEB in place of DESKTOP_NATIVE.

The browser harness supplies its own local TLS pin and bootstrap. These
results establish neither independent release authentication nor iPhone
compatibility, Internet reachability, live balances or payment availability.
The 360-second test interval is disposable. The approved field ceiling remains
30 minutes, 36 reads and 36 MiB with separate application accounting.
