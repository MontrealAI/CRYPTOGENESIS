# LIGHT 00001 · STOP and cleanup review

A timing check alone can miss a time-limited permission. This diagnostic checks the existing five-host layout and its four temporary rules. It does not change any resource, grant authority or count live seconds. The [field record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8129305024) belongs to a specific observation. Results must be refreshed after any change.

## Offline tests

Use a trusted CPython 3.12 environment. From this directory run the following command. The unit tests have no AWS dependency.

```sh
python3 -BSm unittest -v
```

## Integration in the existing authenticated observer

The operator supplies the inventory in memory. Keep identifiers and raw results private. Do not load keys or use this code to start the service. Do not change the controller or resubmit a grant.

1. Independently authenticate the approved region, account, schedule group, execution role, its trust conditions, the five instance IDs and volume map, the three group IDs, and the intended firewall rules including the exact private port. Check host and disk state, stop protection, current Free Plan status, remaining credits and the complete cost envelope. Confirm genuine administrator control separately.
2. Paginate Scheduler and EC2 results. Get each schedule in full. Pass the complete set of future applicable jobs and current rules for these groups to the function. Separately review old and recurring schedules, other shutdown channels and any unidentified, disabled, changed or interfering tasks. A caller that filters out an earlier job can hide an interruption. Compare all rules to the authenticated baseline and temporary changes, including unscheduled rules. This helper checks the scheduled subset.
3. From the established observer call the function below. Use aware UTC datetimes. Use actual observation time at whole seconds, a proposed start on a whole minute and the independently read plan expiration. The first argument is the existing authorized IAM client. The only AWS operation invoked by this module is SimulatePrincipalPolicy. Retain a failure or API exception as incomplete evidence. The input is specific to the existing zero-retry schedule format. Any different profile requires separate review.

```python
from window import inspect
review = inspect(iam, role_arn, jobs, rules, host_ids, group_name,
                 edge_group, private_group, endpoint_group,
                 now, proposed_start, free_plan_expiration)
```

4. Compare the first and last second of each scheduled invocation minute, and the same resource and action after a hypothetical shift to the requested 72-hour finish. The shift preserves backup spacing. A zero deficit means the observed STOP is at or after the requested end. Finish-time proof must precede shutdown. A positive deficit means the current window cannot fit. The plan-expiry flags concern calendar dates only.
5. The model evaluates an individual instance or security group in Ohio with region and time context. Duplicate requests with the same action, resource and second share one evaluation in this call only. It cannot prove all conditions within the minute, trust or role assumption, any additional resource requirements, service availability, permission propagation or actual execution. Check effective rights through final cleanup. Retain original protections until an authorized successor is fully verified. Verify stopped hosts, retained disks, restored firewall and cleanup separately.

[Scheduler precision](https://docs.aws.amazon.com/scheduler/latest/UserGuide/schedule-types.html) · [IAM simulation scope](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_testing-policies.html) · [Date conditions](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_elements_condition_operators.html)

## Français · Vérifier la fenêtre de protection

Le déplacement théorique des horaires conserve le décalage entre le retrait initial et le retrait de secours. La fonction compare les droits au début et à la fin de chaque minute prévue. Elle évalue chaque instance et chaque groupe concerné. Elle ne modifie ni les droits ni les horaires. Sa réponse demeure toujours en attente.

Le contrôleur doit authentifier les identités, les volumes, les règles exactes, les autres causes d’arrêt, la relation de confiance et le financement. Conserver toutes les protections en place. Une simulation favorable ne prouve ni l’exécution ni la continuité. Vérifier aussi les disques, les cinq arrêts effectifs, le retour au pare-feu de référence et la fin du nettoyage. Aucune signature, aucune nouvelle demande et aucune donnée privée dans Git.
