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

## Qualification boundary

The submission authors describe signing complexity, variable-time behavior in the submitted implementation and evolving concrete security estimates for the underlying problem. The two portable builds and optimized assembly share the same submission's higher-level code. Matching encodings and interoperable signatures establish correctness for this sample and published vectors. Independent implementation agreement, side-channel qualification, production parameter selection, independent expert review and admission into a SOVEREIGN policy remain open. [Round 3 specification, sections 1.1, 1.4 and 8.5](https://csrc.nist.gov/csrc/media/Projects/pqc-dig-sig/documents/sqisign_specification.pdf)
