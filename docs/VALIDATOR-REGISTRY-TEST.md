# Authenticated validator registry and committee selection

[Portable validator and governed TEST expansion](https://github.com/MontrealAI/CRYPTOGENESIS/pull/123) · [Native signature, transport and recovery measurements](https://github.com/MontrealAI/CRYPTOGENESIS/blob/c5008f91f9db25dc65051e05d3ceea71cbb69492/docs/VALIDATION-TRANSCENDENCE.md) · [Signed local campaign](../evidence/validation-transcendence/validator-registry-100k.json)

This TEST profile provides a durable equal-weight registry, authenticated membership and absence, partition authentication, and verifiable assignment by population rank. The active four- to thirteen-seat consensus profile and historical release readers continue to use their existing membership rules.

## Membership and partition verification

An eligible slot lies in the integer interval [0, 10¹²). Its identity is a 32-byte credential commitment. The materializer enforces uniqueness of both slot and identity among eligible records. Each present slot contributes exactly one vote, and absence contributes zero. The admitting authority needs a canonical credential policy that rejects shared keys, validates custody proofs and associates identities with operators and fault domains. A slot or commitment by itself supplies none of that provenance.

The tree uses 40 binary levels and a domain-separated SHA-256 commitment. Each leaf commits to its slot and identity. A branch commits to its level, ordered child hashes and both exact child counts. Snapshot commitments add the registry namespace and monotonically increasing revision. Integers in hash transcripts use unsigned big-endian octets. Revisions are capped at the largest signed 64-bit integer to fit SQLite. Slots outside the profile are excluded from subtree capacities.

A verifier obtains the expected snapshot through an authenticated channel. It folds the sparse sibling list into that root, adding the counts of siblings to the left of the path. By induction on subtree height, that sum is exactly the number of eligible slots before the target. Non-membership uses the canonical empty leaf. A partition uses the same construction from its prefix root. Holders can reconstruct one partition from ordered records, pin its position, count and digest, and verify it without the other partitions' records.

Single proofs use a fixed version tag, 64-bit slot, identity length and optional identity, then strictly increasing sibling levels with fixed-width counts and digests. Canonical empty siblings are implicit. The worst-case witness is 1,685 bytes per occupied slot. A 1,024-member batch therefore carries at most 1,725,440 bytes of raw membership witnesses before any enclosing serialization or signatures. The binary witness is an offline format in this profile. A future transport must preserve envelope and parsing limits.

SQLite transactions apply up to 512 ordered mutations against an exact predecessor revision and root. Failed batches roll back together. A prior proof can still be checked against its retained snapshot after revocation. Producer storage has one row per nonempty positioned node. A path update touches at most 41 positions and needs at most 40 sibling lookups. A rank query and a proof check each use at most 40 levels. The one-database writer measures materialization and replay. Independently operated partitions, durable history availability and distributed write certification require their own integration and qualification.

Compared with a full roster, the counted tree authenticates rank in a bounded path. The repository's separate Patricia store compresses unary edges but commits to hashes without eligibility counts. This experiment uses an uncompressed counted tree so it can measure and verify the new rules in isolation. Storage costs are included in the receipt. A deployment needs a matched comparison with a counted Patricia layout and independently served partitions. The SHA-256 commitment is part of this TEST profile. Its collision security and the commitment format require review for the production quantum threat model.

## Selection and fault budget

The sampler binds the pinned snapshot, population, committee size, epoch, duty and externally supplied seed. It performs a sparse Fisher–Yates draw, using rejection sampling before reduction to avoid modulo bias. The draw is uniform without replacement under the uniform hash-stream model and given an unbiased input seed. Each selected rank must have exactly one corresponding membership proof in draw order. Selection binds to the snapshot revision and duty even when multiple snapshots share a tree root.

The implementation does not supply an unpredictable beacon, a validator admission policy, cross-epoch quorum safety or resistance to selection grinding. Seed certification, eligibility freezing and an explicit freshness policy are required before duty assignment can authorize signing.

For eligible population N, adversarial identities A and sample size m, the campaign computes the exact hypergeometric probability of exceeding floor((m − 1) / 3) faulty seats. It also reports the union bound over up to 10¹² draws with the same per-draw bound. Decimal outputs round upward. At 25% adversarial eligibility and m = 1,024 the per-draw bound is about 1.11 × 10⁻⁹, while the trillion-draw union bound is 1. Correlated operators, adaptive corruption, biased seeds, unavailable signers and proof soundness need separate budgets. This model supplies no production quorum size.

For the existing flat profile, the signature-only baseline uses Q = floor(2N / 3) + 1 and the native ML-DSA-65 and SLH-DSA-SHA2-128f sizes. Under a three-map framing, the base64 signatures alone take 81,588 × Q bytes. At 38 eligible flat voters that already exceeds the two-MiB canonical object cap. Registry selection changes that population dependency for eligibility verification. Consensus throughput, proof aggregation and availability have separate costs that this program does not simulate.

## Reproduce the campaign

From the exact source checkout with Python 3.12+ and the repository's existing OpenSSL 3.5+ backend:

```sh
python -m unittest tests.test_validator_registry tests.test_validator_membership tests.test_membership_network
python -m qualification.validator_registry_campaign run ./local-receipt.json --records 100000
python -m qualification.validator_registry_campaign verify \
  evidence/validation-transcendence/validator-registry-100k.json \
  --authority 06ef46d5c0eafdcdbde92df8e8ed5ada0d7ec472b30546f6b575b1fc60be9944 --replay
```

The checked-in receipt is signed by a disposable TEST keypair for each native post-quantum family, with an authority fingerprint to pin separately. It binds the exact implementation files, measurement claims and proof witnesses. Verification checks both signatures and the boundary transition witnesses. With `--replay`, it also rebuilds both checkpoints and recomputes the deterministic sampling and risk outputs. A fresh run generates different signing keys and timing measurements. The TEST signatures authenticate the receipt under the stated pin. Independent operators and institutions have yet to attest to the observations.

## Measured scope

The local Linux x86-64 campaign materialized 100,000 deterministic identities in 37.624 s. The resulting SQLite file occupied 136,167,424 bytes. A separate in-memory reconstruction matched the full tree in 15.845 s. One partition was reconstructed from its eight records and checked against the pinned global root. Cold keyless replay rebuilt both checkpoints in 56.881 s. Rotation revoked slot 999,999,999,999 and enrolled the same credential at slot 999,999,999,998 with the eligible count conserved.

| Committee seats | Rank selection | Proof generation | Decode and verify | Total proof bytes |
|---:|---:|---:|---:|---:|
| 13 | 0.049 ms | 7.639 ms | 1.954 ms | 9,687 |
| 128 | 0.251 ms | 61.879 ms | 14.960 ms | 94,115 |
| 1,024 | 1.815 ms | 704.865 ms | 378.022 ms | 750,911 |

The synthetic one-trillion-population case drew 128 unique ranks in a median of 0.151 ms over five runs. The signed receipt includes intermediate cardinalities from one to one trillion and the exact deterministic sample digests. Key custody, network latency, peer discovery and consensus are outside those timing measurements.

The trillion-slot rows sample ranks in a synthetic population. The materialized identities are test commitments on one host and in one SQLite database. Real registrations at this scale would incur public-key and credential retention costs in addition to the registry's measured metadata. A real successor committee still requires certified admission, domain separation and custody, beacon and consensus integration, independent fault domains, authenticated discovery and durable keyless recovery. There is no change to the financial activation path, SOV issuance or the immutable RC.13 release.
