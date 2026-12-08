# SOVEREIGN Ω consensus and certified TEST Job relay evidence

## Source and authority

The transport and concurrent domain campaigns execute through the native peer implementation at [d8381985](https://github.com/MontrealAI/CRYPTOGENESIS/commit/d8381985a64f9bf5c003380204b41d750510e0ec). The certified Job relay executes at [b2017715](https://github.com/MontrealAI/CRYPTOGENESIS/commit/b20177151b11c8ed213af6e3e6e061da97d489d0). See the [draft integration](https://github.com/MontrealAI/CRYPTOGENESIS/pull/131) stacked on [PR #130](https://github.com/MontrealAI/CRYPTOGENESIS/pull/130). The founding source at `491a388868f0f48c90899f6fe6c48d954e8394de` and immutable RC.13 at `8aa36391db8cadd0fc80e74527261f6de66e31f9` retain their observed canonical refs.

Every live campaign used distinct native validator keypairs, separately running peer processes, mutual TLS on loopback, and disposable TEST authority. The entire test environment had one administrator and one physical host. Retained checkpoints support keyless independent reproduction. They were selected by the campaign harness. External validation, institutional acceptance and the protected production authorization process remain open.

## Optional round transport

The conditional arm offers strong content tags for cached exact JSON representations. The server may return a bodyless 304 only when its currently published bytes have an offered tag. A client accepts a tagged response only if its received bytes match the tag. It reuses a 304 only when the returned tag was offered and a matching representation remains in its local cache. Full legacy responses remain readable. The local cache caps entries at 32 and their aggregate encoded bytes at 12 MiB. The request offers at most eight tags. Neither certification limits nor native signed transcripts change.

Under the assumed collision resistance of SHA-256, an honest publisher and a usable cache entry yield the same byte representation as a full read. Each returned frame passes to the existing authorized consensus receiver, which checks the chain anchor and the applicable dual-family signatures. Missing or evicted representations can defer receipt. This transport property establishes reuse of exact bytes within its scope. The trial exercises liveness and keyless replay for the recorded 25-seat crash, restart, admission and retirement scenario.

The paired arms reuse the same five-block workload, same number of seats, same halt duration and same native cryptographic policy. Both use the same instrumented reader. Only the conditional arm offers tags. Each arm starts a fresh valueless chain using newly generated keys. The counters measure bytes of round-sync response bodies read by peer clients. The loopback interface delta includes requests, other peer routes, connection setup and any unrelated loopback traffic. Whole-run CPU is the measured sum for child processes. One run per arm gives descriptive results for the recorded environment. The polling topology is still full mesh.

The design uses the conditional request semantics in [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html#name-if-none-match). [Narwhal and Tusk](https://arxiv.org/abs/2105.11827), [HotStuff](https://arxiv.org/abs/1803.05069), and [Mysticeti](https://docs.sui.io/develop/sui-architecture/consensus) provide separate research comparators for dissemination, quorum formation and parallel proposal processing. The trial compares only the two native read modes.

## Concurrent Jobs and certified relay

The independent-domain run launched two four-seat committees with disjoint validator keys and separately committed genesis states. Each funded, submitted, reviewed, accepted, and settled a native 15 TEST Job. Both histories reached height 5 and returned all liabilities to zero. Each committee refused the other chain's signed intake. A verifier also rejected an actual foreign native certificate.

The relay campaign prefunds an origin Job under terms that commit to the destination chain and Job. It verifies the destination certificate history and outcome against its retained chain checkpoint before preparing the origin evidence, named reviewer verdict, and sponsor approval. It exercises an origin intake process restart with the destination receipt held for delivery, rejection of pending and foreign receipts, payout uniqueness and authorized worker cancellation of a separate local Job. The replay checks the persisted economic result and the linkage between both histories using the exact terms and certificates. The existing Job policy requires the enrolled reviewer and sponsor to approve. There is no new base-layer cross-domain asset-transfer rule or production monetary activation.

The first relay attempt stopped safely at the receipt gate when its equality check excluded the native signed execution fee. The corrected verifier checks the action and terms after replay has verified the entire signed envelope and native fee. The preflight independently verified the signed, fee-bearing destination settlement from the concurrent-domain campaign.

## Reproduce from the pinned source

From the archive extraction directory, run `sha256sum -c SHA256SUMS`. Use Python 3.12, OpenSSL 3.5 or later and the repository's pinned runtime dependencies. Select the exact Git source for each campaign. The two retained heads per Job campaign and each 25-seat checkpoint are public verification inputs. The published receipt binds their exact digests.

```bash
python3 -B -m qualification.consensus_domain_lab replay /path/absolute/domains \
  --trusted-heads /path/absolute/domains-retained-heads.json
python3 -B -m qualification.consensus_domain_relay replay /path/absolute/relay \
  --trusted-heads /path/absolute/relay-retained-heads.json
python3 -B -m qualification.consensus_scale_ramp replay /path/absolute/pull-conditional \
  --trusted-checkpoint /path/absolute/pull-conditional/checkpoint.json \
  --restore /path/new-keyless-observer
```

Fresh live runs use `run` for the two Job modules and `full` or `conditional` for `qualification.round_pull_campaign`. Provide a new output path and enough free capacity for the disposable journals.

## Remaining acceptance

Independently administered hosts, persistent disk and host-failure recovery, consensus-enforced monetary composition, governed domain split or merge, autonomous scaling, recursive proofs and 49-seat operation remain separate acceptance work. In particular, reducing repeat bytes does not reduce the maximum first-seen proof size. A 49-seat successor needs bounded authenticated proof components and a corresponding versioned durability and recovery path.

At 49 seats the existing unweighted quorum formula gives 33. The repository signature profiles specify 3,309 and 17,088 raw bytes per signer. A quorum therefore carries 673,101 raw signature bytes. The base64 signature fields alone occupy 2,692,404 bytes across three quorum groups and 3,589,872 bytes across four. These are lower bounds on the complete JSON proof envelopes and exclude all fields, messages and application payloads. The four-group case already exceeds the 25-seat profile's 3 MiB round envelope. Reusing cached frames cannot remove the first-copy or durable representation limit.

The original STELLAR escrow reference also replayed from its frozen signed archive and separately selected pins. The original finite model enumerated 1,656 states and 72,864 transitions within its declared three-lot topology and single durable non-equivocating identity per role. The reference model and replay occupy a separate evidence path from the new receipt-gated Job.
