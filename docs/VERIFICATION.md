# Verification: what is established, and under which assumptions

CRYPTOGENESIS combines executable security tests with an exhaustive finite
model of family authorization, retirement, key availability, and quorum
intersection. These are complementary forms of evidence.

**The finite model is not a cryptographic proof, an independent security audit,
or a proof that the implementation conforms to the model.** It checks every
configuration inside the precisely defined space below. It does not establish
resilience against arbitrary future cryptographic breakthroughs or
superintelligence.

## Reproduce the bounded model

```bash
python -m cryptogenesis modelcheck
python -m unittest tests.test_modelcheck -v
```

The underlying API is independently usable:

```python
import json
from cryptogenesis.modelcheck import run_modelcheck

report = run_modelcheck()
print(json.dumps(report, indent=2))
assert report["all_passed"]
```

The checker uses only the Python standard library. It does not contact a
service, invoke a model, use private keys, or perform cryptographic signing.
The report is deterministic and contains each predicate, its case counts,
its result, and representative counterexamples for the deliberately false
claims used as negative controls.

## The authorization model

The family universe is:

```text
F = {elliptic-curve, lattice, hash-based}
```

The names identify distinct mechanisms in the model. Independence and the
security of each surviving mechanism are assumptions, not conclusions of the
enumeration.

For each configuration:

| Symbol | Meaning |
|---|---|
| `P` | The families registered in the authorization policy; a subset of `F` with size two or three. |
| `t` | The required number of distinct families; an integer from two through the size of `P`. |
| `C` | Compromised families. An attacker can produce any otherwise valid signature from these families. |
| `R` | Retired families. Their signatures contribute nothing to authorization. |
| `L` | Families whose private signing keys the legitimate owner has lost. |
| `S` | A candidate set of valid signature families presented for authorization. |

The abstract verifier accepts exactly when:

```text
S is a subset of P, and |S - R| >= t.
```

An attacker can present only signature sets contained in `C`. An owner can
present only signature sets contained in `P - L`. The checker enumerates all
eight possible `S` sets and looks for an accepted witness for each actor.
It then compares those existential results with the separate cardinality
predicates:

```text
Attacker can authorize  iff  |(P - R) intersect C| >= t.
Owner can authorize     iff  |P - R - L| >= t.
```

Losing an owner's key is not assumed to give that key to the attacker.
Conversely, compromising an algorithm is not assumed to prevent a legitimate
owner from signing with a retained key. Retirement explicitly removes that
family from both actors' accepted authorization sets.

All retirements in this model are assumed already authorized and consistently
applied by verifiers. The model does not prove how governance obtains that
authorization or how a retirement reaches the network.

## Exhaustive coverage and observed results

The implemented model enumerates all five valid policies, all eight
compromise masks, all eight retirement masks, and all eight lost-key masks.
The masks range over `F`, including families outside a smaller policy.

The checked-in checker produced the following counts when executed:

| Coverage | Observed count |
|---|---:|
| Policy configurations | 5 |
| Policy/compromise/retirement/key-loss configurations | 2,560 |
| Candidate signature sets enumerated across those configurations | 20,480 |
| Ordered quorum pairs and Byzantine subsets with at most one Byzantine validator | 80 |
| Ordered quorum pairs and Byzantine subsets with exactly two Byzantine validators | 96 |
| Two-Byzantine configurations allowing conflicting certificates | 12 |

Each signature candidate is evaluated with the selected retirement set and
again with no retirement, to compare the change in authority and availability.
The 20,480 count refers to enumerated candidate sets, not the total number of
function calls or independent cryptographic experiments.

All ten named invariant checks passed, and all five expected negative
controls produced counterexamples. The report also records which cases meet
each conditional predicate's premise; a case with insufficient active keys
can preserve safety while losing availability.

## What the checks establish inside this model

- A policy requiring at least two families rejects forgery through a single
  active family.
- Retired families do not help an attacker satisfy the threshold.
- Retiring families while holding the policy and threshold fixed cannot
  increase an attacker's authorization ability.
- The same retirement cannot improve an owner's signing availability.
- If fewer than `t` registered families remain active, both actors fail to
  authorize. The model never silently lowers the threshold.
- After one known compromised family is retired from a two-of-three policy,
  compromising just one of the two remaining families is still insufficient
  for theft. Both surviving families are now required for owner availability.

That final statement is deliberately narrow. Retirement must happen before
an attacker exploits a later second-family compromise. It does not reverse
an earlier theft, invent a new independent family, restore the original
one-key-loss availability margin, or provide unlimited successive recovery.

## Counterexamples are part of the result

The checker preserves a representative, executable witness for each of these
false claims:

| False claim | Counterexample preserved in the report |
|---|---|
| Two-of-three survives two complete active-family compromises. | Two compromised active families supply the required two signatures. |
| Retiring one family preserves the original one-key-loss availability margin. | With one family retired and one remaining owner's key lost, only one usable family remains. The owner could authorize before retirement and cannot afterward. |
| A threshold-two policy remains available after two of three families retire. | Only one active family remains, so the owner cannot reach the unchanged threshold. |
| A threshold-three policy can authorize after one family retires. | Two remaining families cannot satisfy a threshold of three. |
| Three-of-four finality remains safe with two equivocating Byzantine validators. | The two shared Byzantine validators can sign both proposals while two different honest validators sign one each. |

Finding these counterexamples is an expected success of the checker. An
`all_passed` result requires both the positive invariants and these negative
controls to behave as specified. It does not mean the counterexample
configurations are secure or available.

## The quorum model

The validator universe is `{v0, v1, v2, v3}`. Each certificate requires three
distinct validator identities. The checker enumerates every ordered pair of
three-validator quorums and every Byzantine subset of size zero, one, or two.

Two three-of-four quorums share at least two validators. If at most one is
Byzantine, at least one shared validator is honest. Assuming an honest
validator never signs conflicting proposals at the same height, both
conflicting certificates cannot be formed.

The explicit conflict predicate is:

```text
Both conflicting certificates are possible
iff the intersection of their voters is entirely Byzantine.
```

With two Byzantine validators, that condition can hold. For example, quorums
`{v0, v1, v2}` and `{v0, v1, v3}` can both sign if `v0` and `v1` equivocate.
The minimum shared honest count over the enumerated at-most-one-Byzantine
cases was one.

This is an intersection argument. It is not a liveness proof, a leader
election protocol, or a guarantee that a partitioned network will progress.

## How this compares with implementation tests

| Evidence | What it exercises | What it cannot establish alone |
|---|---|---|
| Finite model checker | Every state in the explicit family/retirement/key-loss space and the selected quorum space. | Real algorithm security, implementation correctness, real network behavior. |
| Cryptographic backend tests | Real OpenSSL operations, cross-command interoperability, malformed material, algorithm binding, and tampering rejection. | A proof of the underlying algorithms or independence of implementation failures. |
| Ledger and node tests | Concrete transaction, policy, quorum, storage, restart, and transport behavior. | All possible executable states, arbitrary hostile environments, or an external audit. |
| Distributed experiment | Actual process communication and the reproducible scenarios recorded by that run. | General Byzantine liveness, throughput qualification, or behavior outside the exercised scenarios. |

The model-checker tests also deliberately replace the authorization rule with
a weaker one and with a rule that ignores retirement. The checker must reject
both. Another test suppresses the two-Byzantine counterexample; the checker
must reject that overclaim as well. These controls help check the checker
instead of merely confirming a permanently green report.

## Durable voting and operational boundaries

The node validates persisted proposals and signatures under the policy that
applied immediately before their height. Its SQLite vote locks are intended
to survive ordinary restarts and to reject detectable corrupt records.

**Deleting or rolling back the entire validator directory can erase evidence
of previous votes.** The reference implementation has no hardware monotonic
counter or independent anti-rollback witness. Do not restore stale validator
snapshots, delete vote locks to resume progress, or run independent stores
with copies of the same validator identity. These actions invalidate the
honest-single-vote assumption used by the quorum model.

The model also excludes shared implementation flaws, hostile private-key
custody, broken hash commitments, prior successful theft, migration races,
and coordinated updates that fail to reach all verifiers. The [protocol
description](PROTOCOL.md) and security documentation define the implementation
scope; independent review and broader verification remain necessary before
real-asset use.
