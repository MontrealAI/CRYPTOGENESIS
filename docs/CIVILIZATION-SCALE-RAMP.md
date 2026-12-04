# SOVEREIGN Ω — CIVILIZATION SCALE / progressive qualification

**Prospective, valueless research.** Base: RC.8 `4c0d79cc1a5766e151ebe001aa6554a8da9dffe5`. Do not modify the running chain, published evidence, financial gate, or real keys. Existing RC.8 native genesis explicitly permits four or seven validators only; the active 192 KiB certificate headroom and 2 MiB codec budget are genuine constraints, not adjustable benchmark flags.

## Measured baseline

[STELLAR STATE WAVES](STELLAR-STATE-WAVES.md) certifies 32,776 → 40,960 → 49,152 funded accounts on a fresh dual-PQ chain (7,032 blocks, 653,112 conserved TEST, ~1.84 GB compressed full archive). Each new account proved possession; this is not 49,152 people, wallet apps, or simultaneous active clients. [Issue #38](https://github.com/MontrealAI/CRYPTOGENESIS/issues/38) reports real same-host 4-peer quorum-loss/recovery and 4/7 SSH exercises on Ubuntu; broad host qualification is not green. [STELLAR GENESIS](stellar-genesis/START-EN.md) is bounded research, not astronomical deployment.

## Stage ladder and gates

| Stage | Funded native accounts on one fresh history | Validator track | Status |
|---|---|---|---|
| smoke | 64 → 256 → 1,024 | 4 then 7 real mTLS processes | Run first in CI and on isolated Ubuntu |
| pilot | 4,096 → 16,384 → 65,536 | Repeat 4/7 at representative activity | Run on authorized, measured host after smoke |
| extended | 65,536 → 131,072 → 262,144 | Larger committees require newly qualified profile | Run after pilot, with disk and duration budget |
| next | 524,288 → 1,048,576 and successive increases | 13 → 25 → 49 → 97 → 193 as candidate sizes | Not admitted by RC.8; design and qualify separate successor before any native claim |
| civilization | Multiple domains, geometric growth; billions/trillions modeled separately | Locally bounded committees, independent domains and asynchronous authenticated settlement | Simulation/architecture research until physical deployment |

Each native wave must verify exact enrollment, all owner possession proofs in certified replay, first/newest holder proofs, signed reservation, conservation including funded Job, terminal payout, and all eight existing signed negative controls. Each profile begins a new genesis; do not pretend to continue a public keyless history. Pin the source and retain the head through a separate trusted channel before verification. The CI copies a head between steps under common administration; it does not establish organizational independence. The pilot/extended profiles can take substantial time and disk. The preflight uses an initial disk allowance of 1 GiB plus 100 kB per target account; it is not a guaranteed upper bound. Monitor RAM, storage, CPU, temperature, rate limits and I/O, stop safely before exhaustion, preserve partial outcomes, and repeat with justified resource reservations. Explicitly measure enrollment, transactions from distinct active wallet principals, concurrent intake, finality throughput/tail latency, restart, recovery, proof sizes, history bytes and storage cost. The first account writer only exercises possession and the existing terminal spend/Job, not a simultaneous active-wallet throughput test.

## Execute against the exact reviewed Git checkout

On Linux with Python 3.12+, qualified matching OpenSSL 3.5+ CLI/shared provider, libsodium, the pinned Compute dependency and sufficient disposable scratch:

```sh
git checkout --detach TRUSTED_COMMIT
python -m pip install -r sovereign_compute/requirements.txt
work=$(mktemp -d)
crypto=/path/to/qualified/libcrypto.so.3
source=$(git rev-parse HEAD)
python -m qualification.civilization_scale_ramp certify "$work/history" --profile smoke --libcrypto "$crypto"
cp "$work/history/head.json" "$work/retained-head.json"
# Obtain this exact head through a separately authenticated channel in independent commissioning.
python -m qualification.civilization_scale_ramp verify "$work/history" --profile smoke --libcrypto "$crypto" --source "$source" --head "$work/retained-head.json" > "$work/cold-replay.json"
python -m qualification.native_readiness --validators 4 --sustained --heights 14 --output "$work/native-4"
python -m qualification.native_readiness --validators 7 --sustained --heights 14 --output "$work/native-7"
python -m qualification.civilization_scale_ramp pq-probe "$work/pq" --max-seats 193 --libcrypto "$crypto"
```

The PQ probe generates genuine distinct dual-PQ keys and verifies signatures on domain-separated synthetic transcripts, progressing through 4, 7, 13, 25, 49, 97 and 193 candidate seats (n=3f+1, q=2f+1). It reports actual serialized vote-map sizes and compares them with the current reservation and object limits. It is NOT a native consensus benchmark, not a network test and not a claim that quorum intersection alone proves safety. All credentials are disposable; never upload private keys. Results exclude native block body, phase proofs, network framing, scheduling and storage overhead. Keep historical native reader and certificate semantics unchanged.

## Successor qualification, not just larger numbers

Before n>7 native committees: audit all cardinality assumptions including genesis, governance, witness/peer profiles, locks, certificate size, per-message limits, roster updates, observer recovery and signer durability; prove quorum intersection and safe cross-round transition; test actual 13 then 25 and larger live peers on independently administered hosts where possible. Test f unavailable with liveness under declared timing, f+1 unavailable with safe halt, equivocation, stale recovery and correlated failures. Never reduce authorization to achieve higher TPS. Keep network partition results separate from single-host processes. Record all failures.

Beyond single-domain capacity, grow many local economic domains independently. Vary simultaneous active clients, offered loads, validator committees, Jobs/contracts, domains, faults, delay, bandwidth and storage as separate dimensions before combining them. Exercise local progress and mutually exclusive cross-domain redemption/refund under modeled light-speed delay, duplication, crash and permanent partition. No timeout-only refund. Keep one authoritative economic backing; no native issuance from a projection. At stellar scales, physical energy, thermal, material and communications budgets require real measurements and conditional models. Do not infer population, sentience, physical production, financial readiness or a Type II civilization from logical records or simulation. All qualified participants use legitimate, scoped authority, independent of biological or artificial implementation.

Report per stage: exact source, platform, provider, topology, independently administered roles, offered/accepted/refused counts, resources, checks and measured outcomes; separate PASS, FAIL, BLOCKED and NOT RUN. Advance only after preceding required checks pass, preserve every adverse result, and publish signed/hashed public receipts and bilingual reproduction guidance. Controlled valueless research only.