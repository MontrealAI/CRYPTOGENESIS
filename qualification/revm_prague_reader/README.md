# Isolated REVM execution for SOVEREIGN Prague V5

This worker exposes bounded static messages through the issued Prague V5 broker. The broker resolves accounts and storage from the pinned native ledger. The candidate borrows the existing exact-target commitment check and passes its effect-free receipt through the existing verifier.

The exact published dependency is REVM 43.0.3 from [v120](https://github.com/bluealloy/revm/releases/tag/v120). `Cargo.lock` pins the resolved crates and registry checksums. The successful run used Rust 1.100.1 and the upstream v120 lock's `zerocopy` 0.8.42 with one code generation unit after this constrained runner interrupted earlier compiler attempts.

```sh
cargo build --release --locked --jobs 1 \
  --config 'profile.release.package.zerocopy.codegen-units=1' \
  --config 'profile.release.package.zerocopy.opt-level=1'
```

Run `check_certified_views.py` with the resulting binary, the `history` directory and checkpoint from the operator receipt, the pinned wide-value vault compilation and a fresh output filename. Use the installed candidate wheel and pinned Prague dependencies. The archive itself stays read-only during comparison. The three measured arms matched all 14 receipt outcomes, bytes and gas. The read-only worker rejects mutable requests, native value and invalid commitments. State-changing admission requires separate protocol qualification.

## Existing-contract write comparison

`check_certified_write_shadow.py HISTORY WORKER LIBCRYPTO OUTPUT` runs a second worker during keyless replay. Install the qualified Python wheel and its pinned Prague dependencies first. Use the frozen 19-block native vault history with its seals and checkpoint. Pass the built Rust binary and the OpenSSL library used by the certified replay verifier. Choose a new output path.

The comparison launches the Rust worker with `--shadow-existing-storage` for zero-native-value calls to deployed contracts. It compares output, gas, logs and the state delta, and requires each proposed storage write to follow the issued authenticated reads. The original EELS result alone enters the history replay. The run compared 12 calls, including the allowance refusal, and skipped two deployments. The default worker remains read-only. This comparison covers existing contract storage on the retained ERC-4626 workload. Deployment, value transfer, account lifecycle and native activation require their own qualification.

The retained [parallel REVM/EELS vault result](../../docs/evidence/contract-performance/revm-write-shadow.json),
[read-only regression](../../docs/evidence/contract-performance/revm-write-shadow-static-regression.json),
[refusal controls](../../docs/evidence/contract-performance/revm-write-shadow-controls.json) and
[OpenZeppelin coverage register](../../docs/evidence/contract-performance/openzeppelin-execution-coverage.json)
describe the earlier execution coverage. Keep those findings alongside the new workload.

## Signed OpenZeppelin UUPS lifecycle

The Linux qualification command can use REVM to apply actual signed state changes in a disposable native history.
The existing V5 ledger still authorizes each principal, meters resources and verifies the authenticated reads and
effects. The signed qualification worker accepts valueless Ethereum messages that deploy a top-level contract or
change authenticated storage in a deployed contract. The default executable remains read-only. The qualification
launcher opts in explicitly and validates the worker hash, process isolation and result shape.

The fixture compiles original OpenZeppelin Contracts and Contracts Upgradeable 5.6.1 import bytes with Solidity
0.8.35 on Prague. It certifies three signed deployments, an initialized ERC-1967 proxy, an owner-approved UUPS
upgrade with calldata, and storage and ownership readback. It checks unauthorized calls, direct upgrades,
reinitialization, constructor reversion and refusal of the wrong dual-PQ signer before any worker exchange.
The signed archive is replayed with stock EELS, supervised EELS and REVM. Each arm must recover the exact
checkpoint, native TEST supply, all certified application receipts and the authenticated implementation slot.

Use the workflow's manifest and attestation to obtain independently authenticated hashes for `worker`,
`certified/checkpoint.json` and `certified/production.json`. On Linux x86-64 with CPython 3.12, OpenSSL 3.5
and libseccomp2, install the wheel and hash-pinned dependencies in a fresh virtual environment. From a
directory outside the Git checkout:

```sh
python -I -m qualification.revm_prague_reader.signed_trial \
  --worker /absolute/path/to/worker --worker-sha256 "$worker_sha" --libcrypto "$libcrypto" \
  verify --checkpoint-sha256 "$checkpoint_sha" --report-sha256 "$report_sha" \
  --repetitions 3 /absolute/path/to/certified
```

Read `coverage` in the production receipt for the precise adapted native cases. The upstream OpenZeppelin
test suite is a separate qualification. Each timing measures a local replay of the complete 16-certificate
archive. Gas, receipt bytes, state commitments and native supply must agree before comparing timings.
The evidence does not cover distributed throughput or finality, nonzero native currency transfer, nested
account creation or deletion, independent administration, or an activated execution profile.
