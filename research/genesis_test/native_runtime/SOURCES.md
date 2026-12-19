# SOVEREIGN Ω Community TEST · Software notices / Avis relatifs aux logiciels

This software includes the original MONTREAL.AI TEST source at
https://github.com/MontrealAI/CRYPTOGENESIS/tree/f1451c5747db481977bc0b1bf2aac89130108ad7
and a separately measured adapter derived from
https://github.com/MontrealAI/CRYPTOGENESIS/tree/bf264e1505c202a2741acf8bb4a1357f3a539ecf/research/genesis_test.
The wallet licence applies only to the files it lists. No project-wide licence is inferred. The original QR source retains Project Nayuki’s notice in both copies of the core.

The notice index identifies the upstream repository, exact revision, path, byte range and SHA-256 of every included text. The accompanying files contain the verbatim texts. Some upstream documents also refer to components outside this subset. Their inclusion grants no authority to operate a network.

## Native runtime

CPython 3.12.16 uses the isolated Linux x86-64 stripped December 8 build
https://github.com/astral-sh/python-build-standalone/releases/tag/20261208
with development files, pip, interactive add-ons and the Berkeley DB extension omitted. The interpreter, retained library files and extensions are unmodified. The interpreter’s own licence is in python/lib/python3.12/LICENSE.txt. The Python acknowledgements and upstream build dependency notices accompany it.

The default-provider OpenSSL 3.5.10 and libsodium libraries come from the byte-pinned Debian inputs. The separate Debian copyright files, OpenSSL licence and Apache text accompany the archive. System loader, glibc, zlib and zstd remain host prerequisites. DEPENDENCIES.json records the direct ELF linkage and the upstream package metadata.

## Browser runtime

The package contains the unmodified Pyodide 0.27.7 browser runtime and selected upstream extensions. The corresponding source and build recipes for the MPL-2.0 software can be obtained without charge from these repositories.

- Pyodide and its CPython build patches — https://github.com/pyodide/pyodide/tree/8250fdc3dc7bfd587fd8f4cc267e173095c58445
- Hiwire — https://github.com/pyodide/hiwire/tree/6a1e67280a15d929ebeceee54a6358c9c8d5f697
- CPython 3.12.7 — https://github.com/python/cpython/tree/0b05ead877f909b7efe712db758012d9dbece7ce
- Emscripten 3.1.58 — https://github.com/emscripten-core/emscripten/tree/a41843e0860e52c948c1fce20307933c6631c800

The selected extensions include sqlite3, lzma, hashlib, ssl and OpenSSL 1.1.1w. SQLite’s public-domain dedication is included. The OpenSSL Project and Eric Young acknowledgements and terms are reproduced in the browser OpenSSL licence. This product includes software developed by the OpenSSL Project for use in the OpenSSL Toolkit (https://www.openssl.org/). This product includes cryptographic software written by Eric Young (eay@cryptsoft.com).

The bundled browser adapter uses the exact @noble versions in the lock. The text for each is indexed separately. esbuild and its platform binaries are build tools. No npm installation tree or WebSocket package is shipped. The browser bundle, the adapter and its source identifiers are measured separately.

## Français

L’index fournit le dépôt, la révision, le chemin, l’emplacement et l’empreinte SHA-256 de chaque avis. La licence du portefeuille s’applique aux seuls fichiers indiqués. Les licences originales et les sources correspondantes des composants MPL-2.0 figurent ci-dessus. Les copies du noyau natif sont inchangées. Les bibliothèques système restent à la charge de l’hôte. Aucun droit d’activation, de signature ou de mise en service ne découle de cette distribution TEST.
