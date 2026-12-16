# SOVEREIGN Ω · Single-host TEST

The signing session for the [first room](evidence/room5.json) ended at block 5. A browser target crashed during a heartbeat while a separate qualification workload ran on the same machine. Cause unconfirmed. The relay closed writes. Four seats shared one host and three signed the last receipt. No usable clean handoff exists. The public session, account history and receipts stay bound to their original digest. No balance import or automatic migration.

**Salle TEST en lecture seule.** La signature a pris fin au bloc 5. Les reçus restent vérifiables. Une nouvelle chaîne devra porter sa propre identité. Aucune migration automatique des soldes ou des portefeuilles. Les unités TEST n’ont aucune valeur monétaire.

## Rebuild and check the reader

Use the [live prerequisites](../README.md) with Python 3.12, Wasmtime 51.0.0 and an unoptimized interpreter. Work from the parent live directory. SITE is a clean staging checkout with the original hosting manifest and BUCKET binding. Build only into an empty scratch destination. The published reader has no owner credential, wallet submission route, or signing worker kit.

~~~sh
export PYTHONPATH="$PWD:$PWD/..:$PWD/../../web:$(git rev-parse --show-toplevel)"
python community/preserve.py
python standing/assemble.py "$D/base"
python community/preserve.py "$D/base" "$SITE"
cmp community/evidence/reader.json "$SITE/build.json"
node --check "$SITE/dist/client/watch.js"
node --check "$SITE/dist/server/index.js"
~~~

The [compressed proof](evidence/room5.json.xz) contains the public session and all 17 raw objects needed by the last receipt. Reconstruction authenticates the original session and first witness, verifies five certificates and settlements, and derives every intermediate root. Compare the final CID, tip and settlement against [cold readback](evidence/cold.json). The complete set of 21 objects was pinned and checked in a separate Helia process. The fallback in the public reader uses static CID-checked copies when the primary store fails. Both served paths share a hosting account. Independent ongoing IPFS retention remains unqualified.

The GitHub Pages build adds a bilingual TEST entry to the existing hero, linking to the exact closed room and receipt. It leaves the archived Explorer snapshot and other releases untouched. Check both languages using the existing Explorer workflow. Only main deploys Pages. Keep the read-only status until a new, distinct deployment passes participant and restart checks. Leave the historical links in place after promotion.
