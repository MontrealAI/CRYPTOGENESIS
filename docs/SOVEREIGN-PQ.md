# SOVEREIGN post-quantum research qualification

The reserve lab reproduces the NIST Round 3 submissions for FAEST-128f v3.0 and SDitH-CAT1-SHORT. Matching known-answer vectors and cross-verification establish reproducible behavior of the two builds per suite. Each suite's builds come from the same submitter and share components. SQIsign has a separate native research adapter. All three require independent security review before they can be evaluated for admission to a live portfolio. [NIST Round 3 submissions](https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures) · [SQIsign qualification](SOVEREIGN-SQISIGN.md)

## Candidate screening

NIST selected nine candidates in May 2026. HAWK was withdrawn in July 2026 and eight remain under consideration. The findings below distinguish Round 2 analysis from the Round 3 packages. Parameter changes require review against the new specification and fresh evidence. [NIST IR 8610 §§ 2.3, 3](https://doi.org/10.6028/NIST.IR.8610) · [NIST selection and HAWK withdrawal](https://www.nist.gov/news-events/news/2026/05/nine-candidates-advance-third-round-additional-digital-signatures-pqc)

| Candidate | Assumption and design | Qualification boundary |
| --- | --- | --- |
| **FAEST** | AES-based one-way function and VOLE-in-the-Head proof system. | Prior work identified physical leakage and fault risks. Round 3 changed the proof system and needs a fresh review of the commitments, hash use and exact parameters. [FAEST v3 resources](https://faest.info/resources.html) |
| **SDitH** | Syndrome decoding for random linear codes with VOLE-in-the-Head. | Distinct mathematical assumption with shared proof techniques, SHAKE and AES-based pseudorandom generation. Measure production-size batches and worst-case verification before deciding whether the signature size is viable. [SDitH v3 resources](https://www.sdith.org/resources.html) |
| **SQIsign** | Supersingular isogeny and endomorphism problems. | Compact public keys and signatures add a different wire-size tradeoff. NIST reported complex signing and partial-leakage risk. A signer audit and native platform parity remain gates. [SQIsign submission](https://sqisign.org/) |
| **MQOM** | Random multivariate quadratic systems with threshold MPC-in-the-Head. | NIST found competitive size and performance among proof-based schemes and highlighted the need for further classical and quantum random-oracle analysis. Its proof structure overlaps with the other proof-based candidates. [MQOM submission](https://mqom.org/) |
| **UOV** | Structured multivariate quadratic systems based on a hidden oil subspace. | Large public keys, recent parameter-specific cryptanalysis and signing retry leakage matter for validator enrollment and embedded custody. Baseline for comparing the other UOV variants. [NIST IR 8610 § 3.11](https://doi.org/10.6028/NIST.IR.8610) |
| **MAYO** | A compact structured UOV variant. | NIST identified a substantial shortfall in the Round 2 MAYO2 parameters. Gate the exact Round 3 parameter selection on updated analysis and reproduction. [MAYO submission](https://pqmayo.org/) |
| **QR-UOV** | Quotient rings reduce the UOV public-key size. | NIST found comparatively stronger margins against the studied attacks, with additional signing-timing concerns. The separately published archives exceed this lab's current 100 MiB source archive budget. [NIST IR 8610 § 3.13](https://doi.org/10.6028/NIST.IR.8610) · [Round 3 archive sizes](https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures) |
| **SNOVA** | A UOV variant with additional matrix-ring structure. | NIST reports adverse evidence against much of the prior parameter set and expects further design changes. Wait for stable versions and reviewed parameters. [NIST IR 8610 § 3.14](https://doi.org/10.6028/NIST.IR.8610) |
| **HAWK** | Structured lattice hash-and-sign design. | Withdrawn on July 29, 2026 after disclosure of a mathematical vulnerability. Excluded from reserve qualification. [NIST withdrawal notice](https://www.nist.gov/news-events/news/2026/05/nine-candidates-advance-third-round-additional-digital-signatures-pqc) |

NIST dropped CROSS and LESS from the code-based track after reviewing the Round 2 security evidence and resource tradeoffs. Mirath, PERK and RYDE also left the process, with NIST retaining other proof-based candidates for further evaluation. These five remain literature references for comparing alternate assumptions and costs. [NIST IR 8610 §§ 2.3, 3.1, 3.2, 3.6, 3.8, 3.9](https://doi.org/10.6028/NIST.IR.8610)

## License and portability review

The assessment below relies on the notices inside the exact submitted source archives. An upstream repository or IP statement describes its own scope. Before redistribution, inventory all compiled and vendored files, retain the applicable notices, and review the submitter's IP statement where one is published. The lab downloads pinned submissions into disposable storage and publishes measurements and digests. [NIST Round 3 packages and IP statements](https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures)

| Research adapter | Observed code notices | Portability gate |
| --- | --- | --- |
| **FAEST-128f v3.0** | The pinned archive contains MIT-labeled FAEST files and separate Keccak and NIST KAT notices. The author's reference repository publishes an MIT license. [Archive and versioned resources](https://faest.info/resources.html) · [Reference license](https://github.com/faest-sign/faest-ref/blob/main/LICENSE) | The archive supplies an AArch64 implementation. The published native lab matches reference and AVX2 output on Linux x86-64. Independently reproduce AArch64 output before publishing an architecture claim. |
| **SDitH-CAT1-SHORT** | Selected files in the pinned archive include Apache-2.0 and MIT annotations, Keccak dedications and NIST KAT notices. The publisher's repository provides a separate bundled license inventory. [Round 3 archive](https://www.sdith.org/resources.html) · [Publisher's license inventory](https://github.com/sdith/sdith/blob/main/LICENSE.txt) | The package describes a portable C build and x86-64 AES-NI and AVX2 optimizations. The lab compiles the optimized target with explicit x86-64 flags. Test an independent portable build and architecture-specific dispatch before any broader packaging. |
| **SQIsign p324_3** | The archived reference, Broadwell and Arm64 implementations carry Apache-2.0 `LICENSE` and `NOTICE`, with additional MIT and CC0 attributions in the README. A separate submission IP statement accompanies the package. [SQIsign upstream code](https://github.com/SQISign/the-sqisign) · [NIST submission](https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures) | The adapter exercises portable field representations and supplied native code. Native AArch64 validation and signer leakage assurance require separate evidence. [Adapter results and scope](SOVEREIGN-SQISIGN.md) |

## Reserve assessment

An AES failure warrants explicit evaluation before counting FAEST and SDitH as independently surviving. Both draw on related proof techniques and both use Keccak implementations. SQIsign changes the mathematical assumption, but all three must be assessed for common failure in hash functions, entropy, compilers, CPUs, operating systems and signing infrastructure. The baseline uses standardized ML-DSA-65 and SLH-DSA-SHA2-128f. [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) · [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final)

| Gated alternative | What it could provide | What it would require |
| --- | --- | --- |
| **Stateful LMS/HSS or XMSS/XMSS-MT** | Standardized hash-based route for a low-frequency recovery or checkpoint authority. | Non-exportable keys under the NIST profile and state continuity across restoration, replication and operator turnover. Shared hash assumptions with the stateless family remain part of the threat model. [NIST SP 800-208](https://csrc.nist.gov/pubs/sp/800/208/final) |
| **Falcon / FN-DSA** | Compact lattice signatures that could improve bandwidth. | NIST lists FIPS 206 as in development. Final specification, audited sampling and implementation, and an explicit correlated-lattice analysis are needed before counting it in the portfolio. [NIST PQC standardization status](https://csrc.nist.gov/projects/post-quantum-cryptography/post-quantum-cryptography-standardization) |
| **Composite ML-DSA encodings** | An interoperable X.509 transition format when a certificate-based integration requires it. | The published RFC combines ML-DSA with a traditional signature and defines X.509 encoding and verification. The chain's enrollment threshold, retirement and historical continuity still need native policy enforcement. [RFC 10073](https://www.rfc-editor.org/rfc/rfc10073.html) |
| **Prepared reserves, larger portfolios, and scoped recovery** | Different allocations of flexibility between active authorization, a prepared family and narrowly scoped recovery credentials. | A prepositioned public key commits recovery intent before an incident. Admission still requires independent cryptographic evidence, proof of possession and authenticated governance. A wider policy changes fault tolerance only while enough eligible families survive. Recovery remains independently authorized and may never bypass the native PQ floor. [Reserve architecture comparison](RESERVE-EVIDENCE.md) · [Native PQ profile](SOVEREIGN-PQ-ONLY-LAUNCH.md) |

The laboratory accepts only the pinned public submissions and keeps signing and verification within sandboxed processes. It assumes a trusted local OS and compiler. The upstream KAT tools write deterministic synthetic key records only inside private temporary storage, which the runner removes when it exits. The published report includes no signing keys. Crypto timings summarize operation latency on the chosen transcript and machine. Constant-time behavior and validator throughput require separate evidence.

## Reproduce

Use a Linux x86-64 source checkout with AVX2, AES, PCLMULQDQ and BMI2, GCC and G++ with GCC 14-class C23/C++23 support, Make and binutils, OpenSSL development headers, bubblewrap with unprivileged namespaces, and libseccomp. The runner hashes the untouched ZIPs before unpacking approved paths. An updated upstream ZIP requires review and a new checked-in source lock.

```sh
python -m qualification.fetch_pq runs/pq-submissions
python -m cryptogenesis.sovereign_pq --archives runs/pq-submissions \
  --samples 15 --output runs/sovereign-pq-evidence.json
```

On Linux x86-64 systems where the local policy disallows bubblewrap's unprivileged UID mapping, use the restricted Docker backend on a seccomp-enabled, local Docker Engine with Buildx and working memory, CPU and PID controllers. Run the workload as an ordinary user with access to the Engine. The build downloads a digest-pinned Python Trixie base and Debian compiler packages. Its build context contains only the toolchain Dockerfile and the trusted sandbox entrypoint. The built image ID is recorded and the native runs use that exact local image.

```sh
mkdir -p runs
sh qualification/build-pq-toolchain.sh runs/pq-toolchain.iid
make pq-reserve PQ_DOCKER_IMAGE="$(cat runs/pq-toolchain.iid)" \
  PQ_OUTPUT=runs/sovereign-pq-docker-evidence.json
```

The Docker runner retains the daemon's default seccomp protection and loads the same socket-denial filter inside the nonroot research process. It uses no network, a read-only image, no Linux capabilities, `no-new-privileges` and one private, checkout-free bind directory for the public lab inputs and temporary synthetic results. A bounded `/tmp` holds ephemeral compiler scratch. Every candidate passes the socket probe and Docker checks of the restricted process and filesystem before any native source is extracted. Each command has a deadline and the runner removes its uniquely named container even if the attached command times out. The daemon and toolchain image remain part of the local trust base. [Docker's default seccomp profile](https://docs.docker.com/engine/security/seccomp/) · [Docker resource controls](https://docs.docker.com/engine/containers/resource_constraints/)

The fetcher tries the NIST URL first, then the submitter's public alternate link. Both mirrors were checked byte-for-byte against the existing NIST archive digests. The FAEST link may return a Google Drive large-file confirmation form. The fetcher follows the exact public form for the pinned file ID and rejects authentication pages and unexpected forms. Existing local ZIPs are accepted only if they match the same digest. [FAEST resources](https://faest.info/resources.html) · [SDitH resources](https://www.sdith.org/resources.html)

Native code runs with a stripped environment, private filesystem view and PID namespace, and seccomp denial of IPv4, IPv6 and Unix sockets. The startup probe verifies socket denial and isolation from the workspace root. It fails closed if the host cannot establish isolation. The supplied test drivers regenerate 100 upstream known-answer records per implementation and compare each output file to the exact pinned vector digest. The same fixed 384-byte public transcript supplies native benchmarks. Reference signatures are accepted by the optimized build and vice versa. Wrong-key, modified-transcript and modified-signature controls must fail in both builds.

The checked-in evidence contains only public run metadata, source and vector hashes, observations and verdicts. An actual reserve admission would still require independent security qualification, shared-dependency analysis, a signed migration proposal, and separate protocol tests under the combined fault model. [Source lock](../research/sovereign_pq/sources.json)

## Observed results

Each of the four builds reproduced 100 cases byte-for-byte. Both cross-verification directions and all three rejection checks passed for both suites. The numbers below are medians over 15 trials per build using the stated synthetic transcript. All times are milliseconds.

The hosted Docker run at commit `b8845d4f30e23b74a2b97afce02a60b46b8d6de9` separately reproduced all 400 cases and all 10 checks with GCC 14.2.0 and OpenSSL 3.5.9. The downloaded ZIP matched GitHub's SHA-256 `4e5423303c85eaa629878f4681156f93ed0395d496df06726d40f0b069bed11c`. The included image ID matched the report. [Hosted job and artifacts](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46523053135)

| Suite | Build | Public key bytes | Signature bytes | Key generation | Sign | Verify |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| FAEST-128f v3.0 | Reference | 32 | 5,170 | 0.014 | 27.309 | 15.851 |
| FAEST-128f v3.0 | AVX2 | 32 | 5,170 | 0.011 | 0.786 | 0.512 |
| SDitH-CAT1-SHORT | Reference | 70 | 3,721 | 0.059 | 55.818 | 53.379 |
| SDitH-CAT1-SHORT | AVX2 | 70 | 3,721 | 0.039 | 3.801 | 2.851 |

On this host, FAEST was faster across the observed signing and verification trials at the median, while SDitH used a smaller signature. This provides two concrete candidates for further review under different bandwidth and hardware assumptions. The two builds per suite establish cross-build consistency from the same submission. An independent implementation and interoperable consensus deployment remain open. [Raw observations and source hashes](../evidence/sovereign-pq-round3.json)

Each build process inherits a 2 GiB address-space limit, a 128 MiB per-file limit and disabled core dumps. The outer runner enforces command deadlines and caps captured output. The Docker backend additionally caps each command's process tree at 2 CPUs, 2 GiB memory without swap, 128 processes and a 128 MiB temporary filesystem. Aggregate disk usage in the public bind directory, constant-time behavior and worst-case verification under public load remain external qualification tasks.
