# Governed SOVEREIGN Ω operational tasks

The v1 task interface supports keyless verification of an exact certified native TEST checkpoint. A deterministic coordinator applies signed events to a local SQLite journal. An enrolled worker can be a shell script, a local model or an operator's client. Workers exchange portable JSON documents and detached signatures. Consensus runs in its own processes and custody.

## Enroll a task

Create a `sovereign.operational-task.v1` JSON configuration with these exact fields.

| Field | Value |
| --- | --- |
| `schema` | `sovereign.operational-task.v1` |
| `task` | Unique identifier for the particular obligation |
| `capability` | `verify-native-test-checkpoint` |
| `checkpoint` | Independently retained `chain_id`, positive `height`, `tip` and `state_root` |
| `coordinators` | Four distinct identities mapped to their respective native dual-PQ public key maps |
| `workers` | One to 32 distinct identities mapped to their respective native dual-PQ public key maps |

Use the exact algorithm names in `cryptogenesis.ledger.PQ_ONLY_ALGORITHMS` and the native Base64 public-key encoding. Enroll distinct keys for each task role. Keep these keys separate from transport, validator, governance and spending keys. Calculate the configuration pin with `cryptogenesis.codec.digest("sovereign.operational-task.v1", configuration)` and retain it independently. Verify the checkpoint observation and the set of role holders before distributing the pin. The coordinator stores the journal in a private directory and has no need to load any signing wallet.

Common CLI arguments precede the subcommand.

```sh
python -m qualification.operational_tasks --config task.json --config-pin "$TASK_PIN" init --journal task.db
python -m qualification.operational_tasks --config task.json --config-pin "$TASK_PIN" status --journal task.db --floor "$RETAINED_HEAD"
```

The initial floor is the configuration pin. Retain current journal heads outside the coordinator's storage at assignment, reassignment and completion. A successor status read must find the independently retained head in the authenticated history. A valid journal suffix can advance the floor. The coordinator checks actual acceptance time during live writes and verifies the signed issuance times during replay. Preserve the coordinator's audit and independent head records when operating across an interruption.

## Delegate, monitor and reassign

Each event contains exactly `statement` and `approvals`. The statement has `schema` equal to `sovereign.operational-task-event.v1`, `task_pin`, `previous` equal to the current journal head, `issued_at` in Unix seconds, `action` and `payload`. The `transcript` command writes the domain-separated canonical message for an authorized signer to inspect and sign. A compatible adapter can construct it from the ASCII bytes of `SOVEREIGN/operational-task-event/v1`, a single NUL and the repository's canonical JSON encoding.

The approvals map is keyed by identity, and each approval carries both detached native PQ signatures. Submit through the coordinator's local CLI with `submit --journal task.db --floor "$RETAINED_HEAD" --event event.json`. Keep the signing keys with the role holders.

| Action | Required signatures | Exact payload |
| --- | --- | --- |
| `assign` | Three enrolled coordinators | `worker`, `expires_at` |
| `revoke` | Three enrolled coordinators | `lease` |
| `heartbeat` | Assigned worker | `lease` |
| `complete` | Assigned worker | `lease`, `result` |

Events bind their exact predecessor. The assignment's head becomes the lease identifier. The assignment is valid for at most one hour and heartbeat records activity within that lease. A superseding assignment or revocation fences submissions carrying the old lease. Concurrent writes serialize through SQLite and each submission rechecks the current head inside the write transaction. For a suspected lost response, read back the journal head before forming the next event. Status reports expiration and the last signed heartbeat. A fresh attempt requires a current coordinator quorum.

Use `snapshot --journal task.db --floor "$RETAINED_HEAD" --output successor.db` to create a verified backup. Authenticate the copy against the retained head before resuming writes. For machine replacement fence the old coordinator's writes through its operating authority and use one writable journal. The task protocol has a bounded 256-event history and relies on the independent head record for rollback detection. Actual distributed coordinator failover and cross-administrator fencing require their own qualification.

## Recover from alternate native peers and verify

Bootstrap from a clean working directory using `python -m qualification.component_operator reconstruct --help`. Supply the independently retained TEST genesis, chain ID, exact checkpoint and topology SHA-256. Repeat `--topology` with alternate copies of the same enrolled manifest. Copies can be staged from an independent mirror or offline media. Unavailable copies and bytes that fail the pin are skipped. Any new topology needs independently authorized enrollment and a new trusted pin.

The enrolled observer mTLS leaf connects directly to the numeric endpoints in the topology. Reconstruction tries alternate peers and proof components, checks native certificates, verifies the complete pinned tip and state root, and publishes a keyless store and portable proof archive via an atomic rename. The receipt lists the manifest source for each recovered certificate count. A mismatched terminal checkpoint leaves no published store. This procedure supports observer bootstrap. Validator admission and signing use the separately governed native lifecycle and protected journals.

Any worker can run `verify --archive recovered` with the common task arguments. Submit the resulting `result` commitment in the signed completion. Pass `--archive recovered` to the coordinator's completion submission so it independently replays the same certified state before recording completion. Preserve the exact config, accepted events, evidence and independent head as the handoff record.

## Reproduce the live TEST qualification

Use Python 3.12+, OpenSSL 3.5+, jq and the pinned compute dependency from the repository. Set `SOVEREIGN_TEST_LIBCRYPTO` to the local OpenSSL 3.5+ shared library if it is installed outside the default Linux test path.

```sh
python -m unittest -v tests.test_operational_tasks
```

The disposable acceptance run uses real component peers and native dual-PQ certificates. It terminates a worker process with durable task state, restores the journal to a different path, reassigns the task and rejects the former lease. A second adapter creates its own signed completion. Native peers settle the interrupted funded Job while one peer is offline. A fresh observer verifies through alternate peers and the stopped peer later catches up under its existing custody. These processes and the distribution copies share one machine and administrator. The separate production commissioning, external witness, signer fencing, release and governance succession ceremonies require evidence from their enrolled operators.

## Français

Le protocole de relève délègue une tâche précise de vérification d’un point de contrôle TEST. Quatre responsables sont inscrits et trois doivent signer une affectation ou une révocation. Chaque intervenant utilise deux familles de signatures post-quantiques avec des clés propres à cette fonction. Après une interruption, la relève vérifie le journal à partir de l’empreinte conservée indépendamment. Une nouvelle affectation rend inopérantes les soumissions de l’ancien mandat.

Pour rétablir un observateur, préparez la genèse, le point de contrôle et l’empreinte de la topologie à partir de vos sources authentifiées. Indiquez les copies de repli avec plusieurs options `--topology`. La reconstruction se connecte aux pairs inscrits par TLS mutuel et vérifie les certificats natifs, le dernier bloc et la racine d’état. Le répertoire de sortie est publié après ces vérifications.

La campagne reproductible exécute des validateurs et deux adaptateurs de travail sur un seul hôte. Elle vérifie la continuité d’un Job TEST financé, la relève du journal et la restauration sans clé de validation. La relève interadministrative requiert une cérémonie menée par les responsables inscrits.
