# AURARCHY Ω · R3.8 · Disposable TEST

This opt-in companion reads the unmodified R3.8 installation from #418.
The private design is a reference. No name, report or successful run
confers authority. Nothing here registers a network service.

## Read the history · Lire l’historique

Open AURARCHY.html offline. Choose a block to see the assignments at that
height. Select a decision to read its terms, consenting roles and outcome.
Change the wear estimate to explore the break-even point. The controls
cannot change history, sign or spend. The reader displays an export.
Authenticate it against the replay before relying on it.

Ouvrir AURARCHY.html hors ligne et sélectionner FR. Choisir un bloc pour
voir les missions à cette hauteur. Consulter les modalités, les accords
et le résultat d’une décision. Faire varier le coût de l’usure pour
repérer le seuil de rentabilité. L’interface ne signe rien et ne dépense
rien. Vérifier les données en rejouant l’historique.

## Reproduce privately

Use Python 3.12 and OpenSSL 3.5 from the checkout root. Keep private inputs,
keys and all outputs outside Git and CI. Use absolute paths and a fresh
output directory. The small experiment tests require no private inputs.

```sh
s=research/restoration_trial
python -B "$s/test_aur_cases.py"
sh "$s/aur_offline.sh" "$archive" "$proposal" "$wheel" "$dest"
```

Supply the exact R3.8 review ZIP, English design PDF and installed R3.8
wheel. To rebuild the latter from the pinned RC9 input, use the build
step in [offline38.sh](offline38.sh). The runner checks the R3.8 binder,
the PDF and wheel digests and every installed wheel member. The signed
TEST origin binds these references and both additional execution modules
through companion.json. Fresh keys produce different origins and tips.
Compare the decisions, balances and refusal reasons across runs.

For a transferred history, authenticate the origin independently. Check the
file commitments, then use that origin as the argument to the separate
reader. Native replay recomputes state roots and receipts. The standalone
reader checks this fixture's signatures, chain, approvals, transitions,
selected decision terms, assignments and accounting using OpenSSL. It does
not implement arbitrary constitutional adjudication. Refused proposals are
runner observations outside the certified chain. Reproduce them with a
fresh run.

```sh
s="$PWD/research/restoration_trial"
cd "$dest"
python -I "$s/aur_audit.py" "$origin"
PYTHONPATH="$PWD/site:$s" python -BP "$s/aur_run.py" replay "$wheel" "$PWD/history"
python -I "$s/aur_view.py" "$PWD"
```

## What changes

* The inherited A27 history starts without Governors. Pure additive seats
  need no incumbent vote. A readiness certificate closes founding authority
  permanently. Four of five seats are required after the fifth enrollment.
* A signed assignment replaces one seat's advisory portfolio prospectively.
  The fixture treats these changes in duties as material. The Founder,
  affected holder, independent reviewers and Governors sign the same terms.
  Personal acceptance cannot count as a vote. Recusal leaves the denominator
  intact. The incumbent voluntarily releases a mission before reassignment.
  A28 separately handles establishment, enrollment and activation of a
  genuine capability. No mission count determines a threshold.
* A class C research decision selects relevant leads. One funded, expiring
  permission covers exactly one synthetic comparison. The inventor abstains.
  Changing a lead, electorate or bound owner policy releases the unused
  reservation. Expiry is processed on the next certified step. A veto stops
  covered execution. Suspension or principal revocation ends an unused grant.
  Owners retain independent transfers. Accrued claims survive portfolio changes.
* The deterministic agent can run only the approved calculation and recommend
  a review method. The case records the unfavorable result and recognizes no
  asset. A separate technical decision allows sharing evidence while retaining
  independent judgments. It changes no effective power. Serial operations
  use equal weights in this model. No field time or market price was measured.

## Qualification boundary

One operator controls all disposable fixtures. Separate signatures and a
second implementation test protocol behavior. Real independence, competence,
beneficial control, owner title, off-chain consent, legal process, succession,
external delivery, field recovery and open-ended AI behavior remain unproven.
Only voluntary portfolio changes are implemented here. Removal, constitutional
changes, real assets and other unadmitted operations have no companion route.
Existing R3.8 obligations, adverse findings and all formal holds stand.
No adoption, actual appointment, LIGHT change or commissioning decision.

## Optional second origin

To check mandate invalidation independently of the solar settlement, start
from the checkout root after the private installation. Use a fresh absolute
path for the second history. Preserve the permissions on both directories.

```sh
umask 077
s="$PWD/research/restoration_trial"
export PYTHONPATH="$dest/site:$s"
python -BP "$s/aur_boundaries.py" run "$other"
python -BP "$s/aur_boundaries.py" replay "$other"
```

An unrelated mission addition leaves a permitted simulation available.
Retiring a relevant lead, adding a sixth Governor or rotating the principal's
policy returns the unused reservation. A stale four-vote authorization fails
against six seats. This run shares the founding fixture with the first run.
Never add their balances or count the common checks twice.
