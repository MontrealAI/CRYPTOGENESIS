# SOVEREIGN Ω 25-seat TEST consensus evidence

## What ran

The campaign started 25 separate peer processes on one Linux x86-64 host using loopback mutual TLS and disposable TEST keys. One process initially observed a 24-seat roster. A certified governance transaction admitted it, with three governor approvals and proof of possession for both native signature families. The outgoing roster certified the change.

The harness stopped eight voting peers including the scheduled leader. The remaining 17 certified a TEST payment in round 1, with the admitted peer among the application signers. A ninth stop reduced availability to 16. Every available peer held the prior certified height during the recorded halt interval. A restarted peer restored quorum and the original queued payment settled. The other stopped peers returned and matched the certified tip. Another certified governance transaction retired the entrant and revoked its voting keys. The 24-seat roster settled a third payment.

A separate, keyless process performed cold replay into a new store. It checked the retained chain ID, height, tip, state commitment and final roster. The final accounts hold 990 and 10 TEST, preserving the 1,000 TEST issued at genesis.

Every submitted intent was included in its own block. All five certified histories carry prevote, precommit and application certificates from 17 distinct eligible validators. Each signer carries both ML-DSA-65 and SLH-DSA-SHA2-128f. The live harness and keyless reader verify the native vote and state rules. This is process-level failure handling under one administrator. The TEST transport uses the existing TLS fixture.

## Exact sources

- Canonical starting source [491a3888](https://github.com/MontrealAI/CRYPTOGENESIS/commit/491a388868f0f48c90899f6fe6c48d954e8394de).
- Immutable RC.13 source [8aa36391](https://github.com/MontrealAI/CRYPTOGENESIS/commit/8aa36391db8cadd0fc80e74527261f6de66e31f9).
- Pinned prior run [20ffd455](https://github.com/MontrealAI/CRYPTOGENESIS/commit/20ffd4552212058414e9f8f0585ffade5e2f7bce), tree `ea99e5921c3aabbbaa8673a477d6fa95594b297c`.
- Compatibility change [c0c6e0d3](https://github.com/MontrealAI/CRYPTOGENESIS/commit/c0c6e0d3e2d40334260cc627e2fd6fcfe18afc26). It restores the historical storage adapter byte for byte at its approved digest and pins the Explorer guide's immutable codec source. Its live certificate endpoint still called the old adapter with a new argument. That intermediate 25-peer run has no accepted history.
- Integration candidate [150d6d4b](https://github.com/MontrealAI/CRYPTOGENESIS/commit/150d6d4b7a1ba116d514c0fe0ed87fb6d26c898e), tree `8b47d2f9ccefabe1df37df23c73aeee804472a45`. Live certificate serving and cold replay share the profile-aware reader. The published Explorer guide package and historical storage adapter preserve their exact bytes.
- [Draft PR #130](https://github.com/MontrealAI/CRYPTOGENESIS/pull/130).

The `development-trial` directory preserves the first experiment. It began with tracked source `acfda662af5c232e49be9b35df334e012bac6d47`. Its harness recorded the checkout at shutdown, after the verifier and tests were added. Use the separately pinned run and integration candidate for exact-source measurements.

The inherited receipts cover local replay of archived 4- and 7-seat hosted histories at height 3, and the 13-seat history at height 11. The 13-seat archive was matched to its pinned digest `6d56f79b8bbe1872595c563303009452b4ac1af1bc96028fba0ef8d530a09ad3`. The source qualification references for these archives are [hosted 4 and 7 seats](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47944812908) and [13-seat receipt anchor](https://github.com/MontrealAI/CRYPTOGENESIS/commit/c5008f91f9db25dc65051e05d3ceea71cbb69492).

## Acceptance and measurement limits

At 25 seats, the 17-seat quorum creates a minimum intersection of nine. With at most eight Byzantine seats and both signature families enforced, any two quorums for the same active roster intersect in at least one honest seat. At 24 seats, the 17-seat quorum intersects in at least ten, with a qualified arithmetic fault budget of seven. This argument applies to a fixed roster and assumes authenticated unique voting seats. Cross-round safety additionally depends on durable locking and authenticated round transitions. Roster changes must be certified by the outgoing roster, bound to its exact parent, and applied at the next epoch before the incoming roster votes. Liveness requires sufficient eligible, responsive peers and eventual synchrony. The experiment exercises crash-stop, clean process restart and one leader change. Arbitrary Byzantine behavior and partition recovery across independently administered hosts remain open at 25 seats.

The 25-seat genesis is a separate TEST profile. Historical 13-seat bounds and formats are retained. The 3 MiB envelope applies only to the new profile's round synchronization and history. Transaction and native application encodings retain their existing bounds. The largest observed complete round seal was 1,939,463 bytes. A focused regression separately checks a transport body above 2 MiB. The binary experiment serializes all original raw application signatures and reconstructs the canonical block bytes, then reuses native verification. It measures application certificates within the full sealed history. Round proofs remain separate. Each block is also tested with a truncated frame, a stale parent and an invalid signer bitmap.

Timing starts with offer and ends when all expected peers report the certified tip. The below-quorum case includes the explicit halt and restart. These are per-step timings for a short payment and governance history. Published whole-run user and system CPU totals measure the harness and its processes. Complete on-wire bytes, sustained throughput, fuel and energy, costs, 25-seat Jobs, physical size 49 and above, independent operator control, recursive proofs, parallel domains and closed-loop scaling remain open.

The first live run on the integration candidate reached height 3, then SQLite refused further durable writes as the scratch volume filled. The first three seals and the error log are retained in this bundle. The successful run used the same source, workload and acceptance checks in a fresh isolated tmpfs root. Storage media influence timings. An ephemeral test journal is suitable for clean process restart tests and cannot establish power-loss durability.

## Architecture comparison and next measurement

The current all-peer polling pattern has 600 directed peer pairs at 25 seats and 2,352 at 49 before counting retries and endpoint classes. These are topology counts. The observed seal sizes and near-parity binary verification timings establish which measurements should come next. Compare deduplicated and bounded paged proof transfer, with a fallback that preserves liveness if collectors are unavailable, using the same workload, faults, cryptography and host budget. Measure bytes by message class, membership and block-finality latency, signing CPU, certificate verification, data availability and recovery. Run a 49-seat cohort and a separately administered 25-seat campaign before extending operational claims.

| Reference | Relevant comparator |
| --- | --- |
| [HotStuff](https://arxiv.org/abs/1803.05069) | Leader-driven voting and view change. Match actual bytes and verification costs using both signature families. |
| [Narwhal and Tusk](https://arxiv.org/abs/2105.11827) and [Bullshark](https://arxiv.org/abs/2201.05677) | Separate data dissemination from ordering. Account for data availability and DAG overhead in every measured result. |
| [Mysticeti](https://arxiv.org/abs/2310.14821) | Uncertified DAG and a low-round-latency design. Compare failover behavior and certification costs under the same trust assumptions. |
| [OmniLedger](https://doi.org/10.1109/sp.2018.000-5) | Committee sharding and cross-shard commit. Match handoff, data availability and monetary-conservation semantics. |
| [Post-quantum Ethereum](https://pq.ethereum.org/) | Candidate proof aggregation and verifier architectures. Preserve both native families, signer uniqueness and recoverable native evidence in any proof trial. |

These references inform the experimental design. This evidence bundle reports no measured performance comparison against those systems.

## Reproduce

Run `sha256sum -c SHA256SUMS` from the extracted evidence directory. Select the exact source for the history and retain its checkpoint separately. Each seal contains public verification material only. The checkpoint is from the campaign observer and is anchored by the published receipt. It was not retained by an independently administered operator.

From the matching Git checkout using Python 3.12 and OpenSSL 3.5 or later:

```bash
python3 -B -m qualification.consensus_scale_ramp replay \
  /absolute/path/evidence-25/integration-candidate \
  --trusted-checkpoint /absolute/path/retained-checkpoint.json \
  --restore /absolute/path/new-observer
python3 -B -m qualification.compact_native_certificate \
  /absolute/path/evidence-25/integration-candidate \
  --trusted-checkpoint /absolute/path/retained-checkpoint.json
python3 -B -m qualification.consensus_scale_ramp run /absolute/path/new-test-campaign
```

A fresh live campaign uses new keys and a new chain identity. The checkpoints and balances of each recorded campaign are compared against its own signed history. The archive includes only explicitly selected evidence files.

## Economic workload boundary

[Issue #82](https://github.com/MontrealAI/CRYPTOGENESIS/issues/82) distinguishes the illustrative USD 15 quadrillion stock of capitalized value from USD 128 quintillion per year of modeled output. A USD 1,000 event size would imply about 4.06 billion events per second under that output assumption. The arithmetic establishes an event-accounting scale. The number of globally ordered transactions depends on batching, local execution, liquidity and settlement semantics.

The [Frontier Capture native handoff](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/e76ee7013281a051c0eca069284edcd4d36782ee/products/alpha-genesis-harness/docs/FRONTIER-CAPTURE.md) already binds sponsor, work, review, expiry, rights and separately retained native checkpoints. Its preserved instrument and two license-funded successor Jobs provide an economic fixture for a 25-seat campaign. The payment and governance run in this bundle is distinct from that funded workload. Its valueless TEST balances record zero commercial proceeds.
