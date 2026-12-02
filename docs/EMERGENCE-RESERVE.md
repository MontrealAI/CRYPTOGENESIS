# EMERGENCE reserve qualification

SQIsign and FAEST remain confined to disposable research profiles. Public auditors can now replay their signature history while keeping signer operations outside the verification processes. The live ML-DSA and SLH-DSA registry and the existing valueless signing experiments keep their established behavior. [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) · [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final) · [NIST additional signature candidates](https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures)

## Public verification boundary

The qualifier builds the pinned reference packages offline. SQIsign uses the submitter's `ENABLE_SIGN=OFF` configuration and the namespaced detached verification entry. FAEST calls its detached verification entry and selects the bundled Keccak implementation. Function and data section collection removes uncalled FAEST signing entry points from the linked executable. The verifier checks the archive and published vector digests, exact public wire sizes, ELF architecture and linked symbol and library boundaries. The only permitted dynamic library is `libc.so.6`. The gate rejects an unexpected loader search path, a missing verification entry or a match for named signing and entropy symbols.

Each verification runs with the selected executable and public request directory mounted read-only. The runtime confirms that `keygen` and `sign` return rejection, a request-directory write fails, and network and Unix socket creation are denied. The Python replay adapter also rejects signing and key generation. Public verification still relies on the chosen source, compiler, system C library, loader, Linux kernel, common cryptographic primitives and independently obtained chain pins. The linked-symbol and runtime checks establish the inspected boundary on the recorded builds. They do not establish the mathematical soundness of verification or secret isolation on a signing device.

| Checked boundary | Measured Linux x86-64 result |
| --- | --- |
| SQIsign p324_3 | 114 distinct symbol names inspected, `sqisign_p324_3_ref_crypto_sign_verify` present, zero matching signing or entropy names, and only `libc.so.6` needed. |
| FAEST-128f v3.0 | 271 distinct symbol names inspected, `faest_128f_verify` present, zero matching signing or entropy names, and only `libc.so.6` needed. |
| Input and authority | Both executables rejected signing and key generation. Both check runs confirmed the read-only request mount and socket denial. The native replay supplied only public keys, signatures and bounded messages. |
| Signed histories | Fresh verification of all 19 and 22 certified blocks, including genesis possession and every contemporaneous round seal, recovered 963 valueless units for Alice and 37 for Bob on both ASCENSION campaigns. |

## Candidate and common-mode review

| Candidate | Qualified boundary | Open assurance |
| --- | --- | --- |
| SQIsign v3 | `p324_3` targets the submitter's NIST Level I. The reference verifier accepts an 83-byte public key and 200-byte signature. Same-source C variants have native x86-64 and Arm64 interoperability evidence. Anchorage's separate Rust port offers another code path with reference lineage and bidirectional C/Rust evidence. | The submission explicitly states the supplied implementations are non-constant-time overall. Choose the parameter class and validate implementation lineage, signer binary, hardware protection and signing environment independently. Results on `p324_3` cover that wire profile. Ledger admission at other levels is a separate decision. [NIST SQIsign specification, §§1.1, 5.2, 7 and 8.5](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/sqisign_specification.pdf) · [Pinned Rust security policy](https://github.com/anchorageoss/sqisign-rs/blob/bd8bebd36177449c7080eb1310f2f121de352bec/SECURITY.md) |
| FAEST v3 | The pinned `FAEST-128f` profile uses a 32-byte public key and 5,170-byte signature. Its reference and optimized C/C++ variants are one submission lineage, with native x86-64 and Arm64 results. The submission changes the protocol across versions. | A separately authored verifier and signer for the exact v3 profile remain open. The published Rust package at 0.3.0 targets v2. The specification's reductions are model- and assumption-dependent. Choose deployment parameters and assess the actual hardware and signing code independently. [FAEST v3 specification, §§7, 9 and 10](https://faest.info/faest-spec-v3.0.pdf) · [Publisher version history](https://faest.info/resources.html) · [Rust crate](https://docs.rs/faest/0.3.0/faest/) |
| SDitH v3 | The submission is a syndrome-decoding alternative with a VOLE-in-the-head proof and AES or Rijndael components. Existing x86-64 qualification is scoped to the laboratory variants and published vectors. | Evaluate an independent implementation, the exact intended hardware and its shared construction dependencies before considering a reserve profile for live roles. [NIST SDitH specification, §§1, 2 and 5](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/SDitH_specifications.pdf) |

SQIsign and FAEST bring distinct primary hardness assumptions. Both also use the Keccak family. The pinned SQIsign source uses SHAKE256 to derive separated PRNG streams. FAEST uses SHAKE and its AES-based construction. The two disposable signing paths rely on Linux `getrandom`. Changes involving Keccak, entropy, the compiler or administrator-controlled infrastructure warrant review of both profiles. A shared primitive gives a review dependency, and the consequence of a specific failure depends on its role in each construction. FAEST and SDitH share VOLE-in-the-head and symmetric building blocks. Multiple build paths under one upstream team or one toolchain leave shared development and supply-chain dependencies. [SQIsign symmetric cryptography, §3.3](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/sqisign_specification.pdf) · [FAEST building blocks, §§3 and 4](https://faest.info/faest-spec-v3.0.pdf) · [SDitH specification](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/SDitH_specifications.pdf)

## Outstanding admission evidence

- An independent cryptographic reviewer needs the exact profile, target security category, expected key lifetime and signature volume, and the threat model for multi-target and common-mode failure.
- An independent implementation reviewer needs the exact signing binary, toolchain and source manifest, approved signer device and firmware, and artifacts from device-specific timing, physical leakage, and fault-resistance evaluation.
- An authorized operator needs a real hardware key mechanism that generates the selected profile on the device, attests its firmware and key provenance, demonstrates proof of possession and keeps the private key outside the host. Backup, rotation, revocation and disaster recovery require exercises with named independent recovery custodians. Record the distinct administrative, entropy and infrastructure dependencies for account, validator, governance and witness keys.
- Qualification authorities need authenticated, scope-bound reviewer decisions and a separately authorized enrollment ceremony. The public verifier handles evidence for those decisions. Production admission and asset activation carry their own authority.

## Reproduce

Use trusted GCC 14 and binutils, CMake 3.31.6, Make, bubblewrap, libseccomp and OpenSSL 3.5.9 for the measured Linux x86-64 environment. Obtain the exact public archives using the existing source acquisition procedure. `FOUR_CAMPAIGN` and `SEVEN_CAMPAIGN` contain the signed valueless ASCENSION campaign archives and their round seals. Supply the chain and tip pins from an independent record. The measured pins, receipts, ledger digests and provider identities are in the [retained report](../evidence/emergence-reserve-public-verifier.json). Fresh fixtures can be constructed using the [ASCENSION campaign instructions](CONTINUUM-ASCENSION.md).

```sh
python -m unittest tests.test_reserve_verifier tests.test_sovereign_pq \
  tests.test_sqisign tests.test_faest_bridge tests.test_reserve_crypto -v

python -m qualification.reserve_verifier \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" \
  --campaign "$FOUR_CAMPAIGN" "$FOUR_CHAIN_ID" "$FOUR_TIP" \
  --campaign "$SEVEN_CAMPAIGN" "$SEVEN_CHAIN_ID" "$SEVEN_TIP" \
  --output runs/emergence-reserve-public-verifier.json
```

Pass `--cmake-root` for a trusted standalone CMake installation. The report applies to the measured x86-64 verifier builds. The separate [native Arm64 workflow](../.github/workflows/native-arm-reserves.yml) qualifies the original research signing and verification variants.

The recorded ASCENSION migration archives came from `3229c62d344a847c5137126a2ba4c09ee0967a90`. The public verifier code and regression tests were qualified at `104dbf601f389ba169fd4eaa99ee2382dd394911`. Two local builds and replays yielded identical binary identities, certified receipts and report bytes. The retained report SHA-256 is `a4d95f68bd6d8ad79fccfd9f8f62e1ff934420ffa1e141ecdc4f05c9eee4cea8`.
