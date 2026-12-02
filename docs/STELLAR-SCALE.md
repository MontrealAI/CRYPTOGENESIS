# Capacity and continuity of the valueless software

[Français](STELLAR-SCALE-FR.md) · [Public qualification matrix](PUBLIC-TESTNET-MATRIX.md) · [Measurements](../evidence/stellar-scale/measurements.json)

These successor experiments use public fixtures and require no financial network. The measurements below came from one administrator on one Linux host. A boundary on a particular request can protect a much larger service. A maximum number of entries in canonical state needs an explicit migration with preservation of the original state and its outstanding rights.

## Seven architectural boundaries

| Original boundary | Implementation and measured envelope | Exhaustion, continuity and outstanding requirement |
|---|---|---|
| SS-01 · 128 historical commissions | The write-once archive retains paid and expired identities. Signed storage growth opened 129 concurrent funded native Jobs. In a separately funded Prague application on the native ledger, a Merkle-sum root reserved 4,097 simultaneous one-unit obligations. Two claims settled under dual review and the remaining 4,095 units were refunded at expiry. All 4,097 inclusion paths and 18 certified blocks were replayed. | The original reserve’s active map still admits at most 256 pages of 16. The application pool has its own custody and spending authority. In this deployment it admits up to 8,192 positions per pool and 32 simultaneous first reviews. A governed migration of existing reserve obligations into a different writer remains open. |
| SS-02 · 48 transitions | The enrolled native registry folds every group of 16 transitions into its prior checkpoint. The successor reader independently replayed 65 signed changes of test evidence, finding 64 archived, one hot and conserved opening supply. A 30,022-byte receipt reproduced segment four at its separately selected endpoints. | Closed segments can be reproduced from the original seals. An incomplete, reordered or substituted segment fails verification. Twenty-four simultaneously active slots are still a profile budget. Distinct implementations previously enacted on one history include cryptography, consensus, storage and networking. The 65 review renewals exercise capacity. |
| SS-03 · 128 catalogue entries | Certified cursor paging already covered 129 distinct assets. The successor builds an ordered disk index from all sealed native descriptions at a pinned head. Nine independently serviceable disk partitions served all 129 native records against one checkpoint. Exact-name pages include both neighbors and their authenticated positions. This also proves absence. Measured populations comprise 129 certified assets and a separate 16,384-row structural index. | Pages return at most eight matches. Rebuild and separately retain the derived checkpoint before relying on completeness. Query cost grows logarithmically per witness. Global index construction and native replay still require complete inputs. Cross-domain indexing, ranked semantic search and a production data-availability agreement remain open. |
| SS-04 · 32 agent steps | The original bounded mission DAG coexists with persistent native economic mandates. Work, expiry, grants, fees, revocation and cumulative spending can be recovered by replay. A separate native campaign recovered 34 one-operation stages in 55 certified blocks. A distinct structural run reconstructed 1,025 stages across 65 bounded sessions. A nested owner charter joined two procurement grants and two signing delegates under one cumulative limit. The read-only companion below consumed 40 authorized plan links on one certified snapshot. | An exhausted grant or changed source requires separate authority. Verified read-only composition confers no spending rights. Unbounded hierarchies of independently spending agents have no production qualification. |
| SS-05 · 1,024 accounts | Sustained finality supports the 32,768-account authenticated-page profile. The public registration campaign reached 1,027 accounts with 323 signed registrations and 324 native certificates. The disk-backed observer projected 131,073 synthetic accounts. | Admission fails when the profile is exhausted. Existing accounts and supply persist. This profile still materializes global native state. Qualify a partitioned consensus writer with per-shard recovery, balance proofs, adversarial availability and whole-supply reconciliation before increasing the operating claim. |
| SS-06 · 48 contracts | Signed pooled storage reservations admit more than the static default. A public native history sealed 129 different contracts and exercised the 129th. A 71-block native history grew the reserved pool from 48 to 64 contracts under quorum and separate domain review. A funded 15-unit escrow survived and settled. Two competing signed cross-partition payments shared a nonce; only one settled. The expanded valueless physical profile enrolls at most 160 application pages. The observer additionally projected 4,097 synthetic contract records. | A new contract must reserve enough room for eventual record growth. Independent execution adapters, storage proofs and cross-version replay must qualify every replacement. A structural disk index adds no canonical contracts. |
| SS-07 · Eight nested calls | Two certified Wasm guests executed eight synchronous frames and refused the ninth. A read-only plan ran 40 steps in five pages and resumed after step 16. On a separate certified [Prague history](PRAGUE-SYNCHRONOUS-FRAMES.md), an authorized calibration contract committed transactions with 9, 10 and 12 synchronous frames. The 12-frame call produced 24 ordered events. Six rejected calls preserved application state and emitted no surviving events. | Wasm retains its eight-frame synchronous bound. Its read-only plan pins code, epoch, dependencies, state root and fuel, and discards an incomplete page. The Prague application caps each transaction at twelve frames within its approved gas budget. General cross-contract reentrancy and deeper Wasm mutation require separate qualification. |

The [separate source commits](STELLAR-SOURCE-REPLAY.md), [seven-campaign qualification](STELLAR-QUALIFICATION.md), [durable commission history](COMMISSION-ARCHIVE-INDEX.md) and [pre-funded procurement](COMMISSION-POOL.md) can be independently replayed. Two native reviewer messages for a one-unit test payout consumed 220,006 test units in the tested Prague fee policy. SQLite matched all 17 signed decisions.

### Native payment execution

The sustained writer isolates payment records before changing balances or nonces. It reuses account-page commitments only when the complete ordered page refers to the same records. A registration can shift the page boundaries. Checkpoint recovery owns a detached copy of the fetched records before they enter the cache. The signed state root and published proof formats follow the existing canonical encoding.

The current native writer still enumerates accounts for page ordering and whole-supply reconciliation. Its admission ceiling is 32,768 accounts. A governed partitioned writer and a certified campaign beyond that ceiling are required for SS-05 closure.

## Using the successor tools

Run the commands from a source checkout with the testnet Compute dependencies installed. Select genesis, height, block tip and state root from a trusted publication or witness. Checkpoints reproduced by two programs in the same organization establish technical reproducibility. Organizational trust requires a separate operator.

- **Indexed capability discovery.** Build one immutable database for the selected head. Independently rebuild the checkpoint before using it to check a remote answer. A missing sealed description stops the build. The verifier binds the requested name, previous contract, complete contiguous result, native anchors and catalogue root. A bounded partition exports rows plus their adjacent witnesses. An operator holding the partition can answer a query if its first result falls in the assigned ordinal range. Use the separate native proofs at the same head to inspect operating rights and explicit transitive dependencies. Revoked licences fail the rights check. The returned qualification field records whether an accepted Job substantiates each asset.

```sh
python -m sovereign_compute.capability_index build HISTORY PINS.json DESCRIPTIONS catalogue.sqlite checkpoint.json
python -m sovereign_compute.capability_index partition catalogue.sqlite checkpoint.json first-range.sqlite 0 16
python -m sovereign_compute.capability_index find catalogue.sqlite checkpoint.json hourly-cap-3225-w answer.json
python -m sovereign_compute.capability_index verify trusted-checkpoint.json hourly-cap-3225-w answer.json
python -m sovereign_compute.capability_index rights GENESIS.json PINS.json "$TARGET_ASSET" "$PRINCIPAL_ID" native-proofs.json
```

- **Evolution archive.** Obtain anchors through a separate replay or trusted channel. The standalone proof contains one closed group of 16 governed records. Its verification requires both selected endpoints and the segment ordinal. Initial extraction authenticates all finality evidence through the selected terminal head. A checkpoint digest conveys no authority to change technology.

```sh
python -m cryptogenesis.evolution_receipt export HISTORY PINS.json segment.json endpoints.json 4
python -m cryptogenesis.evolution_receipt verify segment.json trusted-endpoints.json
```

- **Resumable read-only composition.** A plan link commits to a contract's address, code, epoch, operation, two constant words, dependency pins, declared fuel and the next link. Execution supplies the prior output as the first argument. Start fixes the input, plan root and total step/fuel authorization. Keep the resulting checkpoint commitment separately. Each successful page produces the next commitment. A stale state root, changed link, exhausted budget or mismatched checkpoint ends the page. Rerunning a read-only page is safe. Source replay verifies the same state before each CLI process starts.

```sh
python -m sovereign_compute.query_continuation start HISTORY PINS.json start.json checkpoint.json
python -m sovereign_compute.query_continuation advance HISTORY PINS.json page.json next.json --expected "$RETAINED_CHECKPOINT"
python -m qualification.stellar_composition certify NEW_COMPOSITION_DIRECTORY
python -m qualification.stellar_composition verify NEW_COMPOSITION_DIRECTORY --pins TRUSTED_PINS.json
```

## Costs and alternatives

Forty-five exact-name lookups at each size measured a successful first and last lookup plus one absent name. At 129 certified assets the median proof-producing query including local verification took **0.405 ms**, portable verification **0.172 ms** and ordinary indexed SQLite **0.021 ms**. At 16,384 synthetic bindings the same medians were **1.424 ms**, **0.703 ms** and **0.043 ms**. Indexed answers cost more because a remote recipient can check completeness relative to its retained catalogue checkpoint. The SQL baseline used an already open connection. Proof generation opened a read-only snapshot per query. The largest measured projection occupied **12,713,984 bytes**. Projection sizes do not measure population on a live chain.

Four locally operated mTLS validators signed and finalized 2, 4 and 8 transfers from concurrent accounts. In the initial eight-sender wave, single-intent blocks reached all senders in **17.798 s** and one eight-payment block took **3.268 s**. The largest eight-transfer certificate occupied **717,675 bytes**. Under such a small sample, the reported p95 is the longest observation. The comparison includes a single-authority SQLite account book with full synchronization and matching payer debits, credited amounts, fees and nonces. The JSON reports provisioning, CPU, filesystem and finality measurements separately. Disk persistence in the execution environment does not establish replicated storage or a hardware power-loss guarantee. No energy meter, independent infrastructure bill, customer payment or external commercial receipt was available. No currency exchange rate is assumed.

```sh
python -m qualification.stellar_discovery catalogue.sqlite checkpoint.json
python -m qualification.stellar_evolution NEW_EVOLUTION_DIRECTORY
python -m qualification.stellar_payments 8
python -m qualification.stellar_limits > named-limits-and-cardinality.csv
```

## Additional operating boundaries

| Surface | Enforced behavior and replacement evidence required |
|---|---|
| Consensus, governance and remote communication | Enrolled committees have four or seven members and explicit quorum. Loss of quorum halts finalization. A disconnected participant can retain signed work and verify existing rights. Final settlement waits for canonical quorum. Different administrators, long network partitions and asynchronous economic domains need their own qualification. |
| Wire format, API and counters | The canonical codec bounds messages at 2 MiB, depth at 24 and magnitudes at signed 63-bit range. Native block execution accepts up to 64 transactions. Oversize, ambiguous or invalid inputs fail. Counter-width changes alter signed commitments and require governed encoding migration. |
| Native queues, history and recovery | Admission has 1,024 pending slots per intake and eight active workers. A 32-entry hot receipt ring coexists with the certified archive. Queue saturation applies backpressure. A full history replay still needs original or independently reconstructed seal bytes. |
| Economic execution and funding | Contract state, EVM resources, issued mandates and Jobs have per-profile reservations. The Prague experiment bounds its local EVM state to 16 accounts and its execution to 2,000,000 gas. Grants, offerings and eligibility need individual authorization. Accepted work and internal funding do not measure customer demand. Monetary supply and entitlement to enterprise revenue remain distinct. |
| Devices, storage and independent commissioning | The implementation uses Python, Wasmtime, SQLite and the particular admitted cryptographic providers. Machine-verified replay can compare replacements. Changes to consensus, custody, execution, cryptography and finality need governed approval and an independently operated recovery exercise. |

The inventory accounted for 1,062 tracked files at its pinned revision. It inspected 725 sources and configurations, including 528 Python files, 83 JSON files, 106 other source or configuration files, seven dependency manifests and one compiled Wasm module. Coverage includes C, JavaScript, Go, Rust, Solidity, Vyper, WAT, GitHub Actions and systemd. The selected revision contains no TypeScript sources. The report names each of the 337 excluded evidence, documentation, media or bundled implementation files and records its Git object. Among 2,080 candidate observations, 1,492 need human interpretation. Fixed-size signature encodings, minimum lengths and cardinality assertions can appear there without being economic lifetime restrictions. Physical energy, available RAM and propagation time must be measured in the actual deployment. [Source inventory](../evidence/stellar-scale/source-limits.csv) · [Coverage and exclusions](../evidence/stellar-scale/source-coverage.json)

The original genesis parser admits up to 1,024 opening accounts even when subsequent signed registrations use a larger sustained profile. The current snapshot writer sorts and materializes global collections before committing pages. Its replacement must map old account and contract IDs, escrow, nonces and state roots without authorizing a debit. Guest instruction widths and deterministic wire encodings have separate semantics. The collector bounds per-connection and block work. A TLS handshake enables communication, while the canonical quorum still determines finality. The experiments demonstrate bounded capabilities at the measured sizes. Stellar-scale operation, independently economical security and interplanetary finality remain unqualified.
