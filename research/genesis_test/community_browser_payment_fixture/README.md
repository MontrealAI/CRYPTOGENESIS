# Private TEST browser payment reproduction

Test source only. Do not ship these harness files or the generated fixture. The test uses disposable identities and no live credentials, network service, AWS, Pages or real-value funds. It compares the exact inactive application at `3855fda5625971e5444983c471a96a97f72d9e89` and the unmodified stock verification worker from the authenticated v3.3.3 TEST validator archive.

Use the original authenticated stock archive SHA-256 `4a6eae01aa42c2e1abd8017e78f0235f6a3527d4d73a2bef744b9fd25a043875`; verify its release provenance, independently pin the inner manifest `efd549f58a6523f253d8542e4548cb6961d36061154acc6724eba74bd6369829`, and check the extracted inventory. The worker SHA-256 is `279f547a798cff51b9d24e4f8e7c1553e648f82e759ab80f5c1d8631e7721b01`.

In a disposable directory copy only the two harness files. Set STOCK to the absolute extracted archive root and EXACT_SITE to the exact application checkout. From the disposable directory:

```sh
LD_LIBRARY_PATH="$STOCK/candidate/lib" PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH="$STOCK/candidate/baseline" "$STOCK/python/bin/python3.12" make_fixture.py .
NODE_PATH=/path/to/local/playwright/modules \
  node browser.cjs /path/to/chrome-headless-shell "$EXACT_SITE" "$STOCK"
```

The native stock queue and fixture seal code construct a disposable two-block history, with 3-of-4 native signatures and 2-of-3 signed history checkpoints. The browser sends the exact file once in the English case; the intercepted fixture origin returns HTTP 503, and the original browser worker still independently verifies block 2 (7 TEST, fee 9). The French case discovers existing certification immediately before Send, makes no POST, and independently verifies the same receipt. Both show 84/107 TEST and no outside request.

The queue and native certification run during fixture generation before the browser. This is not a real gateway, a live browser-triggered settlement, browser signing, physical Safari, long-history rollover or operational commissioning.
