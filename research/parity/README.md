# TEST–production parity · SOVEREIGN Ω v8.8.8

**HOLD · [Français](README.fr.md)**

Keep the existing origins and every certified block. Do not resubmit an unresolved payment.
There is no qualified, sealed R3.11 production package in this comparison. An action
accepted by all three fixtures can still fail R3.11. No TEST conversion rights, new
financial authority, network startup, operator change or activation follow from this work.

## Decision record

| Observation | Result | Boundary |
| --- | --- | --- |
| Exact proposed R3.11 and lineage | PASS | Private binder covered 205 clauses, 30 schedules and 120 cases. All remain formally on HOLD. |
| [NODE and WALLET](inventory/README.md) | HOLD | Same RC9 wheel, different build paths. The embedded register covers 158 clauses and 10 schedules. The derived validator changes admission. |
| [Three installed profiles](evidence/matched.json) | PASS, scoped | Each had 43 matching observations, 13 certified and replayed blocks, 26 refusals and 8 transfers. All 10¹⁸ atoms accounted for. 72 fee atoms split 49 to the collector and 23 to payees. |
| Class C reserve change | HOLD | All three previewed the holder-only expansion. It was never certified. The separate draft check refused it. |
| [TEST-X and TEST-Y](native/README.md) | HOLD | Three disposable runs matched through H13. Four signed next proposals had different admission results. The SDK predicted a successful contract write that Y refused. |
| [Original TEST-Y history](evidence/checkpoint.json) | PASS, historical | Native replay and public proof agree on 15 blocks. 180 signatures. Five transfers. Two cold H13 reads found the same payment. Unknown IDs remain unresolved. |
| [Same-origin evolution](../../docs/test-y/transition.json) | HOLD | There is no admitted transaction that can change the post-H12 rule. No live freshness claim. |
| [Human and agent journey](participant/README.md) | PASS, separate lab | Browser and SDK paths, two agents, 19 execution receipts, four reverts and restart reconciliation. Different Prague economy and one administration. |
| [Recovery candidate](evidence/recovery431.json) | PASS, separate lab | Fresh private [#431](https://github.com/MontrealAI/CRYPTOGENESIS/pull/431) replay at 9367f12, 52 certificates and five recovered allocations. Four initial Governors. Surviving policies and panels. Simulated time. |
| Combined release and operation | HOLD | No independent custody, replacement-host signing exclusion, complete public service, next-day return or combined Article 18.11 history established. |

[All 16 domains](areas.tsv) · [22 reviewed findings with source lines](inventory/findings.json) · [Case map](cases.txt).
The map groups cases for navigation. Actual links from the source registers remain intact.
The four schedules without source case links are indexed under text without inventing a case.
The inventory covers the exact [#429 integration](https://github.com/MontrealAI/CRYPTOGENESIS/commit/e7dff542e8914a838584ff612ef77c0d77f77ae0).
A separate scan of #430 b774165 found only a browser test and Explorer workflow change.
The scope of the deployed code and every source anchor were unchanged. Candidate lines, aliases,
binaries, external configuration and field behavior still require semantic review.

## Why TEST-Y cannot authorize this transition

[Staging](../genesis_test/constitutional_experiment/serve/stage.py) installs a single-payment guard.
[The actual predicate](../genesis_test/constitutional_experiment/serve/continuity.py) requires a
visitor → builder transfer for exactly the next height, the current nonce, version 1, both
signature families and fee 9. Empty and multiple transactions fail. The observer reproduced
37 other rejected kinds. The one allowed shape cannot change membership, the rule or its
authority. An external decision cannot make a contradictory successor valid under this
predecessor. Keep the original records. Obtain a separate explicit Founder decision before
any different experimental origin. No such action is authorized by this report.

## What is compared

[matched.py](matched.py) installs both exact wheels into fresh private directories, verifies
installed runtime bytes and runs RC9 TEST, the same RC9 code with SOV-labelled fixture inputs,
and stock 3.3.3 with SOV-labelled fixture inputs. Each process generates disposable dual-PQ
keys in memory. No activation files, authority credentials, peer, persistent financial
origin or real asset exist. The four-Governor v2 inputs lack the full charter book.
Ordinary succession and membership evidence cannot stand in for those requirements.

Normalization maps distinct keys and their revocation commitments to role and suite.
The one seat permit and effect are reconstructed and mapped to the reviewed intent.
The complete resulting state is hashed after each observation. No balance, nonce, policy
version, liability, fee carry or roster field is discarded. Exact local certificates replay
from scratch. The per-profile refusal text is retained even where the opening guard differs.
A separate calculation checks every account, including fee allocation. A missing response
is checked locally by envelope ID. Only the separate participant exercise uses a wallet queue.

[The supplemental proposal](mandate/review.py) verifies role-specific native signatures
over a detached context. R3.11 limits the founding reserve exception to TEST. The proposed
scope would let B supply the enumerated institutional component before a functioning
quorum, subject to the controlling instrument, purpose and gross cap. It never supplies
a Governor vote, custody, personal ownership, review, succession, amendment or seal.
The test uses a hypothetical context, no real instrument. Four positive component
checks and 29 refusals were reproduced per profile. This function has no consensus hook.
It cannot establish external facts, certify an appointment, reserve or spend funds,
implement a full book, or discharge other checks. The private bilingual amendment is
pending Founder review. No authority changes. The independent 67-block exact-edition
experiment used only 300 test units and changed from B to G at H8.

## Repeat privately

Use Linux x86-64, Python 3.12.16, Node 24.24.0 and OpenSSL 3.5.10. Use a clean checkout
with the exact #429 object available. Follow [the native setup](native/README.md#reproduce--reproduire)
through the pinned dependency install. Retain its shell variables. The command below
builds the ordinary comparator and runs the core matrix. Keep the original ZIP and all
output outside Git and hosted CI. A correct reproduction exits **3** and writes
matrix.json, crosswalk.csv, the full inventory, normalized transcripts and the isolated
governance evidence. Any error or new behavior requires investigation. This program
has no path to authorize activation. A new candidate requires a new comparison.

```bash
"$py" -B "$q/build_installed.py" --stock "$d/stock"
export PATH="$d/builder/bin:$PATH"
rc=0
"$py" -IB research/parity/qualify.py --wheel "$d"/wheels/*.whl --stock "$d"/stock/*.whl \
  --runtime "$d/runtime" --archive "$R311_ZIP" --out "$d/private" || rc=$?
test "$rc" = 3 && test -s "$d/private/matrix.json"
"$py" -B -m unittest research.parity.test_parity research.parity.inventory.test_scan -v
```

[Participant](participant/README.md) and [combined recovery](evidence/recovery431.json)
have separate reproduction instructions and source pins. They are outside the core command.
The public tests compare retained evidence. They do not run the private archive.
Independent review, lawful adoption, exact financial release comparison, operational
approval and activation remain separate decisions.
