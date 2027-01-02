# Three disposable TEST histories · Trois historiques TEST éphémères

**HOLD.** Two #425 runs and one #426 run agree through height 13 after
normalization. **Four signed proposals differ** for the next block. This
experiment compares the two derived TEST cores. Financial parity is untested.

**EN** · At the same normalized height 13, with fresh, corresponding signers,
the builder can pay a visitor, sponsor a new account and write to a deployed
contract in the #425 core. The appointed seat can complete the reviewed
handoff. The #426 continuation guard refuses all four proposals. Its visitor
payment rule is part of native admission. The SDK alone still predicts a
successful contract write. [The read-only check](admission.py) now evaluates
the exact signed envelope against the proposal rules as a separate step.

**FR** · À la hauteur 13, une fois les états normalisés, les quatre
propositions signées ci-dessous sont recevables dans le moteur #425 et
refusées dans le moteur #426. La simulation du contrat prédit pourtant un
succès dans les deux cas. [Le contrôle en lecture seule](admission.py)
vérifie séparément la recevabilité native de l’enveloppe signée. La parité
financière reste à démontrer.

| Proposal at height 14 / Proposition à la hauteur 14 | #425 X | #426 Y |
| --- | --- | --- |
| Appointment with review, consent and readiness / Nomination avec examen, consentement et preuve de disponibilité | Valid, finalized / Valide, finalisée | Refused / Refusée |
| Builder to visitor / Créateur vers visiteur | Valid / Valide | Refused / Refusée |
| Sponsored enrollment / Inscription financée | Valid / Valide | Refused / Refusée |
| Osaka write after deployment / Écriture Osaka après déploiement | Valid / Valide | Refused / Refusée |

## Read the result · Interpréter le résultat

- **EN** · [The result](result.json) separates proposal validity from finality.
  Only one candidate at a height receives validator signatures. These are
  in-memory Ledger fixtures under common administration. They do not open
  any network. Each has new dual-PQ keys, fresh identifiers, the RC9 wheel
  and one of the two pinned derived cores. Each block has three of four
  validator votes and two of three witness proofs. Replay starts from
  scratch after the signing map is cleared. The height-13 signed transfer
  appears once, with no resubmission. No public TEST-Y records are used.
- **FR** · [Le résultat](result.json) distingue recevabilité et finalité.
  Une seule proposition par hauteur reçoit les signatures des validateurs.
  Chaque essai utilise des clés post-quantiques distinctes, une identité
  éphémère, le paquet RC9 et un des deux moteurs dérivés. Les essais en
  mémoire relèvent d’une administration commune. Chaque bloc réunit trois
  voix sur quatre et deux témoins sur trois. La relecture retrouve une seule
  fois le paiement de hauteur 13 sans le renvoyer. Le réseau existant et
  ses archives restent intacts.
- **EN** · At every height, the test commits to the entire state after
  verifying and mapping policy keys to roles and algorithms, mapping each
  Compute receipt ID to the height of its unique signed envelope, and
  replacing the checked network, build, descriptor evidence, build nomination
  and prior mandate digest with typed references. Both build pins remain
  in the report. Every raw root must match its own replay and be distinct
  across the fixtures. The normalized hashes are comparisons, never ledger
  identifiers. The five opening balances use nine decimal places. Supply
  includes locked Compute assets and remains 10¹⁸ atoms. The SDK previews
  the H5 and H14 writes independently from native admission. The H5 owner
  proposal root must equal its certified result. The wrong signer fails.
- **FR** · Pour chaque hauteur, l’essai vérifie les clés de chaque rôle et
  les identifiants des reçus avant de les remplacer par des références
  comparables. Il contrôle aussi les références propres au réseau, à la
  version et au mandat. Le hachage couvre l’état normalisé complet. Chaque
  racine originale doit correspondre à sa propre relecture. La somme des
  cinq allocations reste de 10¹⁸ atomes en incluant les soldes immobilisés.
  À la hauteur 5, seule la signature du titulaire permet l’écriture et
  la racine proposée doit correspondre à celle du bloc certifié.
- **EN** · In X, the test's one-seat opening is a fixture. The consent,
  separate reviewer signature and readiness proof are required. The
  founding mandate retires at H14, the first ordinary approval follows at
  H15, then a payment, sponsored enrollment, prepared account recovery,
  rekey and successful payment through H20. The obsolete key is refused.
  The four institutional reserves have zero spending mandates. A rejected
  debit cannot qualify a lawful funded one. No independent organizations,
  simultaneous loss of all authorities, multi-host fencing, network service,
  adoption, production runtime or financial effects are established.
- **FR** · Dans X, le siège unique est une hypothèse d’essai. Le mandat
  prend fin à la hauteur 14. Le vote ordinaire suit à la hauteur 15. Les
  opérations suivantes vérifient l’inscription, la récupération préparée
  et un paiement après remplacement des clés. L’ancienne clé est refusée.
  Le plafond des quatre réserves institutionnelles est nul. Aucun débit
  financé, cumul de pertes d’autorité, contrôle indépendant sur plusieurs
  hôtes, service public, acte d’adoption ni effet financier n’est qualifié.

## Signed preflight · Contrôle préalable signé

**EN** · Use `inspect_compute(chain, signed_item)` in the corresponding
verified TEST runtime on a stationary ledger. It creates fresh, uncached
copies, simulates the body, checks native admission and, if admitted,
re-executes the proposal. It compares the exact signed bytes, parent and
proposed root. Any exception means the check is unavailable. A
`PROPOSAL_VALID` result grants no permission and guarantees no execution,
inclusion or finality. The utility has no submission path. Existing wallets,
validators and SDKs are unchanged.

**FR** · Utilisez `inspect_compute(chain, signed_item)` dans le moteur TEST
vérifié sur un état stable. Le contrôle simule le corps, vérifie la
proposition puis la réexécute sur une copie distincte si elle est recevable.
Toute erreur rend le contrôle indisponible. Le résultat `PROPOSAL_VALID`
ne confère aucun droit et ne garantit ni exécution, ni inclusion, ni
finalité. Aucun envoi possible. Les portefeuilles, les validateurs et le
SDK existants restent inchangés.

## Reproduce · Reproduire

**EN** · From a clean checkout containing this directory and the original
pinned #429 inputs, use Linux x86-64, Python 3.12.16, OpenSSL 3.5.10,
libsodium and libseccomp. The preparation downloads hash-locked wheels.
The comparison runs locally without a browser, service, custody files,
cloud access or an operator. Exit **3** and matching JSON reproduce the
HOLD. Any other exit or difference requires investigation. OpenSSL version
text is part of the report. Use `--jobs 3` for parallel runs if desired.

**FR** · À partir d’un dépôt propre avec ce dossier et les entrées d’origine
de #429, utilisez Linux x86-64, Python 3.12.16, OpenSSL 3.5.10, libsodium et
libseccomp. La préparation télécharge les dépendances vérifiées. La
comparaison s’exécute localement. Le code **3** et un fichier JSON identique
confirment le blocage observé. Toute différence doit être examinée.
La version OpenSSL figure dans le rapport.

```bash
set -euo pipefail
umask 077
d=$(mktemp -d)
q=research/genesis_test/constitutional_testnet
n=research/parity/native
python3.12 -Im venv "$d/builder"
py="$d/builder/bin/python"
"$py" -Im pip install --only-binary=:all: --no-deps --require-hashes -r "$q/requirements-build.txt"
"$py" -B "$q/build_installed.py" "$d/wheels"
printf '%s\n' 'cryptography==51.0.0 --hash=sha256:f757462a434cacd8ce84f669b6ff375bf4dcf15588bbba66fa8fd0ddb8b6483d' > "$d/aes.txt"
for lock in "$q"/compute/*-linux-x64.txt "$d/aes.txt"; do
  "$py" -Im pip download --only-binary=:all: --no-deps --require-hashes -d "$d/cache" -r "$lock"
done
"$py" -IB "$q/compute/install_compute.py" "$d"/wheels/*.whl "$d/cache" "$d/runtime"
"$py" -Im pip --python "$d/runtime/bin/python3" install --no-index --find-links="$d/cache" --only-binary=:all: --no-deps --no-compile --require-hashes -r "$d/aes.txt"
rc=0
"$py" -IB "$n/run.py" --wheel "$d"/wheels/*.whl --runtime "$d/runtime" > "$d/observed.json" || rc=$?
test "$rc" = 3
cmp "$d/observed.json" "$n/result.json"
```
