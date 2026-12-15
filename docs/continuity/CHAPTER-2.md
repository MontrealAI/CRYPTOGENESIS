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

## Take the proof with you · Emportez la preuve

The v1 export is limited to the archived h4 transaction. No live wallet can
export a general-purpose v1 receipt. There is no automated upload. Sharing
reveals the entire seven-block TEST history, including public account IDs,
public verification keys, payments, fees, heights, times, certificates and
witness approvals. The data-only ZIP excludes the initial checkpoint file,
recovery data, operator logs, signing secrets and executable code.

Save the verifier and checkpoint from a trusted source before relying on the
receipt. Use an authenticated copy of the GitHub evidence record, pinned commit
or a previously retained digest. A sender who supplies a new verifier and new
pins could change what “verified” means. A digest on the same page alone does
not establish independent trust. The h1 file is the canonical checkpoint
without the trailing LF. Its hash is the previously published h1 commitment.
The verifier requires that separate input and checks witness signatures at
historical issue times against the fixed profile. It accepts one exact ZIP
digest before processing any offsets and verifies each manifest member.
A different valid ZIP encoding also fails this version. This choice limits
v1 to this archive. Never change the expected pin to make an unknown file pass.

Téléchargez séparément le vérificateur et le point de contrôle. Comparez leurs
empreintes avec une référence authentifiée et conservée à part. N’acceptez pas
de nouvelles empreintes proposées uniquement par l’expéditeur. Ouvrez le HTML
en local, même hors connexion, puis sélectionnez le JSON et le ZIP sans le
décompresser. Seul l’historique TEST archivé est vérifié. Le ZIP révèle les
adresses publiques, montants, frais, heures, clés publiques et signatures de
l’essai complet. Il ne contient ni code de récupération ni clé privée.

The source checkout can reproduce the ZIP even when Pages is gone.
For a separate checkpoint source, use docs/continuity/SOVEREIGN-TEST-h1.json
from the pinned Git revision after comparing the historical h1 pin below.

```bash
set -eu
python3 scripts/portable_test.py ../saved
cp docs/continuity/{SOVEREIGN-Verify-h7-v1.html,replay-h7-v1.py} ../saved/
cd ../saved
sha256sum -c <<'SUMS'
464c929f59d206f8088e0bb8ecc79d603b9618734180b1e9d860c4bbc5775e14  SOVEREIGN-TEST-h7-v1.zip
89ef04df7478db6be467184225c595a666880a8887a625aa695e1a0cd3630066  SOVEREIGN-TEST-h1.json
9d4bf9a8ccd81961c83a00fc9c5219fda54b2b8e2433842678c8e1b4f28e461c  SOVEREIGN-Verify-h7-v1.html
85000236626ff3a6181c4458ee624227778026ecf807d4a5bb2e92f118d22624  replay-h7-v1.py
SUMS
# With an independently installed, checked NODE r2 at $NODE
"$NODE/env/bin/python" -IB replay-h7-v1.py "$NODE" SOVEREIGN-TEST-h7-v1.zip SOVEREIGN-TEST-h1.json
```

To regenerate the HTML and replay helper, use the two inputs to build.py above
with source/offline.py instead. Use the original 3d49d79 wallet source even
after #197 advances. The separate Linux helper uses the exact historical
replay logic and the installed r2 node. A cold reopen and archive replay must
agree on the state root, original receipts, replacement and 10,000 TEST.
The local HTML requires a browser that supports local scripts, file selection,
BigInt and blob workers. Test a saved copy on the intended device before
depending on it. No network or browser extension is required.

## Physical phone readback · Mesures sur téléphone

After qualification access is authorized, use a fresh profile on the intended
ordinary phone over cellular. Record only aggregate measurements with consent.
For each case record start and end heights, checkpoint, elapsed time to a
verified result, response bytes transferred, local proof bytes read, idle and
peak browser process memory and the measurement method. Do not export network
logs, addresses, account data, recovery words or device identifiers.

1. Empty storage. Measure first verified balance through the current head.
2. Close the wallet, let the network advance and reopen the same wallet.
   Measure from its retained checkpoint through the new certified head.
3. Reopen the original receipt after the handover, then repeat offline
   from saved files with both endpoints unavailable. Confirm no requests.
4. Compare each result with signer-free replay of the identical history.
   Keep failed runs and missing measurements explicit. Screen emulation and
   desktop heap statistics cannot supply phone measurements.

The current wallet rebuilds membership from genesis and fetches up to four
certified blocks per page. The retained witness is a rollback floor, not
a way to skip certificate verification. If growth harms real use, compare
an authenticated prefix with full replay, preserving the chain, roster, epoch,
prior checkpoint and continuity of transitions. Reject divergent prefixes.
This measurement is independent of the founding release.
