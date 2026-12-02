# CONTINUUM qualification

The restored-reserve rehearsal starts from a separate valueless genesis. After the first standardized-family retirement, the surviving standardized suite and SQIsign authorize the admission of a fixed experimental FAEST suite. Each owner uses their current credential pair to authorize a policy update. Validators require the current governance quorum. Every new policy includes possession proofs for all active keys. A separate recovery policy is enrolled and checked before the second retirement.

FAEST contributes to ordinary authority only after a second retirement has been certified. A declaration of admission alone cannot restore the margin. A second exit using FAEST requires authenticated enrollment across current accounts, prepared recovery policies, and validators. The retirement block and its certificate both use the surviving suites. The ordinary and prior research entry points reject this genesis.

| Gate | Verdict | Scope of evidence |
| --- | --- | --- |
| Independent reserve qualification | PARTIALLY VERIFIED | Real SQIsign and FAEST interoperability and known-answer evidence on x86-64 and emulated Arm64. Production parameters, independent security and implementation review, physical Arm64, side-channel and fault assurance, and hardware custody remain open. |
| Repeatable PQ regeneration | PARTIALLY VERIFIED | Two valueless histories authenticate replacement enrollment, restore the ability to tolerate one additional modeled loss, retire a second family and resume certified spending. A further loss halts. Security depends on sound surviving suites, available roles, and a single certified parent. |
| Native distributed consensus | PARTIALLY VERIFIED | Four- and seven-seat cohorts each certify twelve sequential heights, authenticate seat replacement and key rotation, restart a signer, and synchronize withheld peers to the terminal height. The controlled single-host qualification has preauthorized transaction inputs. An integrated family-replacement run remains open. |
| Independent historical trust | PARTIALLY VERIFIED | A fresh nonce and independently pinned matching-head custodian quorum detects restoration of a stale client journal. The witnessed archive is separately replayed. Independent custody, trusted time, and retained custodian state remain premises. |
| Sovereign deployment and custody | BLOCKED | Network rehearsals and deployment preflight are executable. Persistent independent validator, witness and custodian hosts, and physical custody are unavailable in the authorized environment. |
| Autonomous defensive construction | PARTIALLY VERIFIED | An offline worker constructs an executable finite decision graph from an approved task and a separate reviewer checks all assignments. Construction is scoped to typed tasks and advisory output. |
| Successor transfer and researcher improvement | PARTIALLY VERIFIED | Expanded search improves on the initial constructor on held-out tasks. The exact conventional specialist gives equal coverage at lower evidence cost. The retained shortlist reduces compilation and checking work at higher operating cost. |
| Recursive and meta improvement | NOT VERIFIED | A frozen constructor selector matched the exact specialist across all 992 held-out assignments and expanded fewer states. It ran slower, and charged selection work raised its total to 30,147 states against the specialist's 3,229. The exact specialist remains the cost winner. |
| Full published proof replay | BLOCKED | Official Lean reproduced the pinned scope certificate byte for byte. The larger upstream suite exceeds the local free disk and memory. |
| External qualification | BLOCKED | Independent cryptographic, protocol and custody reviewers have yet to clear the production gates. |

[Previous exact release and its retained adverse comparisons](CONTINUUM.md) · [FAEST lab](SOVEREIGN-FAEST.md) · [Constructor comparison](CONTINUUM-CONSTRUCTOR.md) · [Constructor-selection evidence](../evidence/continuum-selection.json) · [Worker construction and review](CONTINUUM-CONSTRUCTION.md)

[Chained-round qualification](CHAINED-ROUND-QUALIFICATION.md) · [Independent checkpoint guard](SOVEREIGN-PIN-FLOOR.md)

## Baseline reproduced

A clean checkout of `b2803662a94e0e85b91c5a8446f3bf3660a84812` reproduced both prepared exits with 20 checks and six certified blocks each. Rebuilt C and Rust SQIsign providers accepted both new and both retained archives and rejected crossed terminal and genesis pins. All five original archives replayed their 39 blocks. The pinned Lean scope result supports retaining ML-DSA-65 and SLH-DSA-SHA2-128f. [Baseline source](https://github.com/MontrealAI/CRYPTOGENESIS/tree/b2803662a94e0e85b91c5a8446f3bf3660a84812) · [Mathematical scope and reproduction](CONTINUUM-MATH-SCOPE.md)

## Reproduce staged replacement

Obtain the verified NIST archives and the offline qualification dependencies described in the reserve runbooks. Use separate new output directories. [SQIsign](SOVEREIGN-SQISIGN.md) · [FAEST](SOVEREIGN-FAEST.md)

```sh
python -m qualification.pq_restoration \
  --sqisign-archive runs/pq-submissions/sqisign.zip --faest-archive runs/pq-submissions/faest.zip \
  --first lattice --second hash-based --validators 4 --output runs/restored-four
python -m qualification.pq_restoration \
  --sqisign-archive runs/pq-submissions/sqisign.zip --faest-archive runs/pq-submissions/faest.zip \
  --first hash-based --second isogeny-research --validators 7 --output runs/restored-seven
python -m qualification.pq_restoration \
  --sqisign-archive runs/pq-submissions/sqisign.zip --faest-archive runs/pq-submissions/faest.zip \
  --verify runs/restored-four --chain-id "$TRUSTED_CHAIN_ID" --tip "$TRUSTED_TIP"
```

Supply trusted genesis and terminal commitments to the verifier. The public possession bundle is bound to the genesis identity. Both final allocations conserve 1,000 units, with Alice holding 963 and Bob 37.

An always-on two-of-three policy allows three ordinary signing pairs after three independent enrollments. Staged replacement keeps one ordinary signing pair and pauses spending if needed until alternate authority certifies the retirement. A test removes the second target and the replacement together and checks that the remaining signature path cannot move the certified head. The experiments establish that one earlier loss and one subsequent modeled loss can be handled with a completed enrollment between them. Shared hashing, entropy, implementation, administration and hardware failures require separate treatment.

The chained peer round rules still require both standardized suites for round votes. Its native ledger commits a staged signing-key rotation under those suites. The separate restored-reserve ledger allows a retirement certificate under the prepared surviving pair. A combined run needs authenticated round progression and non-equivocation across the ordinary and retirement authorization paths at the same certified parent.

## Français

Deux genèses d’essai sans valeur exercent le rétablissement d’une marge de résilience après un premier retrait. Les propriétaires autorisent les nouvelles inscriptions avec leurs clés actuelles. Les validateurs requièrent le quorum existant et les nouvelles clés doivent être prouvées. Le deuxième retrait exige que les comptes, les politiques de récupération et les validateurs aient effectivement inscrit la réserve expérimentale.

Les essais certifient le deuxième retrait et reprennent les transferts, puis bloquent la finalité après une perte supplémentaire. Les cohortes de quatre et sept validateurs certifient chacune douze hauteurs sur un seul hôte, dont un changement de siège et un renouvellement de clés. La garde matérielle, le déploiement permanent indépendant et l’assurance cryptographique de production restent à établir.
