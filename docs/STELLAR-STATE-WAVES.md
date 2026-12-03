# Three governed account reservations through 49,152 funded accounts

[Français](STELLAR-STATE-WAVES-FR.md)

A single fresh native chain grew from 14 genesis accounts to 32,776, 40,960 and 49,152. A 15-unit Job stayed funded through every migration and admission. At height 7,032, the worker received the native payout and paid a fee of 3. All 653,112 valueless units reconciled. The archive contains the full signed history. A smaller package lets a keyless reader check the three selected states, the accepted Job, the closing payment and the worker’s net gain of 12 against separately selected heads. [Measurements](evidence/stellar-state-waves/measurements.json) · [Compact proofs and trust pins](evidence/stellar-state-waves/)

## Exactly what grew

Each of 49,138 new accounts received 5 units and supplied proofs of possession for ML-DSA-65 and SLH-DSA-SHA2-128f over its own name and the sponsored transaction intent. The sponsor authorized the batches and paid 3 units per new account. The native account writer admitted at most seven owners per transaction, subject to a 262,144-byte operation budget and the current governed reservation. A quorum of three out of four governors and the enrolled storage reviewer authorized each capacity increase. Direct native finality required the scheduled proposer and a quorum of validator signatures. Distinct credentials represent accounts controlled by this one laboratory. The run measured no population of independent people, organizations or machines. [Enrollment rule](../cryptogenesis/native_enrollment.py) · [Reservation rule](../cryptogenesis/native_accounts.py) · [Prospective profile](../qualification/stellar-state-waves-plan.json)

The 32,776-account point in this table is a new prefix of the same 49,152-account chain. The published RC.6 account and continuity archives have different chain identifiers. Those archives provide public certificates, state pages, holder proofs and checkpoints. Their completed ceremonies generated the origin’s validator, governor, reviewer, sponsor and holder credentials for local use and supplied no signing wallets for another block. A keyless copy preserves history and cannot authorize new native writes. The new genesis uses the existing writer and enrolled roles. [Lineage and immutable RC.6 asset hashes](evidence/stellar-state-waves/lineage.json) · [Published RC.6](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.6)

## Measured native writer and reader

| Certified accounts | Height | Writer seconds in wave | New accounts/s | Cold seconds in wave | Canonical native prefix, B | Snapshot objects + manifest, B | First / newest owner proof, B |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 32,776 | 4,684 | 791.742 | 41.38 | 232.943 | 1,502,084,079 | 94,254,214 | 71,029 / 73,879 |
| 40,960 | 5,855 | 210.317 | 38.91 | 53.742 | 1,877,320,833 | 117,795,354 | 75,524 / 72,682 |
| 49,152 | 7,027 | 197.342 | 41.51 | 59.858 | 2,252,908,368 | 141,878,921 | 88,557 / 59,473 |

The first writer interval includes genesis setup and the initial Job. Later intervals include each new reservation, enrollment and intervening refusal checks. The cold reader re-executed each native transaction and verified its quorum. The per-wave clocks exclude the preceding boundary’s snapshot and proof measurement. Prefix bytes count canonical certificates without file framing. Snapshot bytes in the table count the encoded objects and native index at the exact boundary. The account tree splits a leaf past 16 entries along hexadecimal digits of the account-name hash. Object counts rose from 4,510 to 5,686 to 9,328. The newest account’s proof shrank from 72,682 bytes to 59,473 across the last two waves while the first owner’s proof grew. Proof size depends on the selected path. These are individual observations on a shared Linux host. [Original timings, committed roots and holder proof sizes](evidence/stellar-state-waves/cold-readback.json)

At the terminal head, the 28 gzip shards occupied 1,735,796,541 bytes and the 9,330 snapshot files occupied 141,890,226 bytes. The complete 9,374-member allowlisted archive occupied **1,843,445,270 bytes** with SHA-256 `fc3a2e80ae6461e6425876a7415d14ff6d3f3132fed7a1de62a55896b03ca493`. The entire cold campaign including terminal snapshot validation took 362.214 seconds. A separate keyless snapshot process read 9,329 objects, reconstructed the selected root, and checked all 49,138 owners and their 98,276 distinct public keys in 10.050 seconds of wall time and 10.003 seconds of process CPU time. Its local filesystem could have been cached. The 1,558,720-byte compact ZIP can verify selected balances, Job records and quorum certificates from external heads. Full execution and monetary conservation across every predecessor require the entire history. [Archive receipt](evidence/stellar-state-waves/archive.json) · [Snapshot restoration](evidence/stellar-state-waves/snapshot-restore.json)

## Funded history and adverse controls

The terminal full-state check found 49,137 enrolled accounts still at five with nonce zero, and exactly one at one with nonce one. At each boundary, the native balance of the first and the newest enrollee was five. The three full-state ledgers held 653,097 in accounts, zero in contracts and 15 in the original Job. After the final cohort, the newest owner signed an ordinary transfer of 2 and paid its fee of 2, leaving one. The Job progressed through submission, review and acceptance. Its worker claimed 15 gross in a distinct native settlement, paid the three-unit compute fee and gained 12 net on that block. Closing escrow reached zero. The compact package retains the worker's and collector's authenticated records immediately before and after this payment. [Selected-state readback](evidence/stellar-state-waves/selective-readback.json)

The cold reader replayed all eight preserved refused proposals at their exact parent heads. A wrong storage reviewer, a governor minority, a stale motion, a non-increasing reservation and a missing individual owner proof failed. One additional correctly signed enrollment failed immediately at each filled reservation, including 49,152. Each refusal kept the certified state intact. The next governance-approved reservation could extend this writer in a ceremony that retains the proper signing authorities. The native range check permits a reservation up to 2⁶³−1. The largest filled reservation actually measured here is 49,152. The hash trie also has a 64-digit depth bound. Contract, asset and Job counts did not grow in these waves. Geographic independence, sustained multi-writer throughput, fee markets, network availability and future signing custody require separate evidence. [Actual refusals and quorum motions](evidence/stellar-state-waves/cold-readback.json)

## Reproduce

Use Python 3.12+, the pinned Compute dependency `wasmtime==51.0.0`, libsodium and an OpenSSL 3.5+ shared library with both PQ families. The examples use the tested Linux library path. The criteria were committed at `06ab29de0bce269bad7b092d5c7c278ee8a0d9ab`. The producer was `9be4f644d76776a280388b81f98db1d242588146`. Select the pins from the reviewed evidence independently of the downloaded files. The published archive filename is `SOVEREIGN_OMEGA_49152_Account_State_History.zip`.

```sh
python -m pip install -r sovereign_compute/requirements.txt
evidence=docs/evidence/stellar-state-waves
crypto=/lib/x86_64-linux-gnu/libcrypto.so.3
trial=$(mktemp -d)
(cd "$evidence" && sha256sum -c manifest.sha256)
python -m zipfile -e "$evidence/proofs.zip" "$trial/proofs"
python -m qualification.stellar_state_wave_proofs verify "$trial/proofs" \
  --pins "$evidence/proof-pins.json" --libcrypto "$crypto"
```

With the separately supplied full archive in the working directory, reproduce every native transition and the independently pinned snapshot. Allow space for both the ZIP and its extraction.

```sh
python -m qualification.stellar_state_wave_archive unpack SOVEREIGN_OMEGA_49152_Account_State_History.zip "$trial/history" \
  --sha256 fc3a2e80ae6461e6425876a7415d14ff6d3f3132fed7a1de62a55896b03ca493
python -m qualification.stellar_state_waves verify "$trial/history" \
  --source 9be4f644d76776a280388b81f98db1d242588146 --head "$evidence/head.json" --libcrypto "$crypto"
python -m qualification.stellar_state_wave_proofs restore "$trial/history" \
  --pins "$evidence/head.json" --libcrypto "$crypto"
```

To generate new disposable cohorts with fresh native identifiers from a committed source checkout, run the small rehearsal or the full ceremony.

```sh
python -m qualification.stellar_state_waves certify "$trial/rehearsal" --small --libcrypto "$crypto"
python -m qualification.stellar_state_waves certify "$trial/new-full" --libcrypto "$crypto"
```

## Continuous verification

The `compact-and-small-wheel` job runs on pull requests, on pushes to `main` and on manual dispatch. It installs a newly built wheel in an empty virtual environment and runs Python in isolated mode outside the checkout. First it verifies the committed 1,558,720-byte capsule against the fixed public pins and compares the complete selective result byte for byte. It then enrolls fresh owners at 21, 35 and 63 accounts, settles the original funded Job, and cold-replays the new native history against the producer commit and separate head. CI retains the fresh history, its head and the two readback receipts. [Workflow](../.github/workflows/stellar-state-waves.yml) · [Local execution receipt](evidence/stellar-state-waves/ci-rehearsal.json)

To run the same check locally from a reviewed checkout, use the script below with an unused output directory outside the checkout. For a new full 49,152-account ceremony, manually dispatch `STELLAR funded state expansion` with the exact 40-character `full_source` commit. Enter `9be4f644d76776a280388b81f98db1d242588146` to select the original producer code. Each fresh ceremony creates new keys and a new genesis. The fixed specimen above retains its original public heads and archive digest. [CI and local runner](../scripts/stellar_state_wave_ci.sh)

```sh
bash scripts/stellar_state_wave_ci.sh "$PWD" "$(git rev-parse HEAD)" "$trial/ci-small" small
```
