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

## Successor review and isolated cleanup

[coverage_review.py](coverage_review.py) checks the actual schedule presented to it. Hold the existing protections until the sole controller independently verifies an authorized transition. If an earlier shutdown would interrupt the proposed service, it still blocks the successor. Preserve the controller's separate authorization and the original incident records.

* For an observed start on 28 December 2026 at 00:00 UTC, the 72 hours finish on 31 December at 00:00 UTC. The optional example in `calendar` reserves one additional minute for the last observation. STOP and four primary cleanups are at 00:01, three backups at 00:02 and the private backup at 00:03. The last modeled second is 00:03:59 UTC. Preserving the previous six-minute permission horizon means expiry at 00:07 UTC. Recalculate for the actual start and any longer verification delay. Protect through actual closure, including delayed remediation. No schedule is included or changed.
* Use `review` in the existing read-only observer after authenticating all identifiers and the four temporary rule IDs. Supply the earliest interruption across **all** controls, the authorized STOP, actual private port, absolute effective expiries, complete current job and rule inventories and current plan evidence. Owner, HTTPS certificate and gateway coverage must extend past STOP. Controller, execution trust and funding must cover the last modeled cleanup. Review the full policies for intervening conditions and check the manual fallback separately. Two endpoint simulations cannot establish continuous permission.
* The cost input uses whole USD microdollars throughout. Include unbilled usage, other demand, compute, CPU credits, storage, addresses, traffic, retries, recovery and retained data through cleanup. Unknown or unbounded exposure is a hold. An active plan and a credit balance alone are insufficient. There is no eligibility decision or provider write.
* The tests enumerate all 256 patterns of missed cleanup calls with STOP either delivered or missed. They compare the resulting set of hosts and rules against an unchanged synthetic baseline. This model assumes a delivered operation succeeds. It does not establish provider execution, disk state or billing. Preserve each error and require separate execution records plus final physical state. If either cleanup path fails, inspect current state before any authorized remedial action.

## Gateway preflight

The existing gateway entry is `community_edge_service.run`. Use the separately pinned IPv4 origin and the DER digest of the default leaf. Before owner pairing, run `verify_context` from [https_lease.py](https_lease.py) on the result of `community_https.verified_ipv4_context` with the **outer** STOP and a current protection callback. This checks a leaf lifetime, not future chain or revocation status. Renew before entering the window if necessary. Use only the existing authorized issuance path on the signer-free gateway. Keep its key there. Require temporary validation ingress cleanup and independent removal readback before public HTTP. No concurrent listener. Close on loss of a channel or protection. Recheck the leaf at HTTP handoff and externally. Verify the feed and both languages separately.

Run `python3 -ISBu check_https.py "$work/build"` with the pinned workflow inputs. It rotates two ephemeral self-signed leaves between sessions on loopback. The numeric label appears only in the private TLS and HTTP tests. Only the child process trusts this disposable certificate. Page bytes are route markers. No ACME request, public key installation or live uptime is involved. See [renewal delivery](../light_renewal_continuity/README.md).

## Relève et protection

La simulation couvre les 512 combinaisons de livraison et de perte des huit retraits et de l’arrêt. Elle conserve la règle permanente. Les horaires proposés gardent une minute pour l’observation finale et le même délai de six minutes pour les permissions. Recalculer à partir du démarrage réel. Le premier arrêt existant, l’expiration des permissions et la disponibilité réelle du financement doivent être vérifiés séparément. Aucune modification des accès ni des échéances.

Avant le jumelage, vérifier l’identité IPv4, l’empreinte indépendante et la validité du certificat au-delà de l’arrêt. Renouveler sur la passerelle si nécessaire. Vérifier le retrait de l’accès temporaire et contrôler de nouveau le certificat lors de la remise au service HTTP puis depuis l’extérieur. Les deux essais locaux ne démontrent aucune disponibilité publique.
