# CIVILIZATION Ω — adaptive authenticated range-state research

**PASS_MODEL_ONLY (local).** Complementary to PR #41's exact cohort workload model. Candidate mechanism combines established sparse/Merkle-sum commitments, lazy uniform subtrees, deterministic range refinement, exception-only checkpoints and composition of disjoint local state. Novelty and superiority over established authenticated B-trees, Patricia trees, Merkle-sum or sparse Merkle trees are NOT established. No production code changes.

A uniform logical range starts with one toy unit per ID. It is not SOV issuance or a population of enrolled sentient beings. For each logical population 10^6, 10^9, 10^12, 10^14, 10^20, 512 sparse transfers alter 1,024 individual balances/nonces. The actual SHA-384 commitments authenticate bounds, totals and children. Proofs require independently authenticated root descriptors; a root does not prove authority, correct prior state or distributed finality. Local transfer authorization is deliberately abstracted to a Boolean; cross-domain transfers refused. Each run uses an explicit immutable initial population range. Splitting and recombining canonically, including disjoint local writes, reproduces the same root as sequential global writes. No live membership authority or exclusive ownership fence is implemented.

At 100T logical IDs, the checkpoint is 44,896 bytes; 75,185 reachable nodes have 11,288,053 bytes of serialized descriptors if all individually stored. This is a comparison between two representations of the same sparse test state, not a storage-engine comparison. The checkpoint requires deterministic reconstruction and an external trusted root. Maximum sampled encoded proof: 7,838 bytes. At 10^20 the checkpoint is 56,988 bytes. Sparse compression depends on unchanged or uniform ranges. Dense heterogeneous state, historical evidence, real credentials and arbitrary machine-speed operations require additional resources. The 4,096-exception/1 MiB packet guard and 128-digit parsing bound are local laboratory resource limits only. Domain subdivision and authenticated continuation of protocol formats must be separately designed and qualified, not assumed automatic.

Local evidence: CPython 3.13.5, Linux isolated sandbox, 18.25 s wall time, 182,084 KiB peak RSS for all five cases, dense reference, restoration and controls. 3,778-byte deterministic report. No large native history downloaded or uploaded; no GPU required. Timings are a single local observation, not a performance guarantee or native throughput claim.

## Reproduce

```sh
python qualification/adaptive_ranges.py --verify docs/evidence/adaptive-range-state/results.json
```

The dense 257-holder oracle compares every balance and nonce after each of 1,500 attempts: 385,500 checks, 373 accepted, 1,127 refused. Every cohort checks 66 membership proofs, 12 refusal cases, checkpoint reconstruction, canonical two/four-way subdivision and disjoint-local-write equivalence. Preserve the exact source and reference result; hosted clean replay pending.

## Admission requirements for a successor

Measure sparse versus increasingly dense activity, compare exact bytes, latency and recovery with strong existing authenticated maps and packed binary checkpoints. Qualify real state roots, proofs, snapshots and recovery against independently written verifier and public vectors. Add canonical authority transfer and a certified cutover checkpoint that prevents both parent and child domains from spending the same balances. Preserve live obligations and nonces; test crash, stale recovery, forged/overlapping ranges, concurrent split, merge, partition and ambiguous receipts. Bind chain, domain, profile and epoch to real post-quantum authorization. Use actual native peers and clients on a separate valueless network before proposing admission. Apply storage and compute budgets per admitted operation and migration; expand capacity through governed compatible profiles. No real funds, no production keys, no change to live chain. Actual physical and machine-speed deployment remains unqualified.

## Français

Prototype de recherche pour un état authentifié par plages et exceptions. Les transferts simulés modifient des soldes individuels; une preuve cryptographique engage le résultat et les sous-domaines disjoints peuvent se recomposer. Les résultats sont limités à un modèle synthétique clairsemé; ils ne démontrent ni un réseau natif de cent mille milliards de portefeuilles ni la finalité distribuée. L'admission réelle, les droits, la garde et la qualification indépendante demeurent distincts.
