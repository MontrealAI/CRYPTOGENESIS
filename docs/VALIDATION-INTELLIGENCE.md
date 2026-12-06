# VALIDATION INTELLIGENCE Ω · Evidence and qualified recovery

[Français](#français) · [Mission contract](evidence/validation-intelligence/mission.schema.json) · [Qualification runs](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/validation-intelligence.yml)

Use the local verifier to reconcile a declared escrow, identify an artifact by an independently retained SHA-256, or replay a bounded native TEST checkpoint and inspect a funded Job. Keep the mission contract and its trust pins through an authenticated channel separate from the incoming evidence. A receipt binds the exact mission, evidence, method, observation and verdict. It grants verification scope only. Native settlement uses the existing worker, reviewer, arbiter and beneficiary authorizations.

| Claim | Evidence and acceptance |
|---|---|
| `escrow-reconciliation` | A list of uniquely identified payments and refunds plus the outstanding balance. The total must equal the declared funding, with zero outstanding for a closed escrow. Amounts are exact decimal strings of up to 78 digits. The first profile accepts up to 256 effects per mission. |
| `artifact-sha256` | The verifier measures the actual bytes of a caller-selected regular file, up to 64 MiB. The caller supplies the expected size and digest in the mission. |
| `native-checkpoint` | The existing certificate and state-transition verifier replays an admitted TEST genesis and up to 64 seals. The chain ID, exact height, tip and state root must match the independently retained contract. |
| `native-job-settlement` | The same native replay additionally checks the funded Job’s identity, amount, frozen specification, evidence commitment and terminal disposition with zero remaining escrow. |

For a closed escrow with caller-supplied claim and observation files:

```sh
python -I -m qualification.validation_intelligence.cli mission.json --evidence evidence.json
```

For a pinned native archive with `genesis.json` and `seals/`, use a new destination under an operator-controlled directory:

```sh
python -I -m qualification.validation_intelligence.cli trusted-mission.json \
  --archive ./archive --recover ./recovered
```

The observer is created at `recovered/observer` after its reopened state matches the retained contract. A malformed archive or a conflicting pin can fail verification. Unavailable evidence produces `ABSTAIN`. Exit codes are 0 for `PASS`, 1 for `FAIL`, 3 for `ABSTAIN`, and 2 for invalid invocation or contract. Supply and balances come from certified state. Arithmetic evidence on its own establishes reconciliation of the supplied figures, with provenance established through the applicable source channel.

### Check several native claims with one replay

Pass a JSON array of up to 64 native mission contracts that independently specify the same chain ID, height, tip and state root. The batch verifies the archive once, opens the resulting certified state and checks each contract’s expected Job terms and evidence. Receipts retain the same content and input order as separate checks. A mismatched checkpoint or unavailable required seal applies to the entire batch. A Job mismatch applies to its own receipt. A missing native runtime produces `ABSTAIN` with `NATIVE_RUNTIME_UNAVAILABLE`.

```sh
python -I -m qualification.validation_intelligence.cli trusted-missions.json --archive ./archive --batch
```

The command writes the individual receipts in one JSON array. Its exit code is 1 if any claim fails, 3 if any claim abstains and none fail, and 0 if all pass. Exit code 2 identifies an invalid contract or invocation, including mixed checkpoint pins. Use the single-contract `--recover` command when an observer store is needed. Each batch verifies the archive it receives for that invocation.

The local worker accepts self-contained escrow checks. Use `python -I -m qualification.validation_intelligence.queue ./queue.sqlite3 add mission.json evidence.json`, then `run` and `result <mission-id>` with the same database. Admission binds each ID to its input bytes. Each invocation has a bounded batch. Repeated attempts may evaluate the same claim, and one terminal receipt commits. Store the queue in an operator-controlled directory and retain completed receipts according to the mission’s retention obligations.

## Qualification

The valueless campaign signs eleven native blocks and reconciles 240 TEST at each step. A validation service pays 37 TEST after independent exact arithmetic, dispute, review and beneficiary acceptance. A different expired obligation returns 19 TEST. The campaign preserves actual receipts for an unauthorized review, an early refund, an early settlement and a duplicate settlement refusal. Removing a required seal yields `ABSTAIN`. A mismatched state root yields `FAIL`. Neither attempted restore publishes an observer. The complete archive opens a fresh keyless observer and reproduces the signed payment. Participants have separate fixture keys under one administration.

The CPU workload mixes valid, incorrect and unresolved accounting claims. Both the conventional exact predicate and the typed verifier must return the frozen verdict for each input. The conventional path produces decisions. The typed path also constructs content commitments and reproducible receipts. The durable trial measures admission, evaluation, receipt commit and database reopening. Published results record distributions, elapsed and CPU time, and accepted, failed and unresolved counts. The trial has no network finality, model inference, energy or complete-cost measurement.

On one CPU run, the typed verifier processed 1,000,000 generated missions at 21,185 decisions per second. It returned 375,000 passes, 375,000 failures and 250,000 abstentions. The direct exact predicate returned the same decisions at 584,011 per second. The durable queue committed and reopened 10,000 receipts at 9,111 per second. A matched five-pair trial checked 10,000 complete receipts byte for byte and lowered median time from 639.0 to 465.2 ms by computing the mission commitment once. [Workload measurements](evidence/validation-intelligence/local-throughput.json) · [Paired samples](evidence/validation-intelligence/commitment-reuse.json)

The public-tree staging test covered 41 files. English desktop and French mobile browser checks verified exact escrow, mismatches, duplicates, JSON exports and SHA-256 comparison of an actual local file. The verifier also restored the retained R2 history to its pinned block 13. [Browser checks](evidence/validation-intelligence/browser-receipt.json) · [R2 recovery](evidence/validation-intelligence/r2-recovery.json)

The native reuse experiment measures the full receipt for six claims over both the validation service history and the older TOKENOGENESIS history with retired Jobs. It compares separate replays, the batch command and a conventional direct checker that also uses a single replay. It records verdicts, seal-verification counts, elapsed time and current-process CPU. The controls preserve an incorrect state pin, a missing seal and a subsequent complete retry. Energy, external costs and distributed end-to-end performance remain unmeasured. [Qualification runs](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/validation-intelligence.yml)

| Scope | Disposition |
|---|---|
| Exact checks and qualified native TEST recovery | Exercised with complete evidence and missing, mismatched, or unauthorized controls. |
| Local durable mission worker | Tested across retry, interruption and competing workers. |
| Autonomous site operators, signing-custody commissioning and independent observation | Await authorized site evidence. Follow the [operator docket](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13). |
| Frontier inference, distributed worker coordination, model calibration and constructor superiority | NOT RUN. |
| Legal, scientific or real-value acceptance | Governed by separate evidence and authority. |

## Français

Vérifiez localement le rapprochement d’un dépôt, la taille et l’empreinte d’un fichier, ou un point de contrôle natif TEST. Conservez le contrat et ses paramètres de confiance par un canal authentifié distinct de la preuve reçue. Le reçu lie la demande, les données, la méthode, l’observation et le verdict. Le paiement suit les autorisations existantes du contrat natif.

La campagne certifie onze blocs et conserve 240 TEST. Un service de validation reçoit 37 TEST après vérification arithmétique, contestation, examen et acceptation du bénéficiaire. Un contrat expiré restitue 19 TEST. Une preuve manquante rend la décision indéterminée et une racine d’état différente entraîne un échec. L’archive complète rétablit le point de contrôle sans clés de signature dans un environnement neuf.

La file locale conserve un seul reçu final par identifiant et reprend les demandes après interruption. Les essais de débit mesurent les décisions arithmétiques et l’écriture de reçus sur CPU. Les mesures du réseau et les preuves de mise en service sur le site autorisé restent à établir.

La vérification par lot relit une fois les preuves pour plusieurs contrats qui partagent exactement le même point de contrôle. Elle vérifie ensuite les conditions et les preuves de chaque contrat, dont les paiements et remboursements archivés. Un point de contrôle erroné entraîne un échec. Une attestation manquante ou un moteur d’exécution indisponible produit un résultat indéterminé.
