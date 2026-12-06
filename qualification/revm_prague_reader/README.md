# Isolated REVM Prague reader

This worker exposes bounded static messages through the issued Prague V5 broker. The broker resolves accounts and storage from the pinned native ledger. The candidate borrows the existing exact-target commitment check and passes its effect-free receipt through the existing verifier.

The exact published dependency is REVM 43.0.3 from [v120](https://github.com/bluealloy/revm/releases/tag/v120). `Cargo.lock` pins the resolved crates and registry checksums. The successful run used Rust 1.100.1 and the upstream v120 lock's `zerocopy` 0.8.42 with one code generation unit after this constrained runner interrupted earlier compiler attempts.

```sh
cargo build --release --locked --jobs 1 \
  --config 'profile.release.package.zerocopy.codegen-units=1' \
  --config 'profile.release.package.zerocopy.opt-level=1'
```

Run `check_certified_views.py` with the resulting binary, the `history` directory and checkpoint from the operator receipt, the pinned wide-value vault compilation and a fresh output filename. Use the installed candidate wheel and pinned Prague dependencies. The archive itself stays read-only during comparison. The three measured arms matched all 14 receipt outcomes, bytes and gas. The read-only worker rejects mutable requests, native value and invalid commitments. State-changing admission requires separate protocol qualification.
