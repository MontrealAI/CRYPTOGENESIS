# Partitioned account and application state

The experimental `sovereign-state` command builds a searchable, disk-backed projection of a certified valueless native checkpoint. It preserves the complete account, contract, job, grant, receipt, EVM and active-commission sections present in the signed snapshot. The terminal projection reconciles account balances, contract balances, job escrow and EVM balances with the opening native supply. Monetary authority and consensus remain with the chain that certified the original checkpoint.

## Install and import

Install the repository's Python package in an isolated environment. Obtain genesis and the native snapshot from a qualified operator. Independently retain the native head containing `chain_id`, `height`, `block_id` and `state_root` from trusted finality or the witness procedure in the operator manual. Accepting these values from the same untrusted download removes the trust anchor.

```sh
sovereign-state import ./projection --snapshot ./snapshot --genesis ./genesis.json --pins ./trusted-head.json --bits 4 --max-records 64
```

Repeat until `cursor.complete` is true. Reopening the same directory resumes from the last committed partial page. Read the section counts and custody buckets in the final receipt. A partial root is unsuitable for native queries. For independent reproduction, rebuild in another directory from the same verified inputs. Using another physical prefix width exercises the layout-invariance check. Both completed roots must agree.

```sh
sovereign-state discover ./projection --root "$SOV_PROJECTION_ROOT" --section accounts --limit 16
sovereign-state proof ./projection --root "$SOV_PROJECTION_ROOT" --section accounts --identity "$SOV_ACCOUNT" > account-proof.json
sovereign-state verify account-proof.json --root "$SOV_PROJECTION_ROOT" --section accounts --identity "$SOV_ACCOUNT"
```

Follow each discovery response's `next.slot` and `next.after` with `--slot` and `--after`. Discovery lists candidate identifiers. The proof authenticates individual values and absence against the independently reproduced projection root. Verifying completeness of the list or recovering after data loss requires reconstruction against the authenticated native snapshot.

The same command accepts checkpoints from the governed native account writer. The importer starts each slice at the certified radix root, authenticates the path to its saved prefix and resumes at the saved row within that bucket. A terminal account count check precedes completion of the application pages and the original supply audit. A different native head requires a fresh projection directory. The observer needs the manifest and genesis at each invocation. Individual account objects can arrive on demand, provided the source retains them.

To measure a published native account expansion campaign, use its genesis, snapshot and certified wallet proof, plus a separately retained head. The report records total time, slice latency, reads, bytes, local disk use and a comparison of the final wallet record with its native proof.

```sh
python -m qualification.partitioned_checkpoint --history ./account-campaign --pins ./trusted-head.json --destination ./measured-projection
```

## Resource boundaries and recovery

The logical tree uses domain-separated SHA-256 path, leaf, fork and empty-node hashes. Empty paths are implicit. Each witness carries at most 256 nonempty siblings and each shard stores only leaves and binary forks. The first zero to eight key bits select physical SQLite files. Changing this width changes the files and leaves the logical root and proof format identical. The operating system, free space, I/O budget and tested SQLite limits still constrain each deployment.

Each import call admits up to 128 rows. Each individual shard transaction uses at most eight attached files and a two-MiB total encoded-value budget. Each record is capped at 512 KiB to leave room for the portable proof. The directory, records, names, shard commitments and cursor commit together under SQLite's multi-file rollback journal and full synchronization. Run on a local filesystem with SQLite-supported atomic locking and flush semantics. A failed or stale write may be retried using the new verified cursor. A missing or mismatched shard fails closed. Recover from the authenticated native snapshot into a fresh directory and check the root before serving queries. Preserve the original checkpoint, genesis, finality references and any separate authorities.

## Qualification scope

The source profile retains its original validator admission rules and monolithic execution path. Projecting an account or contract row measures storage and lookup. Consensus admission, native transaction throughput, data availability across independent operators and governance approval of a different state commitment each require separate qualification. This command has no signer or financial activation interface. A migration of the canonical writer requires authenticated authorization, compatible proof and custody rules, full differential execution, and recovery evidence.

To replay every migrated record of an actual existing history and compare one physical prefix with sixteen, use the first command below. The second measures synthetic records and ordinary indexed SQLite on the same host. The comparator provides local lookup with no portable cryptographic witness. The measurement includes encoded writes, database synchronization, proof construction and independent verification as separate costs. The storage benchmark uses zero-balance rows with minimal metadata and makes no claim about account registration or contract execution.

```sh
python -m qualification.partitioned_replay --history ./history --pins ./trusted-head.json --destination ./replay-results
python -m qualification.partitioned_state ./benchmark --accounts 33001 --contracts 1009 --bits 3
```

[Guide français](STELLAR-ETAT-PARTITIONNE.md)

## Governed expansion of the native application's reservation

A valueless genesis may explicitly enroll the `application-storage` capability, its separate reviewer policy and an existing native Compute reservation. Enrolled networks can grow their reserved pages and bytes within the installed physical profile. The signed motion binds the outgoing native tip, height, state root, previous descriptor, constitution, implementation source, dependencies, qualification evidence and exact next reservation. A governor quorum, the designated application-storage reviewer and native finality authorize the change. Existing contracts, escrow, balances and permissions carry forward; each new action still undergoes native admission and metering. The presently qualified resource envelope is 160 application pages. Enlarging the installed physical profile requires a further implementation and qualification.

```sh
sovereign-state propose-reservation --history ./history --pins ./trusted-head.json --pages "$APP_PAGES" --reserved-bytes "$APP_BYTES" --source "$AUDITED_SOURCE" --dependencies "$DEPENDENCY_COMMITMENT" --evidence "$QUALIFICATION_COMMITMENT"
python -m qualification.storage_reservation ./storage-history
python -m qualification.storage_reservation_replay ./storage-history --pins ./trusted-head.json --source "$AUDITED_SOURCE"
```

The first command emits an unsigned motion. The qualification command creates a fresh valueless history, registers 48 productive contracts, expands the reservation with independently keyed test authorities, registers through 64, settles outstanding work and checks conflicting disconnected payment claims on one native history.
