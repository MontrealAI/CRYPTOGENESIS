# SOVEREIGN CONTINUITY ∞ · Replaceable TEST coordination

The operational control journal lets a successor authenticate task state and service locations using an independently retained configuration pin and journal head. The native chain and its exclusive signer journals run separately. The TEST profile verifies exact certified native checkpoints and can perform recurring keyless backups following a signed control checkpoint.

## Authentication and recovery

The canonical control configuration has schema `sovereign.operational-control.v1`, a `domain` identifier, `lease_seconds` between 10 and 3,600, and the v1 keyless task configuration in `task`. Retain the commitment `cryptogenesis.codec.digest("sovereign.operational-control.v1", config)` independently as the initial floor. Pin the task's exact chain, height, tip and state root during enrollment.

Each journal line is a canonical certificate with `statement`, `current`, `incoming` and `worker`. A statement binds the configuration pin in `control`, the `previous` head, `revision`, `epoch`, `issued_at`, `action` and `payload`, with schema `sovereign.operational-control-entry.v1`. Each detached approval includes both enrolled native PQ signature families. The signature transcript binds the purpose `current`, `incoming`, `worker` or `worker-possession` before the canonical JSON bytes. The public head is the statement's domain-separated commitment. Use the signed certificate and a separately retained head to authenticate a copy.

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
| `replace-workers` | Three current coordinators sign the full replacement policy. Every new or rekeyed worker signs the exact statement under `worker-possession`. Retirement or rekeying clears that worker's lease. The coordinator generation stays the same and the certified revision advances. |
| `complete` | The current worker signs `lease` and `result`. Three current coordinators verify the exact native TEST archive independently and certify the completion while the lease is live. A retry of that same certified statement appends no event. |

Use `init-votes` once per coordinator identity, then use `vote` on that identity's exclusive durable journal and wallet. Collect the detached approvals into the certificate and apply with `commit --entry entry.json`. The local writer serializes and atomically publishes the new prefix. Each coordinator's vote journal reserves one child per certified predecessor. Preserve it through machine recovery, and physically fence old custody before transferring a signer. Quorum intersection assumes no more than one faulty signer in each four-member cohort and exclusive durable votes by honest signers. If proposals split the available votes, this bounded protocol halts. It has no view-change protocol. It retains up to 48 entries and has no automated epoch compaction.

A scheduler can poll `schedule` and offer its output to the three authorized coordinators. It returns a deterministic successor after expiry and no proposal while a lease is active or the task is complete. Workers can verify their task and archive using `status` and `verify --archive`. In the qualified workflow, a separate script signs the dedicated worker transcript. Task completion changes one quorum-certified result. The interface dispatches no arbitrary external operation. General exactly-once execution across external deployment, messaging or payment systems requires separately qualified target-side idempotency and fencing.

### Admit an independently implemented worker

Give `propose-workers --workers policy.json` the complete map of desired worker identities and their public `ml-dsa-65` and `slh-dsa-sha2-128f` keys. The printed unsigned statement binds the independently pinned configuration and exact predecessor. Each new or rekeyed worker runs `worker-proof --role ID --wallet PRIVATE_WALLET --statement proposal.json`. An interoperable client may sign the same canonical bytes using the `worker-possession` transcript and return the identical role-keyed signature shape. Combine those public proof fragments into a single map for `vote --purpose current --worker-proof proofs.json`. Collect the three coordinator approvals and commit the certified event. The next eligible worker lease comes from `schedule`. For completion, `worker-proof` additionally requires `--archive` and verifies the pinned native TEST result before signing the `worker` transcript.

Replacement roles cannot share a coordinator identity or reuse retired keys. Keeping an unchanged worker policy preserves that worker's current lease. The archive verifier continues checking custody separation across native history, including all past and present control keys. Older clients replay earlier entries and halt at an unrecognized certified action. Enroll upgraded TEST verifiers before proposing the new action.

### Export, restore and inspect offline

```sh
python -m qualification.operational_sync --config control.json --pin "$CONTROL_PIN" \
  --journal control.jsonl --floor "$RETAINED_HEAD" export-recovery --output continuity.recovery

python -m qualification.operational_sync --bootstrap continuity.recovery --pin "$CONTROL_PIN" \
  --journal restored.jsonl --floor "$RETAINED_HEAD" restore-recovery

python -m qualification.operational_sync --bootstrap continuity.recovery --pin "$CONTROL_PIN" \
  --journal restored.jsonl --floor "$RETAINED_HEAD" status --format html --lang en > continuity-en.html
```

The [resilience review](SOVEREIGN-RESILIENCE.md) adds the pinned risk register and TEST stress scenarios to this same offline readback.

Use `--lang fr` for the French readback. The same command without `--format html` returns JSON for independent clients. The first line of a `sovereign.operational-recovery.v1` file is canonical JSON with `control`, `head`, `journal_bytes`, `journal_sha256` and `schema`. The remaining bytes are the exact certified NDJSON journal. Independently retain `CONTROL_PIN` and `RETAINED_HEAD` outside the recovery file's distribution path. Restore verifies both, authenticates every certificate, refuses incompatible history and retains any more advanced comparable local journal. The file contains only the public control configuration and journal. Retain native public history and separately protected signing custody through their established recovery procedures.

| Plane | Independently retained input | Responsibility |
| --- | --- | --- |
| Native consensus | Chain identity, genesis and witnessed checkpoint | Validators certify the native state. The keyless reader checks the public history. |
| Discovery and communication | Initial pinned topology, valid control catalog and TLS leaf pins | Mirrors distribute public data. Transport uses its existing enrolled identities. |
| Operational coordination | Configuration pin, certificate history and current checkpoint floor | The enrolled control quorum certifies assignments and changes of worker or coordinator. |
| Governance and custody | Enrolled role keys, exclusive vote journals and the applicable governance policy | Role holders authorize their own transitions and retain exclusive protected material. |
| Distribution and recovery | Reviewed source, exact artifact commitments and offline recovery file | An operator verifies the installation and restores a comparable journal from public records. |
| Observability | Independently retained verification inputs and current operator receipts | The CLI and HTML show certified control state. Live reachability and backup operation have separate evidence. |

Retain the bootstrap package, verified application, and pins outside the original publisher's failure domain. Both mirror recovery and offline restoration require the configuration pin and verifiable journal. Only the mirror route requires a reachable service. Keep the independently witnessed native state archive separate so either recovery path can execute without the original coordinator. Review pinned sources and release provenance under the existing publication procedure. The [TUF specification](https://theupdateframework.github.io/specification/latest/) provides a reference for software distribution trust and rollback controls. [SLSA Build Provenance](https://slsa.dev/spec/v1.2/build-provenance) describes how to bind artifacts to their builder and inputs. [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final), [crypto agility guidance](https://csrc.nist.gov/pubs/cswp/39/upd1/considerations-for-achieving-cryptographic-agility/final), and [key management guidance](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) inform the independent software and custody review. This control format implements native quorum verification and a retained history floor within its TEST scope.

## Discovery and native recovery

A service record names one `kind`, `domain` and `locator`. Supported kinds cover journal mirrors, validators, domains, observers, operators, mirrors and capabilities. Service records provide discovery hints. Native membership, observer eligibility and all signing authority come from their existing enrollment and verification paths.

The opt-in observer route adapter accepts a verified control journal and independently retained floor together with the existing pinned component topology. Use `--control-store` for a transactional journal. A current catalog can move the address or port of an already enrolled role in the configured domain. The enrolled TLS identity and leaf pins are preserved, and finality still uses the native certificates and the independently retained checkpoint. See `python -m qualification.component_operator reconstruct --help`.

## Continuing TEST operation

1. Import the existing signed journal into a new transactional store with `init-store --legacy control.jsonl`. Use `--config control.json --pin "$CONTROL_PIN" --store control.sqlite --floor "$RETAINED_HEAD"` before the subcommand. Confirm the imported head against the retained floor. Use the same store options for routine operations.
2. Prepare `propose-checkpoint`, gather three current coordinator votes, and commit the assembled certificate. Its projection binds the verified authorization and task state to the authenticated predecessor. This enables the continuing journal while retaining the original certificates and configuration. Upgrade the authorized TEST clients before signing this action.
3. Poll `supervise --renew-before 120 --lifetime 3600` from an authorized scheduler. It returns a catalog renewal proposal as expiration approaches, an eligible assignment proposal, or JSON `null`. The signed renewal extends the existing catalog at the exact current head. Catalog changes still use the existing publication or coordinator transition. Retain exclusive signing journals at each enrolled coordinator.
4. After a certified completion, use `propose-task --checkpoint checkpoint.json` with a strictly later checkpoint on the same enrolled native TEST history. The checkpoint has `chain_id`, `height`, `tip`, and `state_root`. Each coordinator supplies `--archive` to verify the public native archive before voting for the next task. The three approvals certify the new task. Its identifier is the new control head.
5. After the quorum certifies an assignment, run `execute-backup --archive public-native --output native-backups`. The command reads public artifacts and returns the archive directory and a result commitment tied to the task. The assigned worker verifies the output archive before signing completion. A client can sign the documented worker transcript with its own enrolled keys. Coordinators independently supply the completed output directory to `vote --archive` and verify the exact result before committing the certificate.
6. Schedule `archive-store --output NEW_DIRECTORY` to retain a newly verified export. It exercises a clean restoration before publishing the export. Keep its verified terminal head through an independent channel. On a recovery host with the reviewed verifier, use `--bootstrap NEW_DIRECTORY --pin "$CONTROL_PIN" --store recovered.sqlite --floor "$RETAINED_HEAD" restore-store`. Use `status --format html --lang en` or `--lang fr` with the same inputs to inspect the recovered state.

Each archive segment contains up to 48 certificates and occupies up to 8 MiB. The archive carries the original configuration and all signed entries in order. Verification currently replays the complete authenticated prefix. Measure storage growth, replay time and independent origin availability before selecting production retention and recovery service objectives. The existing mirror reader handles the flat journal. Segmented archives use the offline restore interface.

The only recurring task accepts the enrolled valueless TEST native history. The task lease, worker proof and control quorum cover the scoped backup result. Institutional mandates, Founder Authority, monetary ownership, native consensus and SOV activation require their respective protected authorization paths.

## Qualification scope

Run `python -m unittest -v tests.test_operational_control tests.test_operational_store tests.test_operational_federation` with Python 3.12+, OpenSSL 3.5+, jq and the repository's pinned compute dependency. Provide `SOVEREIGN_TEST_LIBCRYPTO` if the OpenSSL shared library is outside the Linux test default path.

The live test uses one administered machine. It exercises separate worker processes, loopback mirror shutdown, authenticated state recovery and two coordinator transitions. The native TEST network keeps settling a funded Job while a validator and worker are offline. A keyless observer connects through an authenticated replacement route. This proof leaves live AI-provider withdrawal, independently administered hosts, physical custody, production distribution and production governance to their respective authorized ceremonies.

The federation regression uses two certified native TEST committees and a single authorized local operator. It carries an outstanding native entitlement through a dual-quorum coordinator transition and a destination restart, then settles the entitlement and independently reconciles the shared supply from both histories. The TEST registry commits fixed validator rosters. Governed changes to that native registry need separate qualification.

## Français

Le journal de contrôle TEST authentifie la relève des responsables, des intervenants et des adresses de service. Trois responsables sortants et trois entrants doivent signer la relève. Une affectation expirée déclenche une proposition déterministe et le nouveau mandat invalide les soumissions liées au précédent. Les adresses de découverte guident la connexion. L’inscription native, les clés TLS épinglées et les certificats de consensus établissent séparément l’identité et l’autorité. La qualification décrite s’exécute sur un seul hôte administratif.

Pour inscrire un nouvel intervenant, préparez la liste complète des identités et clés publiques avec `propose-workers --workers politique.json`. Utilisez `worker-proof` pour obtenir la preuve de possession par le nouvel intervenant. Trois responsables inscrits doivent vérifier toutes les preuves et signer la même proposition avec `vote --purpose current --worker-proof preuves.json`. Appliquez le certificat avec `commit` et obtenez le prochain mandat avec `schedule`. La révocation ou le remplacement des clés annule le mandat de l’intervenant visé. Pour signer un résultat, l’intervenant affecté utilise `worker-proof --archive` avec l’archive TEST exacte. Les opérateurs mettent à jour les vérificateurs TEST avant d’admettre la nouvelle action.

Conservez les paramètres et le journal publics avec `export-recovery --output continuite.recovery`. Obtenez `CONTROL_PIN` et `RETAINED_HEAD` par un canal indépendant. Sur le poste de relève, passez `--bootstrap continuite.recovery` et exécutez `restore-recovery` sur le journal local. Le vérificateur contrôle les deux ancrages et chaque certificat. Il conserve tout journal local valide qui prolonge le même historique. Les journaux de signature et les clés privées demeurent chez leurs détenteurs autorisés. Pour consulter l’état authentifié dans un navigateur hors ligne, exécutez `status --format html --lang fr`. La progression et la disponibilité en direct exigent leurs propres preuves d’exploitation.

Pour poursuivre l’exploitation TEST, importez le journal signé avec `init-store --legacy control.jsonl`, puis faites certifier la proposition `propose-checkpoint` par trois responsables. Le superviseur propose le renouvellement du catalogue ou le prochain mandat. Après chaque achèvement certifié, les responsables vérifient l’archive native avant de signer la proposition du prochain point de contrôle. L’intervenant désigné réalise et vérifie la sauvegarde, puis signe le résultat avec ses propres clés. Planifiez `archive-store` pour produire une archive segmentée vérifiée et conservez le dernier ancrage par un canal indépendant. Sur un poste de relève, `restore-store` authentifie l’ensemble des certificats avant de publier un nouveau journal. Les autorisations institutionnelles et monétaires suivent leurs parcours protégés.
