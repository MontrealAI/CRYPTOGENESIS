# Installed recovery experiment

Run `sh research/restoration_trial/offline.sh` from a clean checkout in the isolated environment defined by .github/workflows/installed-restoration.yml. The public job uses **synthetic document commitments only**. Never send real review materials, identities, custody data or keys to CI.

This produces a separate experimental wheel from the pinned TEST base, verifies the prerequisite research patch, embeds a selected target and installs the result before generating a new disposable history. The replay uses the installed packages without the source checkout on its import path. No change to the stock ledger, existing chains, release designation or authorization.

The test models one first-generation case with prior office and personal owner enrollment. The public envelope uses the office as the subject. A community petition authenticates the sender and recipient panel without an office signature. It neither increments the office nonce nor changes office state. There are separate findings, certifications, appointment-only consents, intervening appeal and resolution, office rekey, and account rekey. The account policy cannot be replaced by office action alone. One unavailable seat remains in each four-seat body. Absence of the required independent authorities or prior consents means hold.

The demonstration includes limited consent records, service units with no monetary rights, three governed decisions in existing adapters and terminal retirement. It does not implement a general claims tribunal, real identity adjudication, a source of independent legal or medical evidence, service settlement, remote custody fencing, general migration, perpetual coverage or a live network. No person is represented by a disposable key. Underlying independent control and clocks are assumed. Hosted success gives no authority to adopt, deploy or spend.

The separate reservation jobs exercise two requesting hosts and four voting hosts under a single CI administration. Each voting job durably selects at most one request per slot and refuses the second after reopening its journal. A final job checks public dual signatures, distinct keys and the 3/4 threshold, including a 2/2 split. Workflow artifact provenance and runner isolation are assumed. This measures reservation exclusion only. It neither wraps the office signing keys nor proves remote copies impossible. The public CI workflow uses no private inputs.

## Successor review binding

The installed recovery job now runs `offline32.sh` with a deterministic mock ZIP, including wrong-edition and inconsistent-register rejection. The earlier `offline.sh` remains available for reproduction. Neither synthetic run verifies a real review package.

On a private offline workstation, set `suite=research/restoration_trial`. Supply an independently pinned archive SHA-256, the local archive and the pinned RC9 TEST wheel. Use a fresh empty destination. Never commit the inputs or output.

```sh
python -B "$suite/bind32.py" "$archive" "$expected" > target.json
python -B "$suite/build.py" --review32 "$base" research/r2_restoration/opening.patch "$archive" dist "$expected"
python -m pip install --no-index --no-deps --no-compile --target site dist/*.whl
PYTHONPATH="$PWD/site:$PWD" R31_OUT="$PWD/history" python -B "$suite/trial.py" > receipt
PYTHONPATH="$PWD/site" python -B "$suite/verify.py" history receipt target.json
```

The external digest selects the exact edition. The builder reads the archive again and derives its own pins. Source pairs use the existing native document scheme. The schedule index hashes compact ASCII-escaped JSON triples of ID, title and raw body. The entire assurance source is also committed. The manifest, presentation, predecessor and source commitments are separate. The scope field is historical. The case register retains all HOLD entries. A11 expands the inherited F11 display label. The F06 description follows the current schedule.

This experiment only changes binding and profile identity. The predecessor procedure and simulation limits above still apply. No wrongful accession remedy or authority is created by loading a new document.
