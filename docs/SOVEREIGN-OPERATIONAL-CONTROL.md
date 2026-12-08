# SOVEREIGN CONTINUITY ∞ · Replaceable TEST coordination

The operational control journal lets a successor authenticate task state and service locations using an independently retained configuration pin and journal head. The native chain and its exclusive signer journals run separately. This TEST profile delegates one capability, keyless verification of an exact certified native TEST checkpoint.

## Authentication and recovery

The canonical control configuration has schema `sovereign.operational-control.v1`, a `domain` identifier, `lease_seconds` between 10 and 3,600, and the v1 keyless task configuration in `task`. Retain the commitment `cryptogenesis.codec.digest("sovereign.operational-control.v1", config)` independently as the initial floor. Pin the task's exact chain, height, tip and state root during enrollment.

Each journal line is a canonical certificate with `statement`, `current`, `incoming` and `worker`. A statement binds the configuration pin in `control`, the `previous` head, `revision`, `epoch`, `issued_at`, `action` and `payload`, with schema `sovereign.operational-control-entry.v1`. Each detached approval includes both enrolled native PQ signature families. The signature transcript binds the purpose `current`, `incoming` or `worker` before the canonical JSON bytes. The public head is the statement's domain-separated commitment. Use the signed certificate and a separately retained head to authenticate a copy.

Configure up to eight alternate bootstrap routes serving the exact journal file. The recovery reader also visits unexpired certified journal routes it discovers. A mirror serves bytes and holds no task or consensus authority. A locally hosted fixture may use numeric loopback HTTP. Remote origins use HTTPS with standard certificate validation. Response size and connection time are bounded. The reader compares authenticated histories, refuses a conflicting certified prefix, and requires the retained floor. Keep current independent head records and at least one reachable mirror with the relevant suffix.

```sh
python -m qualification.operational_sync --config control.json --pin "$CONTROL_PIN" \
  --journal control.jsonl --floor "$RETAINED_HEAD" recover \
  --origin "$MIRROR_A" --origin "$MIRROR_B" --poll-seconds 5

python -m qualification.operational_sync --config control.json --pin "$CONTROL_PIN" \
  --journal control.jsonl --floor "$RETAINED_HEAD" status
```

The served bundle contains public data. Workers and coordinator signers keep their private evidence and keys outside mirror roots. Publishing a validated copy needs no signing wallet.

## Authority, expiry and completion

| Action | Authority and transition |
| --- | --- |
| `publish` | Three of four current coordinators certify `catalog` and `valid_until`. The catalog contains role and domain tags and service locations. |
| `assign` | Three of four current coordinators sign the deterministic `schedule` proposal with one `worker` field. The current lease must have expired or been cleared by succession. The new head becomes the lease. |
| `rotate` | Three outgoing and three incoming coordinators sign the exact same statement under distinct purposes. The payload includes four fresh `coordinators`, a sorted subset of enrolled `workers`, `catalog` and `valid_until`. It advances the epoch and clears the old lease. |
| `complete` | The current worker signs `lease` and `result`. Three current coordinators verify the exact native TEST archive independently and certify the completion while the lease is live. A retry of that same certified statement appends no event. |

Use `init-votes` once per coordinator identity, then use `vote` on that identity's exclusive durable journal and wallet. Collect the detached approvals into the certificate and apply with `commit --entry entry.json`. The local writer serializes and atomically publishes the new prefix. Each coordinator's vote journal reserves one child per certified predecessor. Preserve it through machine recovery, and physically fence old custody before transferring a signer. Quorum intersection assumes no more than one faulty signer in each four-member cohort and exclusive durable votes by honest signers. If proposals split the available votes, this bounded protocol halts. It has no view-change protocol. It retains up to 48 entries and has no automated epoch compaction.

A scheduler can poll `schedule` and offer its output to the three authorized coordinators. It returns a deterministic successor after expiry and no proposal while a lease is active or the task is complete. Workers can verify their task and archive using `status` and `verify --archive`. In the qualified workflow, a separate script signs the dedicated worker transcript. Task completion changes one quorum-certified result. The interface dispatches no arbitrary external operation. General exactly-once execution across external deployment, messaging or payment systems requires separately qualified target-side idempotency and fencing.

## Discovery and native recovery

A service record names one `kind`, `domain` and `locator`. Supported kinds cover journal mirrors, validators, domains, observers, operators, mirrors and capabilities. Service records provide discovery hints. Native membership, observer eligibility and all signing authority come from their existing enrollment and verification paths.

The opt-in observer route adapter accepts a verified control journal and independently retained floor together with the existing pinned component topology. A current catalog can move the address or port of an already enrolled role in the configured domain. The enrolled TLS identity and leaf pins are preserved, and finality still uses the native certificates and the independently retained checkpoint. The four control-journal options are available through `python -m qualification.component_operator reconstruct --help`.

## Qualification scope

Run `python -m unittest -v tests.test_operational_control` with Python 3.12+, OpenSSL 3.5+, jq and the repository's pinned compute dependency. Provide `SOVEREIGN_TEST_LIBCRYPTO` if the OpenSSL shared library is outside the Linux test default path.

The live test uses one administered machine. It exercises separate worker processes, loopback mirror shutdown, authenticated state recovery and two coordinator transitions. The native TEST network keeps settling a funded Job while a validator and worker are offline. A keyless observer connects through an authenticated replacement route. This proof leaves live AI-provider withdrawal, independently administered hosts, physical custody, production distribution and production governance to their respective authorized ceremonies.

## Français

Le journal de contrôle TEST authentifie la relève des responsables, des intervenants et des adresses de service. Trois responsables sortants et trois entrants doivent signer la relève. Une affectation expirée déclenche une proposition déterministe et le nouveau mandat invalide les soumissions liées au précédent. Les adresses de découverte guident la connexion. L’inscription native, les clés TLS épinglées et les certificats de consensus établissent séparément l’identité et l’autorité. La qualification décrite s’exécute sur un seul hôte administratif.
