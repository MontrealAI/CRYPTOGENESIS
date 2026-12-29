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

## Separate forward correction experiment

The optional `--forward32` build is a different disposable installation with its own profile, application and origins. See the end of `offline32.sh`. It exercises one proposed procedure under synthetic facts. It cannot retrofit a prior mandate onto an existing history. It creates no real tribunal or authority.

* An active initial holder, the dedicated replacement credential, governors, validators, reviewers and every enrolled owner and operator sign a narrow mandate before the event. Only the designated primary death accession is in scope. The trial does not infer invalidity from key loss.
* A community request after certification brings no power or hold. An independent identity panel authenticates intake. A separate assignment requires hearing, identity, governor and reviewer approvals. The synthetic record assumes notice, access to evidence and actual independent human judgment. Approval keys cannot establish those facts.
* Distinct enrolled hearing and appeal panels decide. Disagreement holds. Matching invalidity findings require ratification by the dedicated holder credential, the independent resolution forum, identity panel, full existing consent groups and governing quorums over the exact fresh book commitment. Execution requires renewed possession, governor quorum and every incoming acceptance. Every block independently requires finality. All four-seat quorum groups require three. No signature from the disputed successor or original office key is used after the accession. The separate personal account must still authorize its own consent.
* The narrow experiment requires unchanged bodies and revision, time inside the short review window and execution on the following height. Missed execution, conflict, disputed rights, exhaustion or unavailable consent give no fallback appointment. External fact finding, further disposition, other accession events, real common control, coercion, active liabilities beyond the recorded service claim and external custody remain outside this test. The case restores no wallet. Do not reuse the trial as a general recovery procedure.

The two public record directories contain synthetic certificates only. The keyless reader checks the original and superseded office credentials, continued service receipt, all balances and policies, protected veto, coverage, a new veto and the separate disagreement outcome. The trial deliberately retains the erroneous accession in history.

## Private R3.4 review

Use an offline disposable environment with the same dependencies as the installed recovery workflow.
From a clean checkout run `sh research/restoration_trial/private34.sh BASE_WHEEL PRIVATE_ARCHIVE EXPECTED_SHA256 NEW_DIRECTORY`
with absolute paths outside the checkout. Use the RC9 wheel pinned by build.py and a trusted external digest.
Do not upload inputs or outputs. Fresh randomness changes the three origins and signatures on every run.
Compare the wheel digests, instrument pairs and installed application fingerprints separately.
The minimum pin now identifies the prior unified register and scope identifies the current revision record.
Private binding checks the complete included predecessor manifest and all carried case rows.
The inherited procedures are disposable TEST simulations. Neither the embedded terms digest nor a valid
TEST signature proves a real mandate, independent control, field custody or adoption.

Run `python research/restoration_trial/checks34.py` for standalone accounting and ordering checks.
Run `python research/restoration_trial/ordering34.py` for matched samples. The assumed independent
routes, urgent class and tie seed are exogenous. A third arrival among four determines visibility.
Two suppressing routes can hide requests. A verifier compares proposals before certification only.
The model cannot prove receipt truth, independence, confidential ordering or realized extraction.
A fixed 32-slot simulated block is a workload parameter. No operational limit is introduced.

The shadow book is a local reference calculation using an externally supplied fixture allow-list.
It serializes shared-file exposure, counters replay within one origin, reconciles claims against fixed
backing and accounts fees against scope separately. It does not sign, escrow native value, verify
external facts, establish evaluator independence, fence database copies or grant downstream permission.
No authority can be inferred from the simulation. No deployment, change to LIGHT or financial use.

### RC9 base after #413

The installed wheel includes qualification/prague/developer Python modules. The #413 merge
changed rpc.py and added portability.py, stream.py, test_batch.py and the four extended
Python drivers. The new base is pinned to
`785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa`.
All generated distributions have a distinct kit413 local version. Use the builder at
634d3a1f5d3cd0a6250ffcb6f18d2878e8856a32 only to reproduce the earlier base.
Never substitute either build or reuse the other application's origin.
### R3.5 private research profiles

Run from a clean checkout with the installation environment above. Keep
private inputs, origins, evidence and output outside the repository.
Use a fresh absolute directory for each run.

```sh
python -B research/genesis_test/constitutional_testnet/build_installed.py "$work/base"
sh research/restoration_trial/private35.sh "$work"/base/*.whl "$archive" "$pin" "$work/out"
```

The archive digest must match the assigned review. The old qualification
path stays available. The private matrix expands the supplied case groups,
preserves their original labels and lists literal schedule references.
An empty reference set may indicate a contextual schedule. No row is
approved by inspection. The two profiles require separate synthetic
origins. Four replay readers cover five histories. Run the observer's
historical sample separately from this experiment.

See [study35.md](study35.md) for workload and limitations. Ordering labels,
timestamps, priority and bids are research inputs. The signed queue uses
an actual current-nonce journal. Neither rank experiment proves censorship,
market fairness or an admitted priority exception. The extra replay process
is under the same administration and shares native implementation code.

[Comparative register](lessons35.psv) entries are review hypotheses for
the isolated R3.5 profile. Each names an incumbent or deliberately excluded
mechanism, alternative, workload, safety criterion and residual gap.
Run `PYTHONPATH=. python -B research/restoration_trial/learn35.py "$records" [prior_digest]`
after material changes. Keep prior digests externally. CI exercises intake
and refusal controls. CRYPTOGENESIS stores the records, AUTOGENESIS meters
intake, the CIVILIZATION discovery helper fingerprints relevant files and
the FRONTIER adapter supplies the upstream identity. No upstream adoption,
external review, automatic incident feed or deployed evolution is implied.
The cost comparator is a conservative research filter. Its inputs require
external substantiation. No metric, role label or record can approve
activation. Preserve old receipts, balances, obligations, recovery, title,
Founder protections and supply through an admitted predecessor procedure.

### R3.6 private review and Q16 controls

Use the integrated base built above, the assigned archive, its out-of-band
digest and a fresh absolute output directory outside Git. Keep every
output private. The two generated TEST profiles verify different synthetic
histories. Do not use either to replace an existing operator or history.

```sh
sh research/restoration_trial/private36.sh "$work"/base/*.whl "$archive" "$pin" "$work/out"
# Optional separate Linux compute fixture with the project's pinned Wasmtime
PYTHONPATH=. python -B research/restoration_trial/assets36.py >"$work/out/assets.json"
# Disposable developer extension with eth-hash and Wasmtime installed
sh research/restoration_trial/kit36.sh "$work"/out/review/*.whl
```

* The binder and installation reader check exact review bytes, inherited
  material, two distribution trees, six origins and the dual instrument
  commitments. Signer-free readers reconstruct 33, 10, 13, 81, 30 and 2
  blocks. Same operator and implementation family. No real operator
  mandate, admission, independent administration or adoption is inferred.
* The two-block test preserves one authorized unpaid envelope through
  replacement of its local journal. It checks custody, governor approval,
  mandate, duplicate recovery and every balance including validator fees.
  It is neither protocol succession nor proof of exclusive custody.
* The separate compute experiment commits the source of a receipt checker,
  tests revocable service rights and an optional priced licence. Fees exist
  in both arms. The fixed off-chain checker validates arithmetic only.
  No external title, legal classification or commercial outcome follows.
* Q16 extends A24 with matched alternatives and negative comparisons.
  Use the existing standing decision for unchanged work. On material change
  require complete evidence before referring an improvement. Missing costs,
  disputed effects or new obligations cannot justify substitution. Inputs
  here are synthetic. No permission or automatic upgrade is emitted.
* The shadow book serializes clones sharing one database. A reviewed
  principal, fee and downstream amount are reserved together. A final
  remedy can pay accrued amounts after revocation. No external signing,
  network-wide budget enforcement, copied-database protection or real
  consent is represented. The sole controller and LIGHT remain untouched.
* The isolated developer kit supplies the exact missing ERC-1155 plan to
  a disposable install. The unextended wheel remains unchanged. Four RPC
  tests cover batch boundaries only. Route independence, sustained service
  and complete costs remain unmeasured.
