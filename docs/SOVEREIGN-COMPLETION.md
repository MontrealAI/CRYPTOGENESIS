# SOVEREIGN Ω · Compute and agent commissioning

[Français](#français)

The foundation can run without Compute. The separate strict v4 candidate runs with valueless assets on Linux. The existing genesis rule continues to refuse Compute on financial chains. Reviewing the candidate provides no activation or custody authority.

## Qualify the execution profile

Strict v4 accepts core Wasm contracts using bounded authenticated host words and direct composition. The worker refuses modules with linear memory or tables during installation, execution and checkpoint reconstruction. The existing host import policy restricts imports to the approved functions. Installations and upgrades pay for decoded module bytes at the genesis-pinned price. Every invocation retains signed fuel limits, aggregate batch limits and the pooled state reservation. Upgrades bind the existing owner, exact predecessor code and epoch. Any state migration runs under the same bounded isolated worker.

Every new call starts in a fresh worker with the same process limits. Its checked successful effects can be reused when the complete canonical invocation is identical. The request includes code, state, vault balances, caller, dependency pins, payee eligibility, fuel, read-only mode and admission rules. A process-local cache is bounded by both bytes and entries. Worker failures and sandbox probes are checked at their own execution points. Fees, balances and native payouts are enforced by the ledger on every application of the effects.

The isolated workload qualification compares fresh workers, exact effect reuse, persistent workers with and without compilation reuse, and batching within a worker. It includes process startup. The persistent and batch controls run fixed public workloads and share a process between calls. Production workers keep fresh isolation on cache misses. Run the controls on an authorized Linux host with libseccomp and the pinned Wasmtime package.

```sh
python -m pip install '.[compute]'
python -m qualification.isolated_cost --freeze-only --output workload-plan.json
python -m qualification.isolated_cost --output workload-results.json
python -m sovereign_compute.native_campaign run native-v4 --strict
python -m sovereign_compute.native_campaign replay native-v4 --pins native-v4-pins.json
```

Retain `report.json` independently as `native-v4-pins.json` before transferring the signed campaign. Verify the same seals on x86-64 and Arm64. Validate recent and historical checkpoints, restart recovery, exact native supply, refused modules, bounded growth and settled escrow. Measure mixed production-shaped load separately with a workload approved by the owner before measurements. Include platform, topology, concurrency, duration, finality, invocation, module and settlement rates, peak process memory, storage, network and operator costs. CPU-only microbenchmarks answer runtime questions within their workload.

## Enroll an agent and pair the protected member resource

An orchestration client can construct a typed plan locally or use an approved planner. Plans name a distinct owner and agent account. The owner signs `sovereign_compute.agent.message(statement)` with the account’s current policy. The statement covers its objective, exact steps, ordered prerequisites, spending and fee budgets, chain, expiry and owner policy version. The journal supports authenticated record reads, capability discovery through the workbench and unsigned wallet proposals. Agent contract calls require a native grant. Mandates let the owner approve whole workflows while each economic transaction still receives explicit wallet review.

Use `sovereign-agent enroll` with `{statement, signatures}`. All commands take `--store`, `--history`, `--pins` and a bounded JSON `--input`. The history contains genesis and native seals, and the independently retained pins specify chain, height, tip and root. Use `next` with `{mission}` and `--workbench` when the step queries available capabilities. For a locally sourced economic step, `--inbox` publishes the same unsigned proposal to the wallet. For the protected member flow, stage with `next`, pass `get_native_job_handoff` from the authorized paired client to `match-handoff` with `{mission, step, handoff}`, and select the private `--inbox`. Keep the MCP `structuredContent.document` as text to preserve exact native integers.

The protected resource must use the enrolled HTTPS issuer, same-origin JWKS, exact resource audience and `frontier:member:read` scope. Configure server-side eligibility, an explicit member-to-Job/account binding, and the pinned Workbench with its enrolled native Job. Pair HARNESS with the authorized member. Session credentials stay with the approved client and issuer. The journal verifies the proposed bytes against the signed plan at the current certified head. The member chooses the account and reviews the verified proposal in **Send → Compute applications → Companion proposals**. The wallet can also display and revoke a native grant under **Agent permissions**. A grant revocation takes effect after native certification.

After certification, `confirm` accepts `{mission, step, transaction}` and checks the receipt against the authenticated state root. If the receipt has aged out, it verifies the eligible signed block in the pinned archive and reconstructs its state without lowering the journal's current verified height. `recover-absence` accepts `{mission, step}` and releases a pending attempt only after the sole eligible block proves it was absent. `revoke` accepts `{mission, signatures}` signed over `agent.revoke_message(chain, mission)`. This stops new local proposals. Revoke the separate native grant to remove native delegated authority. The wallet always handles signing and submission independently of the job runner.

## Review the exact commissioning dossier

Run `python -m qualification.compute_commissioning commitment --request review.json`. The request supplies the verified candidate history, separate history pins, exact release, topology commitment, predecessor anchor if applicable, and owner-approved launch thresholds. The verifier’s output commits to the exact genesis resource schedule and these proposed inputs. The independent protocol, runtime, operations and economics reviewers sign the same `execution` dossier with its commitment and artifact hashes. Keep their policy pin out of band. The `verify` command checks roles, file bytes, scope, workload thresholds and the exact replayed state root and tip. It requires successful checkpoint and restart results on both supported Linux architectures. The separate financial authority must later issue its own authorization under the foundation activation protocol.

| Boundary | Commissioning inputs and acceptance |
| --- | --- |
| Financial Compute | Approve the launch workload and cost envelope. Complete governed financial profile admission and the independent runtime review. The strict kernel and signed offline review can be qualified with valueless assets. |
| Independent production hosts | Supply enrolled operators and witnesses on separate systems, failure-domain declarations, pinned transport credentials and custody devices. Reproduce the mixed workload and cross-host restart from witnessed checkpoints. Verify each operator’s administration independently. |
| Additional PQ provider and hardware | Select a provider, target devices and migration scope. Provide independently reviewed artifacts and custody evidence, then exercise enrollment, proof of possession, rotation, exact device display and recovery using the physical targets. Reuse the existing native device and Ledger transcript interfaces. |
| Protected FRONTIER | Supply the deployed issuer and resource, authorized member session and paired HARNESS, the enrolled Job mapping and reviewer. Execute the actual authenticated journey and record its certified results. Confirm a distinct successor advantage against direct, conventional and no-inheritance workflows. |
| Native mobile and Ledger | Build native mobile applications, device-side review and provider-backed key custody. Device access, OS signing and distribution are separately qualified. Desktop wallets remain independently distributable. |
| Contribution 0001 | Await the enrolled independent reviewer’s exact signed verdict. Verify its provenance and terms before changing the docket state. |
| Owner decisions | Approve forecast workload, cost envelope, reviewed source, cryptographic admission and intended topology. Keep owner authorization for financial activation separate from software qualification. |

## Français

Le profil v4 fonctionne sur un réseau sans valeur sous Linux. Il isole chaque nouvelle exécution, utilise un stockage authentifié de mots et refuse la mémoire linéaire ainsi que les tables Wasm. Les installations et les mises à niveau paient des frais selon la taille du module. Le rejeu historique vérifie les engagements, les reçus et les points de contrôle. L’activation financière reste suspendue.

Le propriétaire signe un mandat qui fixe l’objectif, les étapes, le compte de l’agent, les plafonds et l’échéance. Le compagnon jumelé transmet la proposition protégée au journal, qui la compare au mandat et à la hauteur certifiée. Le portefeuille présente la demande dans **Envoyer → Applications Compute → Propositions du compagnon**. Le membre choisit de signer et d’envoyer. Le formulaire **Autorisations des agents** présente les permissions à révoquer. La révocation prend effet après certification.

Avant la mise en service, faites approuver la charge cible et son coût par le propriétaire. Les relecteurs indépendants signent le même dossier. Rejouez les preuves sur x86-64 et Arm64, vérifiez la reprise chez des opérateurs indépendants et qualifiez les dispositifs physiques. La campagne protégée nécessite une session membre autorisée et HARNESS jumelé. La Contribution 0001 attend son verdict indépendant signé.
