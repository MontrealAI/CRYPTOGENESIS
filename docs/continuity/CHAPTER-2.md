# The Continuity Proof ∞ · La preuve de continuité ∞

## What this chapter can establish

Seven historical TEST blocks on one host. The first certificate and chain are pinned.
Height 4 includes the original payment. Height 5 is authorized by the pre-change
roster. E takes D’s seat and signs the payment at 6. The terminal checkpoint is at 7.
The archive records the interrupted acknowledgement. Certificates cannot prove
that an outage happened, that an administrator retired a process or that two
people independently operated equipment.

The page checks the byte length and SHA-256 before reading any ZIP member.
It then checks the profile, historical witness statements at issuance, block
links, quorum certificates, handover, transaction identities and inclusion
receipts. No freshness assertion. The independent Linux path replays balances
and fees from the same archive. Both require trusted pins. Compare them against
a separately retained copy of the [evidence record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7726940421).
The original 41-block chapter has separate evidence and permanent links.

## Portée et reprise

Sept blocs TEST archivés, sur un seul hôte. Le paiement au bloc 4 précède
la relève de D par E au bloc 5. E signe le paiement au bloc 6. Le navigateur
contrôle l’archive, les signatures historiques, les certificats et les reçus.
Pour recalculer les soldes et les frais, suivez les commandes de la page française
dans un dossier vide. Le premier exemple de six blocs fourni avec le nœud est
distinct. La dernière commande doit confirmer sept blocs et 10 000 TEST.

Il n’y a ni accès public au portefeuille, ni inscription des validateurs.
La vérification locale ne prouve ni l’indépendance des opérateurs ni l’état
actuel du réseau. La prochaine étape exige une autorisation et cinq machines
sous administrations distinctes.

## Reproduce the site and verifier

The existing Pages build reads only the allowlisted chapter assets. The six
numbered source pieces accommodate repository transfer limits. They are the
unchanged unsigned NODE r2 ZIP in order, checked as one file before staging.
No visitor needs to join pieces. No service or package installer runs on Pages.

From the repository root with the same immutable sources as the Explorer job,
use a new output directory outside the checkout. Browser checks use Python
Playwright (tested with 1.62.0) and Chromium (158.0.8127.0). Set CHROMIUM to
a local executable when needed. Serve from localhost or HTTPS, with workers
and DecompressionStream deflate-raw support. An unsupported browser should
offer local replay or report a failed check.

```bash
python3 scripts/stage_public_explorer.py --output ../site
python3 tests/continuity_journey.py ../site
python3 -m http.server 8080 --bind 127.0.0.1 --directory ../site
```

The worker is a static build. To reproduce it, use the exact #197 source
3d49d794b4e1c2559652bfdaeede2ff63ab0ae67 in a second checkout (WALLET).
Set SOFTWARE to the absolute path of the
[unsigned f1451c5 artifact](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49353825547/artifacts/16789633410)
with SHA-256 bd169d00519f657dc831eba16ab9d5940a71ce0870384da8d0dd956c41141550.
The preparation script checks the artifact and installs the locked adapter
dependencies. The chapter build extracts only the roster function from the
wallet. Inputs and output are pinned. The Pages job needs no artifact access.

```bash
set -eu
work=$(mktemp -d)
test "$(git -C "$WALLET" rev-parse HEAD)" = 3d49d794b4e1c2559652bfdaeede2ff63ab0ae67
(cd "$WALLET/research/genesis_test" && bash prepare.sh "$SOFTWARE" "$work/runtime")
python3 docs/continuity/source/build.py "$WALLET/research/genesis_test/community/app.mjs" "$work/runtime/browser"
sha256sum docs/continuity/check-h7.js
```

Expected worker SHA-256 is 650dfa07876702f4161fa080f3803b0da25880b0a4a888826759e6d737621788.
The proof ZIP includes before.json, change.json, after.json and the replay
helper. The NODE kit is pinned to 11bfd651b736aa95f35ba469641e29e58532a464.
Keep the chapter URLs, scripts, digests and bundles together on later updates.

## First-time readback · Première utilisation

Start on the matching homepage. Without coaching, verify a receipt, save it,
verify the saved copy and explain what changed, what stayed intact and which
checks you performed. Could you send a live payment today? Where did you hesitate?

Depuis la page d’accueil, vérifiez un reçu sans aide. Enregistrez la preuve,
puis vérifiez la copie. Qu’est-ce qui a changé ? Qu’est-ce qui est resté intact ?
Qu’avez-vous vérifié vous-même ? Pouvez-vous payer en direct ? Où avez-vous hésité ?

With consent, record attempts, completed checks, saved-copy checks and accurate
explanations separately, by language. Missing feedback stays unknown. Record
confusion even after success. No identifiers, telemetry or inferred human counts.
Credit a confirmed replay, recovery, operating contribution or discrepancy
only if requested. Share public evidence only.

For the independent chapter retain the original checkpoint before the first
payment. Keep the signed identity through any interruption. Preserve the
prior-roster handover and incoming signature, both payment receipts, original
and recovered hashes and signer-free replay on one history. Include failed
attempts. Obtain each contributor’s consent before publishing their account.
Keep a future funded Job proof separate until independent acceptance and
exactly-once settlement are reproducible.
