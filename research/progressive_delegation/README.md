# Founder sovereignty and progressive delegation · isolated TEST

**Scope** — A research extension of the native ledger for Founder review.
Both profiles use disposable keys and valueless TEST. No installed release,
existing state, custody service, live network, founding instrument or activation
path changes. No constitutional or financial authority follows from a run.
The separate full contingency book, real appointments, operator independence,
external evidence, lawful adoption and production parity remain **HOLD**.

**FR** — Le Fondateur choisit quand constituer les institutions et conserve
les pouvoirs expressément réservés. La garde de chaque réserve demeure
distincte de la propriété personnelle. Le premier quorum opérationnel met
fin au mandat fondateur temporaire, sans annuler les droits acquis.
Les deux profils sont des essais isolés sans valeur. Aucun effet sur les
réseaux, les droits ou la mise en service. L'adoption demeure en attente.

## Evidence and authority

The instrument commits to the R3.11 archive, a private unsigned proposal's
four-source manifest, the transition files, founding limits, exact roles and
a fresh origin. The separate private binder verifies the documents. Public CI
has only the two digest pins. Role signatures include domain, predecessor,
height, epoch, capacity and exact action. The native ledger verifies both
ML-DSA-65 and SLH-DSA-SHA2-128f for each signer, and three of four validators
for finality. Stake, style, administrator access and mere possession of
multiple keys are never accepted as a governance vote.

| Certified boundary | Decision maker | Continuing conditions |
| --- | --- | --- |
| Opening | Vincent Boucher alone holds strategic office F and the listed temporary institutional authority B in this model | Zero Governors and no operating office. Separate operators, custody, recovery and reviewer policies. No evidence of actual independence. |
| Partial enrollment | F names each additional Governor | Candidate consent and possession plus three of four reviewers. No existing Governor vote. No collective decision from an incomplete body. |
| Create and assign | F originates each office and holder. B supplies only the listed institutional component, later G | Review and operator assent, incoming acceptance and voluntary outgoing approval for replacement. A title alone cannot spend. |
| Fund a grant | F and B, or F and G | Operator, independent review, payer, service provider and holder. Fixed purpose, payee, fee-inclusive limits, record, duration, exit and cumulative funding. |
| Order and execute | Exact invoice under B or G, then holder and operator | Custody and provider consent plus review. The holder has no subdelegation, renewal or unilateral amendment. A certified receipt establishes the sample earned claim. |
| Pay | Operator with current custody | Exact prior B instruction while valid, otherwise current G on ordinary settlement. Fully reserved earned claims remain payable in priority order, even after holder change or revocation. |
| First readiness | Full opening roster plus actual readiness signatures from more than two thirds, operator and reviewers | Activate G and retire B in one certificate. Void unused permits. A roster alone cannot prove readiness. Early retirement leaves a scoped hold until constitution. |
| Ordinary | G authorizes institutional action. F retains strategy, protected assent, veto and prospective appointment | Changing from four to five seats increases the full-body threshold from three to four. Lost participation cannot reactivate B. |
| Incapacity | No implied F. Pre-enrolled confirmations on exact findings | Before first constitution use both distinct panel quorums. Thereafter require G. Identity, review and event witness still required. No steward payment. |
| Return | Same legitimate holder, with proof of fresh credentials | Each account uses its own backup. The personal account has no dependency on strategic office. Institutional return also requires F and operator. No reset of balances or spent limits. |

The four-seat opening target, test budget of 2,000 atoms, fixed 9-atom
fee, 16-height return window and particular signers are test inputs. They
create no institutional headcount, fee, waiting period or recurring duty.
The fixture restricts the provider and fee collector to receipts. The
personal payment tests a narrow owner-only path, not a general wallet.

## Reproduction

Use the repository root, Linux, Python 3.12, libsodium and OpenSSL 3.5.
Choose a fresh private directory outside the checkout. No archive, key or
network endpoint is needed for the public exercise.

```sh
umask 077
out="$(mktemp -d)/test"
python3 -B -m research.progressive_delegation.run "$out"
sha256sum "$out/results.json"
```

Keep the printed digest separately. Authenticate it and the source before
reliance. Copy only the output and the same source revision to another host.
Use the retained digest as PIN.

```sh
python3 -B -m research.progressive_delegation.verify "$out" "$PIN"
python3 -IB research/progressive_delegation/reader.py "$out/constitutional-test" "$ORIGIN" "$TIP"
```

The last command is optional. Use that history's authenticated pins from
results.json. Its reader uses Python and OpenSSL alone. It rebuilds all
account, role, queue, mandate and recovery fields and checks every state
root, signature, predecessor, receipt and terminal hash. The separate native
replay uses the ledger implementation. A second machine need not possess
any signer or Founder device. Issuer-side refusals are tested before
certification and recorded separately. The receiving host tests changes
to receipts, balances, certificates and the terminal prefix.

## Reconciliation and limits

* [Parity work #432](https://github.com/MontrealAI/CRYPTOGENESIS/pull/432)
  reports a holder-only expansion preview on three ordinary profiles. This
  extension rejects role-only expansion, verifies all required capacities
  during execution, and cross-checks each accepted gross reservation with
  the stock reserve charge predicate. It does not repair the three packages.
* [Restoration work #431](https://github.com/MontrealAI/CRYPTOGENESIS/pull/431)
  tests loss of a previously constituted body. Here the combined history
  begins before any Governor, carries actual claims through handoff and
  simulates simultaneous loss of the office credential and five spend
  policies while G survives. No histories or approval records are spliced.
* Both profiles project the proposed rules through one transition. For
  comparison, distinct public keys become suite and version records, used
  key lists become counts and origin-dependent case commitments become a
  case marker. Each original record is verified before relying on this
  comparison. Matching effects do not qualify the installed production
  ledger, fee distribution, contracts, public wallet or a live service.
* A single fixture operator holds the roles. Eligibility, service completion,
  identity and absence of disputes are stipulated inputs. Independent human
  judgment, contested removal, adjudication, succession, repeated recovery,
  real time, live custody and continuity after loss of every trust anchor
  are unproved. Do not infer rights from this software.
