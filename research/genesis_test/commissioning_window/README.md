# TEST commissioning · Current operating window

[One controller in #184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-8134311653) · [Redacted field result in #188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188)

The Founder decides when final TEST qualification ends. Record the actual interval.
A shutdown deadline protects the installation. It never certifies readiness.
Stop safely while protection and C$0 coverage are still effective if either
would lapse. Keep the earlier protection until any authorized replacement is verified.

## Run privately

Use the authenticated review checkout with [942737e8](https://github.com/MontrealAI/CRYPTOGENESIS/commit/942737e8d66f59c0d59931c3af306cfcb0e95866)
as its base. This supplement leaves the pinned RC7 wheel, installed software,
signed reviews, Genesis and live stores unchanged. Use Python 3.12, Git and the
existing review environment with cryptography 50.0.0. From the repository root
the following command checks the exact input bytes, patch and 13 staged files,
then runs the five focused regression cases in a temporary directory.

```sh
python3 -IB research/genesis_test/commissioning_window/stage.py --check
```

For the sole controller's offline review, stage into a **new** private directory
outside the checkout. Keep the staged modules out of the deployed runtime.

```sh
umask 077
review=$(mktemp -d) && python3 -IB research/genesis_test/commissioning_window/stage.py "$review/current"
```

A failed command leaves no usable review. No command here starts hosts, opens
access, grants authority or contacts a provider. Only the existing authorized
observer may supply field data and its IAM client. Keep identifiers, routes,
keys and private records out of Git.

## LIGHT 00001

First complete the [locked incident checks](../browser_visitor_service/renewal_review/INCIDENT.md),
the [four retained-store comparisons](../browser_visitor_service/H5-DATABASE-RECOVERY.md)
and the authenticated browser dispatch and sponsor reconciliation.
Preserve H5, all journals and the consumed restore. Unknown dispatch or an empty
journal cannot clear the original 25 TEST request. Never replay it from this tool.

In the existing read-only observer use the staged **light** directory and
the [inventory and cost definitions](../light_protection/README.md).
Supply authenticated UTC datetimes, strict expiry bounds and the complete
schedule and rule inventory. Use the actual proposed start at whole seconds.
For a fresh in-service check use the time of the new observation as the
beginning of remaining coverage. Keep the first live timestamp separately.

```python
from coverage_review import review_current
result = review_current(
    iam, role_arn, jobs, rules, host_ids, group_name, edge_group, private_group, endpoint_group,
    now=observed_at, start=proposed_start, plan_expiry=free_plan_expiration,
    private_port=private_port, temporary_ids=temporary_rule_ids, deadlines=effective_expiries,
    approved_stop=approved_stop, earliest_interruption=earliest_interruption,
    cost=dict(cost_bounds, covered_until=cost_expiry), closure_through=closure_through)
```

- Use an independently bounded latest close including verification and manual
  remediation. The cost estimate, plan, funding, controller and trust must
  remain valid beyond that bound. Include all unbilled and other use, operation,
  recovery, storage and cleanup. An unknown exposure fails the review.
- Absolute expiry keys are **controller, gateway, owner, certificate, stop,
  private, https, endpoint, edge, trust, funding**. Authenticate each start of
  validity, intervening condition and actual signing scope separately. Check
  the current HTTPS chain and independently pinned identity through STOP.
- The nine jobs protect five STOP targets and four primary and four fallback
  cleanup actions. Check both ends of each invocation minute, including the
  private fallback at STOP + 2 minutes. The checker makes no shifted queries.
  Verify manually that the STOP owner can still intervene through closure.
  The older seven-job launcher cannot establish this binding. Never substitute
  these diagnostics for enforcement.
- Exceptions or issues keep the operation on hold. Even zero issues leave
  HOLD, no authority and zero qualified seconds. An IAM model cannot prove
  execution. Obtain stopped-host, disk, firewall, cleanup and final cost readback.

## Constitutional TEST only

Keep the [field protocol](../../../qualification/v888_evidence/FIELD.md) for
enrollment, deployment evidence and native replay. In the staged **field**
directory use the following planning command with authenticated placement data.

```sh
python3 -B placement.py --current "$directory" "$placement_sha256"
```

The half-open UTC ranges show uninterrupted 3-of-4 validator and 2-of-3
witness coverage with some duty for every enrolled seat. They imply no duration
for qualification. Keep LIGHT and its identities outside this separate review.

For new observations use **sovereign.test.observed-window.v2** in the signed
operations.renewal artifact. Preserve the [field definitions](../../../qualification/v888_evidence/README.md),
all linked evidence, the actual positive duration, uninterrupted tip and time,
height advance, consecutive renewals, both computers offline, exclusive signing
and zero incremental cost. Run the staged native_window.py with the original
protocol's authenticated origin, inventory, policy, placement and archive limits.
The reviewer checks the whole signed interval. The seven-record progress mode
remains partial. Full review keeps all 29 paired signatures. Neither mode can
establish independent control, choose an end or authorize activation.

Leave existing v1 records and the historical 72-hour exercise unchanged.
Never relabel a signed record or shorten a protective or governance deadline.
The [reference text](https://github.com/MontrealAI/CRYPTOGENESIS/blob/6d88912193eb95ca9deca0f038273f8e8ad5cf74/docs/constitution/v3.3.3/01-Constitution.md)
separates amendment notice in Article 18 from initial adoption in Article 21.
This reviewer cannot adopt that proposal or create an operational instrument.

## Français · Mise en service

Le fondateur décide de la fin de la qualification selon les preuves réelles.
Aucun minimum de 72 heures. La date d’arrêt reste impérative. Conserver les
protections en vigueur jusqu’à la vérification de tout remplacement autorisé.
Arrêter à temps pour protéger les données, les accès et le coût nul jusqu’à la
fermeture vérifiée. Consigner le début et la fin réels en UTC.

Le premier appel ci-dessus vérifie les fichiers et exécute cinq contrôles
locaux. Le second prépare une copie privée distincte. Aucun de ces appels
ne démarre un réseau. Le contrôleur désigné demeure le seul intervenant.

**LIGHT** · Sous verrou, rapprocher les quatre bases, le bloc 5, le navigateur,
la passerelle et le registre du commanditaire. Préserver les journaux et la
restauration déjà utilisée. Ne jamais renvoyer les 25 TEST. Utiliser
`review_current` avec les neuf tâches réelles, les deux retraits d’accès privé,
les expirations effectives, le certificat et le budget couvrant même la reprise
manuelle. Confirmer ensuite les cinq arrêts, les disques, le pare-feu et le coût.

**TEST constitutionnel** · Vérifier séparément l’instrument adopté, les identités
et la garde. Utiliser `--current` pour les plages disponibles. Réserver la version
v2 aux nouvelles observations signées. Garder les preuves v1 intactes. Contrôler
la totalité de la période déclarée, la progression, les renouvellements et la
continuité sans les deux ordinateurs. Aucun résultat ne confère de pouvoir.
Retour expurgé dans le registre nº 188 uniquement. Aucun SOV financier.
