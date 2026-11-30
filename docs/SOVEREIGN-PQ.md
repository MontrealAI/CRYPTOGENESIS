# SOVEREIGN post-quantum research qualification

The two studied suites, FAEST-128f v3.0 and SDitH-CAT1-SHORT, are NIST Round 3 submissions. Their publisher-supplied reference and optimized builds exercise different native paths. A matching known-answer file and cross-verification establish reproducible behavior for these versions. Both builds come from the same submitter and share components. The exercise provides no independent cryptographic audit, side-channel assessment, protocol activation decision or production security guarantee. [NIST Round 3 submissions](https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures)

## Design choices and adverse findings

| Candidate or baseline | Distinct dependency | What remains open |
| --- | --- | --- |
| FAEST-128f v3.0 | AES-based one-way function with VOLE-in-the-Head proof machinery. | The submitted version changes the proof machinery from round two. Its commitments and hash dependencies still need independent review. Published analysis discussed physical leakage and fault risks in an earlier implementation. |
| SDitH-CAT1-SHORT | Syndrome decoding for random linear codes, with VOLE-in-the-Head. | A different hardness assumption still shares the construction class, SHAKE and implementation dependencies. This suite also uses AES in internal pseudorandom generation. |
| MAYO | Multivariate equations in the UOV family. | NIST's round-two report describes parameter-specific adverse evidence. New parameters warrant fresh review and a separate reproducible build. |
| SQIsign | Supersingular isogeny and endomorphism problems. | Compact encodings merit evaluation. NIST identified complex signing and reported partial leakage risks that require assessment. |
| ML-DSA and SLH-DSA | Standardized module-lattice and stateless hash-based families. | They remain the current chain baseline. A replacement portfolio should preserve independence against the precise failure under study. |
| HAWK | Structured lattice-based assumption. | The team withdrew the submission on July 29, 2026 after a disclosed mathematical vulnerability. |

An AES failure warrants explicit evaluation before treating these two builds as independent of each other. Changing the mathematical assumption alone cannot isolate the host, compiler, CPU, entropy, shared verification components or operational key custody. [NIST IR 8610](https://csrc.nist.gov/pubs/ir/8610/final) · [FAEST v3 resources](https://faest.info/resources.html) · [NIST announcement and HAWK update](https://www.nist.gov/news-events/news/2026/05/nine-candidates-advance-third-round-additional-digital-signatures-pqc)

The laboratory accepts only the pinned public submissions and keeps signing and verification within sandboxed processes. It assumes a trusted local OS and compiler. The upstream KAT tools write deterministic synthetic key records only inside private temporary storage, which the runner removes when it exits. The published report includes no signing keys. Crypto timings summarize operation latency on the chosen transcript and machine. Constant-time behavior and validator throughput require separate evidence.

## Reproduce

Use a Linux x86-64 source checkout with AVX2, AES, PCLMULQDQ and BMI2, GCC and G++ with GCC 14-class C23/C++23 support, Make and binutils, OpenSSL development headers, bubblewrap with unprivileged namespaces, and libseccomp. The runner hashes the untouched ZIPs before unpacking approved paths. An updated upstream ZIP requires review and a new checked-in source lock.

```sh
python -m qualification.fetch_pq runs/pq-submissions
python -m cryptogenesis.sovereign_pq --archives runs/pq-submissions \
  --samples 15 --output runs/sovereign-pq-evidence.json
```

The fetcher tries the NIST URL first, then the submitter's public alternate link. Both mirrors were checked byte-for-byte against the existing NIST archive digests. The FAEST link may return a Google Drive large-file confirmation form. The fetcher follows the exact public form for the pinned file ID and rejects authentication pages and unexpected forms. Existing local ZIPs are accepted only if they match the same digest. [FAEST resources](https://faest.info/resources.html) · [SDitH resources](https://www.sdith.org/resources.html)

Native code runs with a stripped environment, private filesystem view and PID namespace, and seccomp denial of IPv4, IPv6 and Unix sockets. The startup probe verifies socket denial and isolation from the workspace root. It fails closed if the host cannot establish isolation. The supplied test drivers regenerate 100 upstream known-answer records per implementation and compare each output file to the exact pinned vector digest. The same fixed 384-byte public transcript supplies native benchmarks. Reference signatures are accepted by the optimized build and vice versa. Wrong-key, modified-transcript and modified-signature controls must fail in both builds.

The checked-in evidence contains only public run metadata, source and vector hashes, observations and verdicts. An actual reserve admission would still require independent security qualification, shared-dependency analysis, a signed migration proposal, and separate protocol tests under the combined fault model. [Source lock](../research/sovereign_pq/sources.json)

## Observed results

Each of the four builds reproduced 100 cases byte-for-byte. Both cross-verification directions and all three rejection checks passed for both suites. The numbers below are medians over 15 trials per build using the stated synthetic transcript. All times are milliseconds.

| Suite | Build | Public key bytes | Signature bytes | Key generation | Sign | Verify |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| FAEST-128f v3.0 | Reference | 32 | 5,170 | 0.014 | 27.309 | 15.851 |
| FAEST-128f v3.0 | AVX2 | 32 | 5,170 | 0.011 | 0.786 | 0.512 |
| SDitH-CAT1-SHORT | Reference | 70 | 3,721 | 0.059 | 55.818 | 53.379 |
| SDitH-CAT1-SHORT | AVX2 | 70 | 3,721 | 0.039 | 3.801 | 2.851 |

On this host, FAEST was faster across the observed signing and verification trials at the median, while SDitH used a smaller signature. This provides two concrete candidates for further review under different bandwidth and hardware assumptions. The two builds per suite establish cross-build consistency from the same submission. An independent implementation and interoperable consensus deployment remain open. [Raw observations and source hashes](../evidence/sovereign-pq-round3.json)

Each build process inherits a 2 GiB address-space limit, a 128 MiB per-file limit and disabled core dumps. The outer runner enforces command deadlines and caps captured output. Aggregate CPU, memory and disk across a process tree, constant-time behavior and worst-case verification under public load remain external qualification tasks.
