# Experimental TEST browser inventory

Offline staging only. No live network, trust anchor, roster, Genesis or launch authority.
Verify this source independently before running it. Pin the inventory outside the serving host.
The selected #269 runtime contributes all 17 web files, including its core, worker and pq.js.
The remaining 12 files retain the exact historical join/native/app.json digests at cf76d6e1f6e73643ab792154c9a0975e8d10a5ce.
The historical commissioning procedure is unchanged and still targets a different profile.

From this directory set KIT to the extracted #269 candidate directory and UI to the historical
join/native/web build. Use a fresh private output directory on trusted storage.

```sh
python3 -ISB browser_profile.py staged --stage "$KIT" "$UI"
python3 -ISB test_profile.py staged
python3 -ISB browser_profile.py "$DOWNLOADED_WEB"
```

DOWNLOADED_WEB must contain all raw files at the same relative paths. The checker does not
contact a gateway. Expected inventory SHA-256 64f02dc9f0a99659e573c75e8f942f178a908f3a001843b79d41198188f85bab.
Expected root bafkreifvk2rr3jb7gn25rxddrigz3scey3jxmpf5aojhjwc6upijdygih4.

This checks bytes only. Reproduce the separate pq.js dependency build, authenticate the
release and commissioning inputs, then qualify the complete wallet and live transport
before considering production use. Never serve this test directory as an official wallet.
