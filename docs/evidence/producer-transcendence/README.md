# SOVEREIGN ACCELERATION Ω — Signed producer

The maintained supervisor, one-preview route and existing in-memory OpenSSL provider reduced the frozen 28-call signed AGIJobManager producer workload from **154.563 s to 16.762 s**, a **9.22×** result in one instrumented arm each. The arms ran sequentially on the same pinned CPU with different fresh four-validator TEST chains under common administration. Both used the same 28-case order and one economic intent per certified height. Signing, durable admission, scheduling, proposal construction, round and native certificate validation, SQLite commit and receipt reconciliation are included. Key generation, deployment and opening recovery were measured separately.

| Local signed producer | Stock | Accelerated |
| --- | ---: | ---: |
| Workload wall time | 154.563 s | 16.762 s |
| p50 operation latency | 5.433 s | 0.510 s |
| p95 operation latency | 5.948 s | 0.771 s |
| p99 operation latency | 7.215 s | 2.102 s |
| Python / child CPU | 3.271 / 146.739 s | 7.213 / 9.434 s |
| Prague worker exchanges | 196 | 168 |
| Prague worker and IPC wall time | 136.843 s | 8.864 s |
| Dual-PQ bundle signing | 12.496 s | 5.141 s |
| Public workload certificate bytes | 9,292,220 | 9,292,220 |
| Closed producer store bytes | 5,398,528 | 5,398,528 |

The p99 is the maximum for this 28-case sample. Spans are inclusive and may nest. The reports include exclusive time, separate setup cost, memory, signer and resource counts. The SQLite files and persisted evidence are on the local test filesystem. Genuine network traffic, unrelated background load, power-loss resilience, energy and complete distributed costs remain outside this result. [Stock trace](baseline-producer.json) · [Accelerated trace](accelerated-producer.json)

## Outcome and adverse controls

Both producer histories used new native chain identities and fresh ephemeral dual-PQ role keys. Each h6 constructor policy was bound to its own chain, certified mock-token runtime, governor and original release. The review signatures are scoped to common-admin TEST operation. The original deployed runtime template, ABI, compiler inputs outside the one constructor policy insertion, library code, timing parameters, settlement rules and four refusal cases were preserved.

Separate stock verifiers authenticated all 43 certificates and 28 calls in each arm. The verifier compares the full chain-neutral economic projection to the pinned R20 run. It retains independent consensus proof checks, native fees and nonce effects, the 100,000,001 micro-unit distribution, the one-micro-unit refund, the employer's NFT, restored bonds and zero terminal liabilities. Each arm refused insufficient round precommits, insufficient native quorum, a missing signature family and a conflicting retained checkpoint. The projection commitment is `8793bcf9018ec7c3905b60e67de9ae2db624e0d636b1f8fde8bba057101b9eb9`. [Verified pair](verified-v2-pair.json) · [Stock replay](baseline-v2-stock-replay.json) · [Accelerated history stock replay](accelerated-v2-stock-replay.json)

A negative control swapped constructor approvals across the fresh chains. The exact h6 genesis reviewer verification refused them. [Constructor refusal](constructor-adverse.log)

The first accelerated and stock pilot histories reached h43, then the final report export refused a floating-point median under the canonical JSON codec. The signed histories and durable journals survived. The corrected measured arms encode the median in integer nanoseconds and use new chains. [Accelerated pilot log](accelerated-v1.log) · [Stock pilot log](baseline-v1.log)

An isolated subsequent signing comparison reduced three-seat signature bundle median wall time from 48.388 to 32.734 ms over 12 pairs, with median CPU increasing from 48.392 to 50.408 ms. Both OpenSSL paths verified the same fresh role outputs and refused wrong transcript and validator controls. The measured producer used serial vote generation. [Parallel signing experiment](parallel-signing.json)

## Launch scope

ACC-04 applies to the local signed producer with independent stock verification in another local process. Distributed throughput and finality qualification remains open. The earlier 114.171 s SOVEREIGN producer result and 1.404 s Geth Prague dev result have different verification and persistence assumptions from this experiment. Geth keeps the unchanged-contract portability win. The original exact comparison and all negative findings remain available. [Frozen comparison](https://github.com/MontrealAI/CRYPTOGENESIS/tree/f4900cee901fb209f21a15240bfb5b0ee905a37c/docs/evidence/civilization-genesis/adapted-comparison)

The maintained worker passed seven local failure and isolation tests. A two-slot saturated lab produced 2,362 exact authenticated write effects with 9,482 explicit capacity refusals and no other failures over 20.025 seconds. Genuine independent security review, selected supported-host qualification, sustained fault operation and governed adoption remain release gates. The preview is explicitly selected in the harness, and stock one-shot execution remains selectable and tested. [Supervisor qualification](../sovereign-acceleration/worker-supervisor/README.md)

The original h46 real-clock operation and the frozen RC.9 candidates stayed isolated from these experiments.

## Reproduce

Install Python 3.12, the frozen Prague requirements and `eth-abi==5.2.0`. The explicit supervised arm uses Linux pidfds and seccomp, and an approved OpenSSL 3.5+ library. For full recreation, obtain the pinned AGIJobManager checkout and original compiler inputs using the [frozen build procedure](../../../qualification/agijobmanager_head_to_head/README.md). The original compiler hashes are bound in the fixture producer.

From the repository set `TOOLS=qualification/agijobmanager_head_to_head/acceleration`. Set your fixture checkout, frozen compiler build, pinned solc and dependency directories as `APP`, `BUILD`, `SOLC` and `MODULES`. Use a new directory under `/tmp` per arm. Select the original stock implementation for the stock arm and the newly published source for the supervised arm through `PYTHONPATH`.

```bash
python "$TOOLS/producer.py" --app "$APP" --build "$BUILD" --compiler "$SOLC" --modules "$MODULES" \
  --worker stock --arm baseline --source "$BASE_SOURCE" --output /tmp/fresh-sov-producer-stock

python "$TOOLS/producer.py" --app "$APP" --build "$BUILD" --compiler "$SOLC" --modules "$MODULES" \
  --worker supervised --libcrypto "$LIBCRYPTO" --arm accelerated --source "$CANDIDATE_SOURCE" \
  --output /tmp/fresh-sov-producer-worker
```

To verify the actual retained histories, check [SHA256SUMS](SHA256SUMS), then unpack each set of `baseline-*.tar.gz` or `accelerated-*.tar.gz` archives in its own directory. Feed that directory to `producer_replay.py` through `--history`. Pass `--opening`, `--binding`, `--terminal` and their SHA-256 commitments recorded in each arm's producer trace. Pass the prospective plan commitment as `--approved-plan-sha256`. Pass the R20 public genesis and economic report as `--prior-genesis` and `--prior-report`; the verifier pins both. Optionally supply the original unadapted compiler input and output to independently reconstruct the exact linked constructor and runtime. The tool has no signing role. Keep the independent replay output and run `compare_verified_arms.py --help` for the final matched comparison.

The [Linux research wheel](preview/cryptogenesis_omega-0.1.0-py3-none-any.whl) contains the supervisor alongside the stock worker. Two builds of the same source payload produced the same SHA-256. The exact source overlay, deterministic epoch and installed replay are recorded in [preview provenance](preview/BUILD.json). The evidence distinguishes the preview wheel, the historical installation and an official public release. Verify the [preview checksum](preview/SHA256SUMS) before installation. The [missing-prefix recovery control](accelerated-v2-recovery-control.json) and [installed local observer restoration](accelerated-v2-installed-restore.json) bind the new accelerated chain separately.

The [public download readback](preview/public-installed-replay.json) installs the exact published wheel into a fresh Linux virtual environment. That installation validated all 43 certified heights and all 28 frozen outcomes in 7.544 s. A fresh checkout of the exact preview source also passed all [seven supervisor tests](preview/public-supervisor-tests.log).

## Résumé et reproduction en français

Le lot signé de 28 appels a été certifié en **16,762 s**, contre **154,563 s** pour la configuration d'origine. Les deux essais locaux ont utilisé le même cœur, des clés éphémères distinctes et des chaînes TEST sous administration commune. Le rejeu sans clés et le rapprochement économique sont distincts de la production signée. Les mesures ne couvrent ni le transport entre opérateurs indépendants ni les coûts complets d'une exploitation distribuée.

Vérifiez `SHA256SUMS`, puis extrayez séparément les archives `baseline-*` et `accelerated-*`. Lancez `producer_replay.py` avec les empreintes initiale, terminale et du plan consignées dans chaque rapport. Les soldes, les cautions, les événements, les frais et les refus doivent correspondre à la référence R20. Pour produire de nouvelles chaînes indépendantes des archives, utilisez les deux commandes ci-dessus et les compilateurs et dépendances épinglés. L'adoption en exploitation exige toujours la revue de sécurité indépendante, la qualification des hôtes et l'autorisation de gouvernance.
