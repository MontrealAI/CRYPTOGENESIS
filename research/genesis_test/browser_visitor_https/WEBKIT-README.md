# Reproduce the private-minimal wallet in native Linux WebKit

This is a disposable loopback HTTPS test, not authorization to expose a service or access an operational chain. Tested with Ubuntu WebKitGTK 2.52.6 in a Gtk.OffscreenWindow, without changing the browser's system trust or settings and without importing a user browser profile. The runner uses a narrowly trusted self-signed loopback test certificate; that does not prove public TLS or physical iPhone Safari.

Keep these four files beside the existing #299 disposable HTTPS harness, or set EXACT_HTTPS_DIR to that harness directory. Dependencies: /usr/bin/python3 with GObject introspection (Gtk 3.0 and WebKit2 4.1), a working local X11 GUI session for Gtk.OffscreenWindow, OpenSSL, Bash and the same authenticated stock runtime and source pins as the Chromium README. No Playwright is required for the WebKit driver.

Use absolute environment paths BASE_SOURCE_DIR (pinned #297), READER_SITE_DIR (pinned #292), STOCK (authenticated #295 inner archive), GRANTS_DIR (pinned #290), DYNAMIC_MODULE_DIR (current #299 browser_return modules), ADAPTER_DIR (current #299 browser_visitor_service adapter), and optionally EXACT_HTTPS_DIR (current #299 browser_visitor_https, if these files are elsewhere). Run `bash run_webkit.sh`. It changes only the driver selector in a scratch copy of fixture.py, uses exact application assets, and removes scratch on exit.

At #299 c9c3f58c81b2dc0f5ca65a8d56eb417af374162f, one clean French profile created/opened a TEST wallet, received one 100 TEST grant, and used browser-local signing for one 7 TEST payment plus native 9 TEST fee to fixed Alice. With the ACK withheld, the same page independently verified the exact Block 4 receipt, reopened and recalled its ID, and a clean English profile on the same origin recovered the wallet and verified the same receipt by ID. Native read-back: exactly one grant, one settlement, 3-of-4 finality, two history witnesses, 10,000 TEST total. No failover claim.

Run `/usr/bin/python3 csp_probe.py` for synthetic defensive compatibility checks. Both worker kinds passed Blob import and WASM when Worker responses had no imposed CSP or the tested worker-specific policy. The blanket Worker response `script-src 'self'` failed both. See FIELD-VERIFY.md for the physical iPhone gate and references.

Never include generated TLS keys, journals, raw signed transactions, recovery codes, private origins, or operational state in a GitHub update.
