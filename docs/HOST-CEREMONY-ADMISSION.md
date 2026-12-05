# Hosted cross-host ceremony source admission

The shared `sovereign-hosted-ceremony` concurrency group still admits one complete hosted ceremony at a time. After GitHub starts a queued run, the **Admit exact cross-host source** job checks its checkout before allocating either signing cohort. The four-validator cohort and then the seven-validator cohort consume the same SHA from the successful admission job. Each participant independently verifies that SHA before entering the existing readiness and signed protocol steps.

| Disposition | Meaning |
| --- | --- |
| `ADMITTED` | The checked-out SHA matches the trigger. For a pull request, it also matches the current head of the same open PR, source repository and branch. |
| `SUPERSEDED_SOURCE` | The GitHub API confirmed a different current head on the same open PR source. This run fails before allocating signing cohorts. |
| `CLOSED_PULL_REQUEST` | The exact associated PR is closed. |
| `API_UNAVAILABLE` | Authorization, the provider, or verified PR metadata was unavailable. This is a blocked admission, regardless of whether a newer head exists. |
| `INVALID_SOURCE` | The event or checkout does not establish the declared source identity. |

The PR lookup is a read-only GET against the base repository’s PR number. Fork PRs retain GitHub’s repository approval process and use the same read-only admission check once GitHub starts the workflow. A run held by GitHub before this job has no admission verdict. No `pull_request_target` workflow or writable credential is required.

A canonical main push and an authorized manual commissioning dispatch are pinned to their triggering commit. They do not require PR metadata. Manual runs retain their own ceremony scope. The release producer still requires the complete successful canonical main-push roster for the selected source, including the source admission and all 17 cohort roles. Historical immutable releases retain their original roster and reproduce with their selected exact source.

Existing queued runs use the workflow from their enrolled revision. Use the read-only queue observation and explicit authorized review to handle those entries. The source-admission job claims only the observed eligibility at its execution time.

## Admission des cérémonies hébergées

Le groupe de concurrence conserve une seule cérémonie à la fois. Avant d’allouer les rôles de signature, la nouvelle étape vérifie le SHA exact. Pour une demande de fusion, elle vérifie aussi la tête courante de la même demande ouverte, avec le même dépôt source et la même branche. Une version dépassée, une demande fermée, une source incohérente ou un accès API insuffisant bloque le démarrage des cohortes. Ces cas conservent des diagnostics distincts.

Les demandes issues d’un dépôt dérivé restent soumises aux contrôles d’approbation de GitHub. Le déclenchement manuel autorisé et le déclenchement sur la branche principale conservent leur SHA d’origine. La publication exige la totalité des validations de la branche principale, y compris la nouvelle admission et les 17 rôles de la cérémonie.
