# CONTINUUM candidate construction and review

An offline worker accepts a pinned `cryptogenesis.continuity-question.v1` task and constructs a portable decision program. It uses the reviewed adaptive search at width two, with a fixed typed grammar and the task's declared checks and budget. It receives the digest of the review policy. The reviewer supplies the policy bytes separately when checking the staged result.

The quarantine accepts exactly two kinds of data. A continuity judgment contains observations and a claimed finite verdict. A continuity program supplies a bounded graph of evidence checks and conditional decisions. Both use the same content-addressed envelope, and each has a separate policy scope.

- The stage retains the typed artifact and its optional worker cycle in one SQLite transaction.
- The reviewer checks the independently retained policy digest, the pinned verifier sources, and the task and generator identities. For programs, it enumerates every allowed Boolean assignment and tests the declared usefulness and resource limits. For judgments, it independently rechecks the submitted observations and enumerates possible conclusions.
- An export reopens the database read-only, recomputes the review and releases the typed data when it meets the review policy. The receipt carries advisory evidence only. Generator identity is a reviewed code/configuration label. A candidate envelope alone cannot authenticate its origin.

SQLite uses a rollback journal and extra synchronization. Identical submissions and results have identical receipts. The tests interrupt a real transaction before commit, then reopen and retry. Power-loss behavior depends on the filesystem and storage honoring SQLite's durability requirements. Keep an accepted policy digest and receipt through a separately trusted channel when detecting wholesale state replacement matters. [SQLite synchronization](https://www.sqlite.org/pragma.html#pragma_synchronous)

## Qualification

The [namespace gate](CONTINUUM-SERVICE.md#reproduce-the-qualification) supplies a pinned round-restoration task drawn from the prior reviewed suite. It mounts the task read-only in the offline builder and retains the reviewer policy outside that namespace. The original fixed missions still run through the scheduled worker path.

The observed construction explored 88 states and staged a 10-node program. A separate process checked all 64 assignments and found that the program resolved 58 using 312 total evidence units. Its 8 reachable terminal paths passed independent enumeration. The frozen policy required at least 32 resolved assignments and at most 640 units. Additional invocations verified the retained review and exported the same program. The fixed generator and already reviewed synthetic task establish the construction boundary. Broader invention claims require a separate qualification. [Measured result, policy and candidate](../evidence/continuum-construction-service.json)

## Use an independently approved task and policy

```bash
python -m cryptogenesis.continuum --state "$RESEARCH_STATE" \
  --construct-candidate "$APPROVED_TASK" --task-sha256 "$APPROVED_TASK_PIN" \
  --review-policy-sha256 "$INDEPENDENT_POLICY_PIN"

python -m cryptogenesis.research_quarantine --state "$RESEARCH_STATE" \
  review "$STAGE_RECEIPT" --policy "$REVIEW_POLICY" --policy-sha256 "$INDEPENDENT_POLICY_PIN"

python -m cryptogenesis.research_quarantine --state "$RESEARCH_STATE" \
  verify "$STAGE_RECEIPT" "$REVIEW_RECEIPT" --policy "$REVIEW_POLICY" --policy-sha256 "$INDEPENDENT_POLICY_PIN"

python -m cryptogenesis.research_quarantine --state "$RESEARCH_STATE" \
  export "$STAGE_RECEIPT" "$REVIEW_RECEIPT" --policy "$REVIEW_POLICY" --policy-sha256 "$INDEPENDENT_POLICY_PIN"
```

An operator chooses a task and retains its exact file SHA-256. A separate reviewer publishes an independently pinned `cryptogenesis.research-candidate-policy.v1` JSON file outside the writable research directory. For the program scope, supply the task object, empty `facts`, the reviewed generator digest from `reviewed_generator_digest()`, the verifier source set from `verifier_identity()`, and limits for `minimum_resolved` and `maximum_evidence_units`. Independently retain the digest of the exact policy bytes before constructing a candidate. The [measured evidence](../evidence/continuum-construction-service.json) includes a complete example. The existing observer schedule continues to run the three fixed verification missions. Construction uses explicit local task approval.

## Exploitation en français

Le service hors ligne construit un programme de décision à partir d’une tâche approuvée et identifiée par empreinte. La politique d’examen demeure hors de son espace d’écriture. Un processus distinct vérifie toutes les affectations booléennes, les conclusions et les seuils de coût. Le journal conserve l’artefact et le verdict lors d’un redémarrage.

L’essai a construit un programme de dix nœuds. L’examen a vérifié 64 affectations, dont 58 résolues, pour 312 unités d’observation. Le reçu permet de refaire l’examen avant de récupérer l’artefact. Le résultat demeure une preuve de recherche, sans autorité de signature, de gouvernance ou de déploiement.
