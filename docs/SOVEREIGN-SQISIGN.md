# SQIsign Round 3 native reproduction

SQIsign 3.0 is an additional post-quantum signature candidate based on supersingular isogenies and the endomorphism ring problem. It exercises a different hard problem and signature construction from the FAEST and SDitH VOLE-in-the-head candidates. The comparison scope is the candidate's declared NIST Level I parameter set, `p324_3`. The same broad hash, randomness, toolchain, implementation and custody dependencies still require separate assessment. [NIST Round 3 candidates](https://csrc.nist.gov/Projects/pqc-dig-sig/round-3-additional-signatures) · [Round 3 specification, September 1, 2026](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/sqisign_specification.pdf)

The runner reproduced the 100 published records byte-for-byte in portable 64-bit field mode, portable 32-bit field mode, and the supplied Broadwell assembly build. Each build created a fresh synthetic transcript with the native implementation's system RNG. Each transcript verified in the two other builds, for six directed checks. Wrong-key, changed-message, changed-signature and truncated-message controls were rejected by each build. All three used an 83-byte public key, a 200-byte signature and a 384-byte workload. The portability evidence covers field arithmetic modes on one Linux x86-64 host. Native Arm64 execution remains unverified.

The primary input is the [official SQIsign NIST Round 3 ZIP](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/sqisign.zip). When that download is unavailable, the runner fetches the separately pinned [submitters' `nist-v3` source at commit `6d017708`](https://github.com/SQISign/the-sqisign/tree/6d017708db403bf83977fa70770fc4f7f9e9ff21), linked by the [SQIsign project](https://sqisign.org/). Reports identify the distribution actually used. The two archives have different package hashes and identical published Level I KATs and license bytes. The runner also checks a 345-file build-input manifest against both distributions. The official Broadwell package sets a different default build variant in its top-level CMake record. The manifest normalizes that setting because the runner explicitly chooses the variant. Four upstream multiprecision test files outside the target build and packaging documentation also differ.

| Input | SHA-256 |
|---|---|
| NIST submission ZIP | `c2136c49a103f94b69e1a79b3385ad087184b0daee08954ad6807e860edf2261` |
| Submitters' pinned Git ZIP | `95308dd39f618e19ff8c9334989426f958a56e3dd64b829906e35c089865d07f` |
| Scoped build-input manifest | `5404c825a9bfea3f6ffc4bfddec88a4777414bb3f1f58c0a0ce9c16705511096` |
| `PQCsignKAT_270_SQIsign_p324_3.rsp` | `b632c926c72692f850a71b7f7bb338fb1aeee0d9f3362aa35a8ac6255ca3155b` |
| Submitted reference and optimized `LICENSE` file | `c6596eb7be8581c18be736c846fb9173b69eccf6ef94c5135893ec56bd92ba08` |

The submitted license is Apache-2.0. Source files such as the NIST-derived KAT generator retain their own notices. The adapter builds the pinned reference and optimized code without rewriting the submission sources, using an added local harness linked to the upstream public NIST API. CRYPTOGENESIS ships the harness and measured report. The source ZIP is a separate public input.

## Reproduce

From a Linux x86-64 host with ADX, BMI2 and AVX2 and the existing restricted Docker research toolchain:

```sh
mkdir -p runs
sh qualification/build-pq-toolchain.sh runs/sqisign-toolchain.iid
python -m qualification.sqisign --fetch \
  --archive runs/pq-sources/sqisign.zip \
  --docker-image "$(cat runs/sqisign-toolchain.iid)" \
  --samples 5 --output runs/sqisign-evidence.json
```

The qualifier accepts a separately acquired file that matches either pinned ZIP hash. Without `--docker-image` it uses the existing bubblewrap sandbox and needs `bwrap`, libseccomp, CMake, GCC, Make and OpenSSL development files. `--cmake-root` supplies a separately verified CMake installation when there is no system CMake. The local run used the [official Kitware CMake 3.31.6 x86-64 bundle and published checksum](https://github.com/Kitware/CMake/releases/tag/v3.31.6).

The probe checks that IPv4, IPv6 and Unix sockets are refused in the unprivileged research process. Compilation and the native tests then run under the same bounded sandbox. Only disposable messages, published test vectors and generated public transcript bytes enter the cross-check. The table reports five-sample medians from the NIST ZIP run on the Intel Xeon Platinum 8573C host. The submitters' archive independently passed the same vectors, six interoperability checks and negative controls. The benchmark excludes validator process and transaction-generation costs. [NIST ZIP evidence](../evidence/sovereign-sqisign-round3.json) · [Submitters' Git ZIP evidence](../evidence/sovereign-sqisign-publisher.json)

| Build | Key generation | Signing | Verification |
|---|---:|---:|---:|
| Portable, 64-bit field radix | 19.35 ms | 53.82 ms | 7.80 ms |
| Portable, 32-bit field radix | 37.36 ms | 112.27 ms | 13.97 ms |
| Broadwell assembly | 17.04 ms | 42.38 ms | 4.61 ms |

The same command on native Linux AArch64 verifies the two portable radix modes and the submitted Arm64 assembly. The qualifier matches the host and sandbox architectures, checks each executable's ELF machine field and records its digest. The Arm64 submission's build manifest uses the same 345 source records after normalizing only the default build target, which the qualifier sets explicitly. Hosted Arm64 results are available under the exact revision's reserve workflow. [Native workflow](../.github/workflows/native-arm-reserves.yml)

## Separate Rust verifier

An optional check builds Anchorage's `sqisign-verify` 0.6.1 from its pinned Cargo lockfile using only the portable Rust arithmetic backend. It verifies the Level I NIST signatures and a fresh synthetic transcript from each of the three native C builds. It also tests a different valid public key, a changed message, a truncated signature and a truncated public key for every record. The verifier receives only public bytes. The Rust port follows the reference verification logic and retains shared protocol assumptions. [Versioned verifier documentation](https://docs.rs/sqisign-verify/0.6.1/sqisign_verify/)

On Linux x86-64, the Rust port verified all 100 published records and all three fresh C signatures. All four defensive controls failed verification for each of the 103 inputs, for 412 expected rejections. The same run reproduced 100 known-answer records in each C build and passed the six distinct C-to-C interoperability checks. [Run evidence](../evidence/sovereign-sqisign-rust-interop.json)

Set `RUST_ROOT` to the install prefix of a trusted standalone Rust distribution and fetch the locked Cargo dependencies into a dedicated cache. The test builds offline in a separate bubblewrap workspace with a read-only compiler mount. During compilation an anonymous Unix socket pair is available so Cargo can launch compiler processes. The verifier runs with the original socket-denying policy and receives only the rechecked NIST vectors and size-checked public transcripts. Rust 1.90.0 was used for the recorded experiment. Supply `--cmake-root` when system CMake is unavailable.

```sh
mkdir -p runs
CARGO_HOME="$PWD/runs/sqisign-cargo" PATH="$RUST_ROOT/bin:$PATH" \
  "$RUST_ROOT/bin/cargo" fetch --locked --manifest-path qualification/sqisign-verifier/Cargo.toml
python -m qualification.sqisign --fetch \
  --archive runs/pq-sources/sqisign.zip \
  --rust-root "$RUST_ROOT" --cargo-cache runs/sqisign-cargo \
  --samples 3 --output runs/sqisign-rust-interop.json
```

**Vérification en Rust.** Le port Rust 0.6.1 a vérifié les 100 signatures de niveau I publiées par le NIST et une signature produite par chacune des trois compilations C. Quatre contrôles par signature ont confirmé 412 rejets. Le test s’est exécuté hors réseau. Sa portée couvre l’interopérabilité des signatures dans un seul sens sur une seule architecture.

## Continuum signer qualification

The Continuum laboratory adds real detached signing in both directions with the NIST C reference and Anchorage Digital's Rust signer at the pinned release `v0.6.40`. Its portable Arm64 Rust target ran as an AArch64 ELF via QEMU 10.0.13 on the x86-64 host. Across the three builds, all six directed pairs accepted three fresh Level I signatures each and rejected four controls per transcript, for **18 accepted signatures and 72 expected rejections**. The test uses a different generated key, a changed message, a changed signature, and a truncated signature. This checks emulated instruction and encoding portability. The hosted Arm64 gate covers the C builds. The Rust signer, hardware performance, and hardware behavior need separate native evaluation. [Measured report](../evidence/continuum-sqisign-roundtrip.json) · [Pinned Rust source](https://github.com/anchorageoss/sqisign-rs/tree/bd8bebd36177449c7080eb1310f2f121de352bec)

The Rust signer also regenerated **300 official NIST known answers** at Levels I, III and V on x86-64. The gate compared the Rust project's three vector files byte for byte with the pinned NIST ZIP before building. It then checked deterministic key and signature encodings, verification with cold and prepared keys, and modified-message rejection. Level III and V coverage is scoped to these known answers. Fresh cross-build results use Level I, and an operational parameter choice remains an independent review decision.

The bridge limits each operation to one disposable key or signature request in a new private workspace. The runtime mounts the selected executable read-only, denies sockets and enforces resource limits. Its identity records the pinned C source, harness and executable digests. Host staging uses short-lived software keys. Custody, hardware faults, timing leakage and independence between operators are separate qualifications.

The C and Rust implementations use different build and arithmetic paths and retain reference design lineage. The Rust publisher describes variable-time signing, limited zeroization coverage for some temporaries, and an incomplete constant-time audit. The two software implementations share the host, randomness, mathematical specification and related hash assumptions. The timing observations include process launch and file transport. [Pinned Rust security policy](https://github.com/anchorageoss/sqisign-rs/blob/bd8bebd36177449c7080eb1310f2f121de352bec/SECURITY.md)

| Research candidate | Executed evidence | Open before reserve admission |
| --- | --- | --- |
| SQIsign v3 | C known answers and bidirectional C/Rust signatures, Arm64 emulation, and Rust Level I/III/V known answers | Native Arm64, independent cryptographic and implementation review, side-channel and fault assessment, custody, and operational parameter selection |
| FAEST v3 | Reference and optimized submission builds on x86-64, known answers and fresh laboratory signatures | Bidirectional checks against a separate signing implementation, native Arm64, and independent review of shared hash, entropy and VOLE-related assumptions |
| SDitH v3 | Reference and AVX2 submission builds on x86-64, known answers and fresh laboratory signatures | Separate signing implementation and native Arm64, plus review of shared hash, entropy and VOLE-related assumptions |

All three remain under consideration in NIST's additional-signatures process. FAEST uses a symmetric-primitive construction and SDitH uses syndrome decoding. Both use VOLE-in-the-head techniques. These differences motivate a dependency assessment alongside their individual tests. [NIST Round 3 candidates](https://csrc.nist.gov/Projects/pqc-dig-sig/round-3-additional-signatures) · [FAEST v3 resources](https://faest.info/resources.html) · [SDitH v3 resources](https://sdith.org/resources.html) · [FAEST and SDitH evidence](../evidence/sovereign-pq-round3.json)

To reproduce, use the pinned NIST ZIP, an installed Rust 1.90.0 toolchain, and a dedicated Cargo cache. The preparation commands acquire packages. Compilation and the cross-signing checks are offline.

```sh
mkdir -p runs
git clone --depth 1 --branch v0.6.40 https://github.com/anchorageoss/sqisign-rs runs/sqisign-rust-source
prep="$(mktemp -d)"
cp -R qualification/sqisign-signer/. "$prep/"
git -C runs/sqisign-rust-source -c tar.umask=0002 archive --format=tar --prefix=upstream/ \
  bd8bebd36177449c7080eb1310f2f121de352bec | tar -xf - -C "$prep"
CARGO_HOME="$PWD/runs/sqisign-cargo" PATH="$RUST_ROOT/bin:$PATH" \
  "$RUST_ROOT/bin/cargo" fetch --locked --manifest-path "$prep/Cargo.toml"
CARGO_HOME="$PWD/runs/sqisign-cargo" PATH="$RUST_ROOT/bin:$PATH" \
  "$RUST_ROOT/bin/cargo" fetch --locked --manifest-path "$prep/upstream/Cargo.toml"
python -m qualification.sqisign_continuum \
  --archive runs/pq-sources/sqisign.zip --rust-source runs/sqisign-rust-source \
  --rust-root "$RUST_ROOT" --cargo-cache runs/sqisign-cargo \
  --arm-std "$ARM_STD" --arm-emulator "$ARM_EMULATOR" --known-answers \
  --samples 3 --output runs/sqisign-continuum-roundtrip.json
```

`ARM_STD` is the [checksummed Rust 1.90.0 Arm64 musl archive](https://static.rust-lang.org/dist/2025-09-18/rust-std-1.90.0-aarch64-unknown-linux-musl.tar.xz). `ARM_EMULATOR` is the trusted x86-64 host's QEMU user-mode executable for AArch64. The measured executable came from the authenticated Debian `qemu-user` package. Omit both Arm options for native x86-64 cross-signing only. Supply `--cmake-root` if CMake is unavailable at `/usr/bin/cmake`.

**Qualification Continuum.** Les tests de signature croisée ont validé 18 signatures fraîches et confirmé 72 rejets attendus entre le code C, Rust sur x86-64 et Rust sur Arm64 sous QEMU. Le port Rust a également reproduit les 300 vecteurs officiels du NIST des niveaux I, III et V. L'exécution sur matériel Arm64, la garde des clés, l'évaluation des canaux auxiliaires et l'examen cryptographique indépendant restent des conditions d'admission. [Résultats](../evidence/continuum-sqisign-roundtrip.json)

## Qualification boundary

The submission authors describe signing complexity, variable-time behavior in the submitted implementation and evolving concrete security estimates for the underlying problem. The two portable builds and optimized assembly share the same submission's higher-level code. Matching encodings and interoperable signatures establish agreement for the sampled and published vectors. Verification by an implementation developed independently from the reference, side-channel qualification, production parameter selection, independent expert review and admission into a SOVEREIGN policy remain open. [Round 3 specification, sections 1.1, 1.4 and 8.5](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/sqisign_specification.pdf)
