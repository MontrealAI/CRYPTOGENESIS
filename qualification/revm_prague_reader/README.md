# Isolated REVM Prague reader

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
