# Monetary arithmetic qualification

Run both pinned SMT-LIB models with Z3. A SAT response means that the stated constraints have a witness. An UNSAT response means that the model admits no such witness. Both responses are required in their exact positions. A solver error, missing result, out-of-order result or UNKNOWN fails qualification.

```sh
python -m qualification.monetary_proofs prove --output monetary-proof.json
python -m qualification.monetary_proofs verify monetary-proof.json
```

The first command creates a new JSON file. Default selection prefers the installed `z3` CLI, then the local Z3 shared library. Use `--backend z3` or `--backend libz3` on either command to select an implementation path. A second operator can use another installed Z3 version. The verifier reads its own bundled models, checks the source SHA-256 values, reruns every query and compares the complete records. It reports the digest of the supplied archive and both solver identities. A separately obtained archive digest or signature is needed to authenticate an attributed producer.

| File | SHA-256 | Required ordered results |
| --- | --- | --- |
| `conservation.smt2` | `af0a4b25a99e2add8219d04ec2a44310e97d28c8cd59f1a17f73029388a31a98` | UNSAT, SAT, UNSAT, UNSAT, SAT, UNSAT, SAT |
| `active_and_annual_bounds.smt2` | `82fdbba7d82989ef4596c0afc43aab8c27f5593296d56e039c1774dc3d96d67b` | UNSAT, UNSAT, UNSAT, UNSAT, UNSAT, UNSAT, SAT |

In the conservation model, query 2 demonstrates a reachable positive award. Queries 5 and 7 admit counterexamples when issuance or artifact reuse is deliberately weakened. In the active and annual model, query 7 admits a counterexample when separate source budgets replace the combined limit. The other queries ask for violations of accounting, escrow, one-shot identity, page capacity or annual obligations.

The proofs use unbounded integer arithmetic and Boolean prior-use indicators. They cover the transitions and bounds written in the two public files. Native signatures, cryptographic identity, implementation-to-model correspondence, external time attestations, storage behavior and the independence of reviewers require separate evidence. No production monetary parameters enter these models.

The portable archive uses schema `public.monetary.smt-arithmetic.v1` with the producer's backend and version and, for each model, its SHA-256 and seven labelled results. Cold verification emits `public.monetary.smt-cold-replay.v1`. The Z3 command and shared library are two interfaces to the same solver family.
