# Prague V5 worker supervisor qualification

The opt-in Linux launcher prepares a dedicated request-blind Python process per slot. Its control socket carries one launch command and a fresh Unix socket descriptor. A child receives the descriptor on its standard input and output, closes every higher descriptor, and runs the existing one-shot Prague V5 worker. The broker retains authenticated account and slot lookups. Each child gets the existing CPU, memory, file-size and seccomp limits and its own address space. The parent and the child bind their lifetime to their respective parent process. A Linux pidfd identifies each guest during termination and cleanup.

The launcher verifies supplied specification and dependency commitments and the pinned installed versions at readiness. It only accepts the exact Prague V5 launch shape. The pool admits up to its configured slot count, caps configuration at eight slots and gives immediate backpressure when no slot is free. A deadline terminates a stalled child even if the broker is waiting on other work. A dead slot refuses service. The operator can explicitly start a clean pool or select the original one-shot launcher. Each option retains the broker's original validation and transaction effect rules. The V5 broker and worker source files and authenticated profile identity are byte-identical to the published baseline.

## Local results

| Control | Result |
| --- | --- |
| Full frozen history and economic reconciliation | 43 original certificates, all 28 outcomes exact, 135 fresh children, 7.794 s |
| Automated controls | Seven passed on Linux x86-64 with Python 3.12.16 |
| Concurrent exact-output control | 40 distinct children with exact isolated authenticated reads |
| Fatal supervisor loss | In-flight broker call refused, pidfd confirmed child termination, clean explicit restart and stock replay agreed |
| Fatal broker process loss | Both the supervisor and its blocked guest terminated |
| Descriptor isolation | Only descriptors 0, 1 and 2 remained in the guest and no guest socket or broker canary remained in the supervisor |
| Source and dependencies | Altered specification and altered dependency pins each prevented readiness |
| Metering and resource exhaustion | The stock gas-exhaustion result matched and a deliberately lowered broker reply budget caused refusal followed by exact recovery |
| Deadline and bounded pressure | 395 excess offers refused over 10.022 s with both slots held, then both blocked children were killed and reaped at 17.019 s |
| Sustained actual writes | 2,362 exact authenticated write effects and 9,482 explicit capacity refusals across 11,844 offers in 20.025 s, with zero other failures |

The sustained test used eight concurrent offerers, two slots and CPUs 0 and 1. Accepted exchange latency was 14.080 ms p50, 21.374 ms p95 and 32.689 ms p99. Refusal latency was 0.078 ms p50, 0.181 ms p95 and 0.707 ms p99. Broker CPU was 2.297 s and child CPU was 31.902 s. Peak RSS for the broker was 23,316 KiB and the reported child-family peak was 48,448 KiB. The latter is the operating-system peak for the largest reaped child process, without summing shared pages or concurrent RSS. Each accepted exchange incremented a uniquely identified synthetic predecessor word and matched the independently computed output, read set and write delta. These measurements cover isolated broker exchanges on one machine. Finalized chain throughput and distributed governance have their own qualification gates. [Sustained samples](sustained-control.json)

The earlier control correctly refused supervisor loss. Its first test harness assumed the asynchronous signal would always arrive before a second normal state read and failed on the observed callback count. The final control synchronizes on supervisor exit and a pidfd before checking the affected broker action. During hardening, startup cleanup also changed to close the broker's duplicate control endpoint before waiting for readiness, permitting immediate negative startup results. [Earlier test record](earlier-test-run.log)

The maintained candidate is opt-in. Production qualification still requires genuine independent security review, verified deployment artifacts and host support, a long-duration operations run and governed integration. Linux supervision depends on pidfds, seccomp, procfs and a process reaper for hard-kill orphans. Initial readiness verifies pinned profile inputs and installed version metadata. The full software supply-chain proof includes independently authenticated distribution binaries and deployment controls.

## Extended overload control

The published research source at `ec94c32f326b3463de549c3435415b021f11dbad` ran its existing authenticated-write control for 180 seconds on two CPUs with two slots and eight offerers. The offer limit was 20,000 per caller. All **21,340** admitted exchanges matched the expected authenticated updates. The pool refused **85,149** offers through the capacity check and recorded **zero** other failures. A post-load exchange matched the stock worker. Accepted p50, p95 and p99 were **14.09 ms**, **20.57 ms** and **29.21 ms**, respectively. The scope is local Prague V5 broker exchanges. [Measured counts, latency, CPU, memory and source hashes](sustained-180s.json)

Le contrôle de trois minutes sur deux processeurs a vérifié **21 340** écritures et enregistré **85 149** refus de capacité attendus, sans autre erreur. L'exécution après la charge correspond au moteur d'origine. La qualification de production requiert toujours une revue indépendante et une exploitation prolongée sur les hôtes pris en charge.

## Installed history recovery under sustained verification

The installed research wheel completed 48 cold replays of the full certified application history in a little over three minutes. The two lanes checked 2,064 certified heights and 1,344 outcomes across the repeated replays. All three planned supervisor interruptions terminated their guests, refused completion without publishing a result, and recovered on the next verified replay. [Complete local pressure and recovery control](history-pressure/README.md)

## Reproduce

Run from a source checkout and a clean virtual environment with the pinned Prague requirements. The preserved historical replay inputs, opening, terminal and economic report pins come from the earlier qualification. [Original frozen evidence](https://github.com/MontrealAI/CRYPTOGENESIS/tree/710ff5ea71ebc87a085f023d7dc6755618514c09/docs/evidence/sovereign-acceleration)

```shell
sha256sum -c docs/evidence/sovereign-acceleration/worker-supervisor/SOURCE-SHA256SUMS
export PYTHONPATH="$PWD"
suite=qualification/agijobmanager_head_to_head/acceleration
python -m unittest tests.test_prague_worker_supervisor -v
python "$suite/supervisor_capacity_control.py" --output "$OUT/capacity.json"
taskset -c 0,1 python "$suite/supervisor_sustained_control.py" --output "$OUT/sustained.json"
```

Repeat the three-minute control with the following invocation from the same verified source checkout.

```shell
taskset -c 0,1 python - --output "$OUT/sustained-180s-result.json" <<'PYTHON'
from qualification.agijobmanager_head_to_head.acceleration import supervisor_sustained_control as control

control._DURATION_NS = 180_000_000_000
control._MAX_PER_CALLER = 20_000
control.main()
PYTHON
```

For the historical replay, pass the previous `profile_replay.py` input and report pin arguments to `supervised_replay.py`. Supply `--specification` and `--dependencies` from the trusted V5 profile plus the explicit signature provider and output path. The exact values are recorded in [the replay record](frozen-history-replay.json). Repeat the same pinned inputs using `profile_replay.py` and the default one-shot worker for the fallback.

## Résumé et reproduction

Le lanceur Linux optionnel démarre un processus enfant neuf pour chaque exécution V5. Le superviseur reçoit uniquement un descripteur de socket, tandis que le courtier conserve les données de la requête et contrôle les lectures authentifiées. Les limites, le filtre seccomp et la validation V5 restent applicables. Les tests couvrent la perte brutale du superviseur ou du courtier, la terminaison des enfants, l'isolation des descripteurs, les limites de capacité et le retour explicite au lanceur d'origine.

Le rejeu a authentifié 43 certificats et réconcilié les 28 résultats en 7,794 s. En 20,025 s, le contrôle local à deux créneaux a vérifié 2 362 effets d’écriture et enregistré 9 482 refus de capacité, sans autre erreur. Ces mesures portent sur les échanges locaux avec le courtier. La revue de sécurité indépendante, l'exploitation de longue durée et l'intégration gouvernée restent requises pour la production. Les commandes ci-dessus reproduisent les contrôles avec le même profil V5.
