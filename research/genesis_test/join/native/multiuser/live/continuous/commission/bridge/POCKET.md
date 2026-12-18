# Private offline reader / Lecteur privé hors ligne

Open the private HTML in a browser that executes local scripts. Choose
**Verify receipt** and expand **Transaction ID**. Expect the historical
100 TEST grant in block 2. A file preview can suppress JavaScript. If the
button is absent, no check has run. Keep the file private.

Ouvrez le fichier HTML privé dans un navigateur qui exécute les scripts
locaux. Choisissez **Vérifier le reçu**, puis **Identifiant de transaction**.
Le reçu historique indique 100 TEST au bloc 2. Si l’aperçu masque le bouton,
aucune vérification n’a eu lieu. Gardez le fichier privé.

## Reproduce from the bridge directory

Use the private h516 ZIP, the #233 candidate web files, Python 3.12,
aiohttp 3.14.5, Playwright 1.62 and the pinned Chromium build.

```sh
umask 077
out=$(mktemp -d)
python -I -B pocket.py "$H516_ZIP" "$CANDIDATE_WEB" "$out/a.html"
python -I -B pocket.py "$H516_ZIP" "$CANDIDATE_WEB" "$out/b.html"
cmp "$out/a.html" "$out/b.html"
python -I -B check_pocket.py "$out/a.html" "$CHROMIUM"
```

The output contains executable code and nine historical objects. Never
commit it or place it on a public service. Check its SHA-256 against an
independently trusted record before opening. An internal digest checks
consistency, and cannot authenticate the executable that checks it.

The worker uses the pinned verifier, local Pyodide assets and a fixed
in-memory file map. Network connections are disabled by document policy.
WebAssembly, Web Crypto, gzip DecompressionStream and blob workers are
required. This is an unsigned offline copy. No gateway, wallet, transaction
submission, introduction, remote revocation or current balance is supplied.
Never substitute this file for the time-limited online field trial.
Actual Safari and the iOS file-opening path require separate verification.
