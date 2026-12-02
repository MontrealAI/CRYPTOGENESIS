# CONTINUUM research worker

The public source observer and the offline research worker run as separate services. The observer polls the existing HTTPS allowlist. CONTINUUM reads the committed observation chain, verifies the source and advisory receipts, and executes relevant fixed checks. Editorial confirmation, primitive qualification, and any change to deployed authority require separate evidence and review.

An independently approved local task can also enter the worker's [defensive construction and quarantine path](CONTINUUM-CONSTRUCTION.md).

## Automatic missions

| Reopened objective | Executed check | Scope of the evidence |
| --- | --- | --- |
| Qualify an independent reserve or recover from a PQ-family loss | Evaluate the retained cryptographic portfolio bounds once per advisory, even when it reopens both objectives | Finite models of compromise and availability with explicit assumptions about shared failure |
| Preserve verifier continuity | Replay the five pinned public archives and compare the certified tips, balances, and migration expectations | Verification using the installed OpenSSL and libsodium across 39 historically certified blocks |
| Preserve checkpoint continuity across independent operators | Enumerate quorum intersections and compare illustrative independent and shared administrative domains | Witness availability and intersection bounds for the stated fault assumptions |

The source signal establishes a difference in observed bytes. The checks exercise the named models or signed histories. Publisher confirmation, real reserve independence, receipt-format compatibility, and actual witness administration remain distinct prerequisites.

Each pass freezes a committed observer head and scans at most 32 observation records in reverse order. The worker stages batches durably and consumes them in publication order. It executes at most one changed-source mission group per pass. Pending backlog survives restarts, and a newer head is eligible after the frozen batch completes. An outage stays in the ancestry with its last successful source digests. A process interrupted before the cursor write can retry its computation. Content-addressed outputs deduplicate when their inputs and evaluator remain the same.

Use a dedicated research account without validator, witness, repository, or signing credentials. The offline service exposes only its installed runtime, system verifier dependencies, public fixtures, and read-only observer state. It isolates the network and persistently writes only its private research state. It uses fixed module functions and an archive manifest pin sourced from the reviewed checkout. A failed input or control stays in the report while other selected missions can complete. Keep an accepted cycle receipt through an independently administered channel when protection against whole-directory rollback is required.

## Reproduce the qualification

```bash
python3 -m unittest tests.test_continuum tests.test_source_monitor tests.test_frontier_replay -v
python3 -m qualification.continuum_service_gate --records /path/to/new/qualification-directory
systemd-analyze --user verify deploy/cryptogenesis-continuum.service deploy/cryptogenesis-continuum.timer
```

The integration gate stages the real worker, supplies controlled source changes across a simulated outage, and runs the worker in Linux namespaces with Bubblewrap. It verifies the mounted observer state is read-only, the host home is absent, and the fresh network namespace has only a loopback interface. Its archive-signature check uses the original signed public fixtures. Run it on Linux with Bubblewrap, util-linux `unshare`, user namespaces, Python 3.12 or later, OpenSSL 3.5 or later, and libsodium. The gate validates the staged runtime independently of service-manager availability. Live activation of the timer requires an authorized Linux user manager with namespace and syscall-filter support. [Measured namespace run](../evidence/continuum-service.json)

## Stage and operate the two services

On an authorized research host, stage the [source observer](SOVEREIGN-RESEARCH.md#install-the-durable-observer-timer) if it is missing, then stage the offline worker.

```bash
sh deploy/install-continuum.sh
systemctl --user daemon-reload
systemctl --user start cryptogenesis-source-monitor.service
systemctl --user start cryptogenesis-continuum.service
systemctl --user enable --now cryptogenesis-source-monitor.timer cryptogenesis-continuum.timer
```

The worker timer runs at 15 minutes past the hour plus up to two minutes of scheduling jitter. Its dispatcher accepts a source cursor that has been advanced independently of the existing timer. A longer replay backlog can drain with additional one-shot starts under the same state lock. Inspect the bounded JSON result logged by each run and retain its latest completed receipt.

```bash
journalctl --user -u cryptogenesis-continuum.service -n 30
python3 -m cryptogenesis.continuum \
  --state "${XDG_STATE_HOME:-$HOME/.local/state}/cryptogenesis-continuum" \
  --show-cycle "$CYCLE_SHA256"
```

The receipt identifies the source observation, previous cycle, archived comparison, evaluator source digests, and mission outcomes. Use the linked replay receipt to inspect the routing and reopen reasons. Inspect mode leaves the state read-only. For a change in verifier or fixed mission code, record the reviewed source identity alongside the new result. The runtime remains confined to public research evidence.

## Exploitation en français

Le collecteur consulte les sources publiques autorisées. Le service hors ligne valide les reçus, traite les changements dans l'ordre et exécute les contrôles associés. Une panne de réseau et un redémarrage du service ne suppriment aucun changement déjà inscrit dans l'historique authentifié par les empreintes. Les essais sur les archives publiques vérifient les signatures de 39 blocs certifiés. Les contrôles de seuil évaluent des modèles explicites. La confirmation du contenu publié, l'indépendance réelle des témoins et l'activation de changements cryptographiques exigent un examen distinct.
