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

## Keep the evidence on independent mirrors · Copies indépendantes

The historical sample starts from [the archived TEST proof](https://github.com/MontrealAI/CRYPTOGENESIS/tree/09c30faf5328b51a20beb132896ab4dae37c2f78/docs/continuity)
and the same h4 payment. Save **only the data ZIP** as the IPFS file. The optional
CAR on each chapter page transports that ZIP. The authenticated checkpoint,
verifier and Linux tool remain separate. No provider, public gateway or account
is required to build or restore a copy. No upload occurs.

| Object | Independent reference to retain |
|---|---|
| UnixFS file CIDv1 | `bafybeihprdjdsgj22ygveqou3wcwcs74gx3wbeqb542j2q4spr3lbi27ym` |
| CAR SHA-256 · 4,815,696 bytes | `0a9914b0f145da8c57edabec7b444ba24620d113af6f3e3b59f4ef6e92a2b47c` |
| Recovered ZIP SHA-256 · 4,813,899 bytes | `464c929f59d206f8088e0bb8ecc79d603b9618734180b1e9d860c4bbc5775e14` |

Compare these pins against an authenticated record held separately from the
mirror. From the reviewed checkout and a new working folder run the following.
The restore command also accepts the exact CAR downloaded from the chapter.

```bash
set -eu
mirror=docs/continuity/source/mirror.py
cid=bafybeihprdjdsgj22ygveqou3wcwcs74gx3wbeqb542j2q4spr3lbi27ym
python3 -IB scripts/portable_test.py ../local
python3 -IB "$mirror" pack ../local/SOVEREIGN-TEST-h7-v1.zip ../copy.car --cid "$cid"
python3 -IB "$mirror" restore ../copy.car ../saved --cid "$cid"
cmp ../saved/SOVEREIGN-TEST-h7-v1.zip ../local/SOVEREIGN-TEST-h7-v1.zip
```

Disconnect. Use the previous offline verification steps with the restored ZIP.
To check balances and fees, use the signer-free replay. A file's CID identifies
bytes only. It establishes no chain authority, current availability or finality.

Le CAR facultatif ne transporte que le ZIP de données. Conservez les empreintes,
le premier point de contrôle et le vérificateur par une voie authentifiée distincte.
La commande de restauration contrôle chaque bloc et rétablit les octets du ZIP.
Hors connexion, vérifiez ce ZIP avec le vérificateur et le point de contrôle déjà
authentifiés. Rejouez le registre pour vérifier les soldes et les frais. Le CID seul
ne confirme ni l’identité de la chaîne, ni sa disponibilité actuelle, ni la finalité.
Aucun envoi automatique. Aucun service payant requis.

### Operator scope · Exploitation

The transport profile uses [CARv1](https://ipld.io/specs/transport/car/carv1/)
and [UnixFS](https://specs.ipfs.tech/unixfs/) with SHA2-256 CIDv1, raw 256 KiB
chunks, links-first DAG-PB, one file level and optional flat directory. No mtime,
modes, executable extraction or dynamic paths. A valid IPFS export can be reordered.
This narrow offline restorer accepts only the exact deterministic CAR here.
If another tool retrieves just the ZIP by CID, use the ZIP hash and offline verifier.

**Wallet distribution is separate and closed.** Only after independent approval
of the exact public assets, obtain a reviewed JSON inventory and its SHA-256 over a
separate authenticated channel. The JSON object has exactly seven fields.
Use `schema` = `sovereign.test.wallet-mirror.v1`, `commit` = reviewed 40-hex wallet
source, plus `origin`, `chain`, `first`, `profile` and the `assets` digest map from the
same approved binding. The allowed files are index.html, fr.html, style.css, app.js,
trust.json and verify-payment.html. Review the files and all embedded public endpoints
before authorizing any public copy. Keep the binding, private routes, operator records,
signing material, backups, browser storage and recovery data out. The CLI checks pins.
It cannot establish who approved them.

```bash
python3 -IB "$mirror" pack "$STATIC" ../wallet.car --wallet "$INVENTORY" --inventory-sha256 "$APPROVED_SHA"
python3 -IB "$mirror" restore ../wallet.car ../recovered --cid "$APPROVED_CID" --wallet "$INVENTORY" --inventory-sha256 "$APPROVED_SHA"
```

Preserve the approved wallet origin during failover. Restoring static assets
cannot move browser checkpoints or pending retries to a new origin. Never enter
a wallet recovery code at an IPFS mirror. A separate wallet CID is required for
each changed asset set.

For an authorized pin exercise, use two independently administered IPFS stores
with documented zero-cost limits. Import and retain the approved root in each.
Isolate the original site and the first store, retrieve by root from the second
on a clean machine, compare every approved hash and verify the payment offline.
Reverse the roles. Record both receipts, actual transfer, storage and owner
acceptances before claiming availability. This checkout makes no pinning claim.

Le portefeuille reste fermé. Les six fichiers publics exigent une approbation
distincte du déploiement et des empreintes. Une copie sur une autre origine ne
reprend ni le point de contrôle du navigateur ni la transaction en attente. Ne
saisissez jamais le code de récupération sur un miroir. Vérifiez chaque copie
depuis une machine vierge, sans le site initial ni l’autre fournisseur. Les deux
hébergements indépendants et leurs limites gratuites restent à confirmer.

## Reproduce the observer download

The public staging kit has no network.json. Keep both the r2 runtime for the
original payment and the r7 observer distribution reproducible offline.
Use the exact source [858c6a7](https://github.com/MontrealAI/CRYPTOGENESIS/commit/858c6a71980a3b09f3f5a5a2556cf3f193f7ff07)
and its pinned wheels to build r7. Compare the complete ZIP against
[the separate record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7739125528).
The delta contains only new or changed entries, including KIT.sha256. The stage
checks both inputs and the exact reconstructed ZIP. From the repository root,
the following reproduces its content from an independently rebuilt r7.zip.

```python
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
base = Path('docs/continuity')
with ZipFile(BytesIO(b''.join(p.read_bytes() for p in sorted((base/'node-r2').glob('part-*'))))) as old, \
        ZipFile('r7.zip') as new, ZipFile(base/'source/node-r7-delta.zip') as delta:
    expected = {n: new.read(n) for n in new.namelist() if n not in old.namelist() or old.read(n) != new.read(n)}
    assert {n: delta.read(n) for n in delta.namelist()} == expected
```
