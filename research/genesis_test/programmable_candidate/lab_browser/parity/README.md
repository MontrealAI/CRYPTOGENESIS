# Disposable browser parity laboratory

**Not a wallet, general browser runtime, publisher input or deployment candidate.** Do not serve these files publicly or load the laboratory adapter in a release. This adds a stricter interoperability test beside the existing two-fixture regression and does not change any founding source, VM mode, or verification rule.

The native oracle uses the exact authenticated v3.3.3 TEST archive and the independently retained Wasmtime 51.0.0 wheel. Three fresh fixture-only chains produce native three-seat signatures for nineteen blocks. A real Chromium Web Worker runs the original ledger and verifies each certificate, complete native state commitment, transaction ID, normalized Compute receipt, and storage effect.
 
- The original straight-line contract still rolls back at fuel 40, commits with 62 fuel at limit 80, and is followed by a 7 TEST transfer.
- The new contract uses an integer loop, branches, both arms of an `if`, storage, and a host event. At budget 1 or 55 it reverts with null measured fuel, no storage/event/deposit, and only the existing native fee handling. It then commits both arms at exactly 123 and 137 measured fuel, followed by a 7 TEST transfer on the same fixture chain.
- The original, pinned reference asset contract additionally exercises bounded calls to earlier module functions, fungible-token and NFT definition, mint and transfer, and a declined duplicate NFT move. The same chain then accepts a native 7 TEST transfer. All nine receipts and state commitments agree.
- A valid native module containing an unimplemented floating-point instruction and a module without the required interface are both refused. Refused bytecode cannot produce a success.

The lab recognizes a small instruction and host ABI subset from the binary, not embedded contract digests. It accounts for function entry and loop-header exhaustion separately, uses the pinned upstream v51 default costs for admitted opcodes, and marks only its own explicit metering guard failure. Adapter exceptions and unexpected browser execution errors abort verification. It disallows memory, tables, cross-contract calls, recursive and forward calls, arbitrary numeric features and unsupported imports. It does not implement the complete admitted native profile, all trap modes, or the production adapter. See the upstream [default operator costs](https://github.com/bytecodealliance/wasmtime/blob/v51.0.0/crates/environ/src/tunables.rs) and [fuel translation](https://github.com/bytecodealliance/wasmtime/blob/v51.0.0/crates/cranelift/src/func_environ.rs).

The fixture signs in a test process, not with independent validator operators. No iPhone/Safari, wallet send, certified four-host operation, public release, or production engine qualification is implied. The browser is not relying on a gateway claim.

## Reproduce locally

`bash qualify.sh /path/to/sovereign-validator-TEST.tar.gz /path/to/wasmtime-51.0.0-py3-none-manylinux1_x86_64.whl /path/to/chrome-headless-shell /path/to/original/sovereign_compute/contracts/multi_asset.wat`

Use Linux x86_64, Python 3, Node with locally installed Playwright (or set NODE_PATH), and a locally available Chromium binary. Supply the stock archive from the authenticated TEST release and verify the publisher attestation before handing it to this lab. The script checks the archive and wheel digests, every stock browser asset and the exact original asset source digest, creates disposable identities without exporting private keys, serves only the temporary lab on loopback, blocks outside browser requests, and discards the fixture on exit. The public proof bytes and roots are regenerated and intentionally vary with fresh fixture identities. No secret material, fixture archive or binary is checked in.
