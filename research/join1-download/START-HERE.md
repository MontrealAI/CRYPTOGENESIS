# SOVEREIGN Ω ∞ · START HERE / COMMENCER ICI

**Valueless TEST only · Essai sans valeur monétaire.** This download opens historical receipts. No account or wallet needed. It cannot start a live chain. The validator package is pending an installed two-boot test. No public endpoint or real SOV. These archives have different origins. Never combine their histories.

**Pour consulter un reçu** sur Linux x86-64, téléchargez le ZIP Website et SHA256SUMS dans un nouveau dossier. Utilisez Python 3.12 avec venv, unzip et Chromium. Suivez les commandes ci-dessous. Choisissez FR. Les liens imprimés restent sur votre machine. Arrêtez la consultation avec Ctrl+C. Aucun portefeuille, validateur ou service public. Ne fusionnez jamais les historiques.

## Open the preview

Download Website and SHA256SUMS together. On Linux x86-64 with Python 3.12, venv, unzip and a current Chromium browser, run in a new directory. Installation of the dependencies needs Internet access. Keep the terminal open. Select EN or FR. Ctrl+C stops the preview.

~~~sh
set -e
grep '  SOVEREIGN-TEST-Website-r1.zip$' SHA256SUMS | sha256sum -c -
unzip -q SOVEREIGN-TEST-Website-r1.zip -d Website
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install aiohttp==3.14.5 cryptography==50.0.0
cd Website
sha256sum --quiet -c SHA256SUMS
python preview.py
~~~

Receipt 7 opens automatically. Terminal links 3, 5 and 7 use a temporary local directory authority, valid up to six hours. The stored proofs do not expire. Reopen with the same command. The wallet checks the archived history in the browser. A paused live view is expected. Do not publish a localhost URL, overwrite a website, or replace an existing wallet.

## Choose your role / Choisir son rôle

All commands below start in the corresponding newly extracted ZIP. Verify SHA256SUMS inside each first. Use separate directories. Bind only to loopback. Never mount signing or wallet storage.

| ZIP | Host and requirements | What it can write / Écriture |
|---|---|---|
| Website r1 | Linux x86-64 preview as above, loopback ports 8860–8862 | Local temporary files and browser storage. Preview cannot submit. Lecture seule sur le réseau. |
| Gateway Node r1 | Linux x86-64, same Python environment. Run python node.py --help. Requires an approved origin and matching room. Use a proof directory for --mirror or an existing public intake spool for --gateway. | All roles off by default. Only --gateway can queue TEST requests. No vote or ledger write. Dépôt de demandes uniquement sur activation. |
| NODE mesh1 | Linux x86-64, Node.js 24.24.0, flock, Python 3.12 as python, OpenSSL 3.5, libsodium, aiohttp 3.14.5, wasmtime 51.0.0, playwright 1.62.0. Bundled JS libraries. | Read-only API. Can reconstruct local manifests, copy and store proofs. No votes or payment submission. Copie et consultation des preuves. |
| Proof Mirror r1 | Linux x86-64, Python environment as for NODE, unzip, xz and tar. Extract core.zip first. | Local proof files only. Pull and serve public objects. No submissions or votes. Conservation locale seulement. |

For the last two kits install libsodium23, OpenSSL 3.5 and util-linux on Debian 13 and run the following in the active Python environment.

~~~sh
python -m pip install wasmtime==51.0.0 playwright==1.62.0
~~~

**NODE** includes a separate 13-block work archive and the 96-block roster archive. Try the following. Open the printed dashboard on this machine and stop with Ctrl+C. See START.md for local backup and restore.

~~~sh
sh node.sh h13 audit
sh node.sh h96 audit
sh node.sh h13 read
~~~

**Proof Mirror** includes the same seven-block preview proofs and an independent 96-block sample. Unpack and verify locally with these commands.

~~~sh
unzip -q core.zip
python accounting.py evidence/room7.json.xz | cmp - evidence/room7.json
tar xf JOIN-1-96-TEST.tar.xz
python -c "import json; a=json.load(open('index.json'))[0]; print(json.dumps({k:a[k] for k in ('height','tip','head','cid','chain','pin')}))" > first.json
python proof_mirror.py audit blocks first.json bafkreiguw54fsd4hiqy2wp3h2oweom6owd3dhbepsk2kpdws3z7qi3e2d4
~~~

**Gateway Node** can serve that audited copy locally. Use the same machine and change only the sibling directory name if needed. This example exposes no intake. Stop with Ctrl+C.

~~~sh
python node.py http://127.0.0.1:8860 archive 8870 --mirror ../Proof-Mirror/blocks
~~~

## Evidence / Résultats

MANIFEST.json identifies each ZIP and its embedded file inventory. SHA256SUMS covers the four downloads, guide and manifest. The release links the exact verification workflow. Digests detect changes. These are unsigned experimental packages. Ignore automatic source archives for installation. Use only the named ZIPs.

Single-machine evidence covers local native replay, interrupted direct NODE recovery and Circuit Relay v2. It does not establish browser TURN, independent hosting, a physical phone trial or physical-host survival. The separate live validator kit remains pending. No availability commitment. Keep original receipts and independent trusted pins. On any mismatch stop, preserve the affected files and verify a fresh copy separately.

**Essais sur une seule machine.** L'accès public, la reprise sur des hôtes indépendants et les essais sur iPhone restent à confirmer. Le validateur est exclu. Conservez les reçus existants et les repères de confiance. En cas d'écart, arrêtez le service et vérifiez une copie distincte.
