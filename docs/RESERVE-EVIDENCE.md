# REGENESIS reserve qualification

**Verdict.** RSA-PSS supplies real fourth-family signatures for an isolated, valueless protocol experiment. A production-grade post-quantum replacement remains **NOT VERIFIED**. The reserve implementation is separate from the default GENESIS algorithm list. Treat experimental regeneration evidence as a demonstration of authenticated transition mechanics under a single-family fault model.

## Implemented reserve

The research suite is `rsa-pss-3072-sha384` in the integer-factorization family. OpenSSL generates and uses RSA-PSS keys with a 3,072-bit modulus, public exponent 65,537, SHA-384, MGF1-SHA-384 and a 48-byte signing salt. Key parsing requires the canonical DER SubjectPublicKeyInfo encoding with the RSA-PSS OID and exact restrictions, including a 48-byte minimum salt in the key. Each signing and verification operation separately enforces an exact 48-byte salt. Existing Ed25519, ML-DSA and SLH-DSA encodings remain as registered. FIPS 186-5 defines RSA signatures. The project uses the OpenSSL default provider and makes no module-validation claim. [NIST FIPS 186-5](https://csrc.nist.gov/pubs/fips/186-5/final) · [RFC 8017](https://www.rfc-editor.org/rfc/rfc8017) · [RFC 4055](https://www.rfc-editor.org/rfc/rfc4055.html) · [OpenSSL RSA-PSS parameters](https://docs.openssl.org/3.5/man3/EVP_PKEY_CTX_set_rsa_pss_keygen_md/)

The admissible laboratory sequence starts by retiring elliptic-curve credentials. Joint Ed25519 and RSA-PSS eligibility under a two-family threshold would expose the policy to a shared Shor failure. Subsequent isolated tests can model either lattice or hash-based failure. RSA-PSS is distinct at the level of its integer-factorization family, while a cryptanalytically relevant quantum computer remains a common failure mode for RSA and elliptic-curve discrete-log signatures. A simultaneous RSA break and loss of either remaining family defeats a two-family threshold if both compromised families are eligible. After the second retirement, the experiment leaves two eligible families. Any further retirement would leave fewer families than the threshold requires. [NIST IR 8547 §2.1.1](https://csrc.nist.gov/pubs/ir/8547/final)

Algorithm math is one part of the threat model. OpenSSL, the OS process boundary, CPU, entropy, key storage and operator custody are shared. RSA-PSS uses SHA-384, which is also one leg of the ledger's paired digest. SLH-DSA here uses a SHA-2 construction and ML-DSA uses SHAKE. Code paths, hardware and assumptions must be evaluated for the particular common failure before counting them as distinct defenses. Moving credentials to separate devices helps containment only when the resulting dependencies are also independent.

## Alternative comparison

| Architecture | Demonstrable benefit | Main limit or cost |
|---|---|---|
| Current two-of-three | Two surviving eligible families suffice under one isolated family failure. Existing executable chain and history supply the baseline. | After retirement, both survivors are required. A lost surviving key can prevent migration for its owner. |
| Predeclared inactive reserve | An authenticated admission can restore a third eligible family after retirement and proofs of possession can bind its keys. The predeclared implementation narrows downgrade and undisclosed-algorithm risk. | Predeclaration requires advance qualification. RSA-PSS only supplies this experiment's classical reserve, with the shared Shor boundary above. |
| Larger active portfolio | With independent families, 3-of-5 can reject up to two forged families and still has three if two fail and all survivors are available. | It requires five qualified families, additional custody, bandwidth and validation cost. With a 2-of-4 threshold the two-family forgery boundary stays the same and more pairs can authorize. |
| Governed evolving portfolio | Keeps authorization policy under signed, auditable epoch changes while allowing later alternatives to enter a declared registry. A dependency-aware policy can exclude signatures that share a modeled failure. | Eligibility, quorums, rollback, dormant principals, compromised governance and prior clients must be tested together. An on-chain vote cannot establish independence or correct cryptographic implementation. |
| Separate recovery authority | Prepared owner-held recovery keys keep an alternative path available after loss of ordinary signing keys and support migration without changing the account ID. | Recovery must preserve the threshold and have independent custody. Recovery credentials cannot replace an entire unavailable signature family. |

For a simple `k`-of-`n` policy, an adversary controlling fewer than `k` families cannot alone authorize under signature unforgeability of the others. Operational liveness requires at least `k` eligible, available and intact families. These count arguments are conditional. The network's validator quorum and its failure domains are separate assumptions.

IETF RFC 10073 specifies fixed X.509 composite signatures, including combinations of ML-DSA with RSA-PSS and Ed25519. A fixed composite can provide a standardized external encoding for constituent signatures. Its components still inherit common failure modes, and its fixed requirement does not by itself support continuing with a surviving subset or migrating on-chain policy. [IETF RFC 10073](https://datatracker.ietf.org/doc/rfc10073/)

## Post-quantum candidates and evidence boundary

| Candidate | Motivation | Qualification outcome |
|---|---|---|
| SDitH | Random linear code syndrome decoding provides a distinct hypothesis from module lattices, stateful or stateless hashing, and factoring. | Third-round candidate. Recent design changes and proof complexity require more review and a pinned implementation. |
| MAYO and UOV variants | Multivariate systems provide a materially different hypothesis. MAYO has attractive public key sizes for the category. | Third-round candidates. The status report records parameter-specific security pressure for MAYO, including the effect of a wedge-product attack on MAYO2. Parameter changes require renewed evidence. |
| SQIsign | Supersingular isogenies and endomorphism problems give a different construction with a compact public key and signature. | Third-round candidate. Complex signing and reported partial side-channel leakage require dedicated implementation and custody assessment. |
| FAEST | AES-based proof machinery provides a substantially different construction from conventional hash-based signatures. | Third-round candidate. Commitments and underlying symmetric primitives still have shared-dependency questions. Implementation and side-channel review remain open. |
| LMS, XMSS, FN-DSA | Mature lines of work provide options for narrowly specified failure assumptions. | LMS and XMSS occupy the hash-based family and add signer-state requirements. FN-DSA is lattice-based and cannot be counted as a distinct family in the stated lattice-wide fault model. |

NIST advanced nine additional candidates to a third round. Those decisions identify candidates for further evaluation. This review found no candidate with sufficient evidence to activate as an independent post-quantum reserve on a financial network. A production candidate needs definitive parameter and encoding profiles, independent implementation and vector agreement, portability and fault testing, explicit common-mode analysis and an external review of the cryptography and migration protocol. [NIST IR 8610 §§2–3](https://csrc.nist.gov/pubs/ir/8610/final) · [NIST third-round announcement](https://csrc.nist.gov/news/2026/nist-advances-9-candidates-to-the-3rd-round-of-pqc) · [NIST SP 800-208](https://csrc.nist.gov/pubs/sp/800/208/final) · [NIST additional signatures project](https://csrc.nist.gov/projects/pqc-dig-sig)

## Backend evidence

Unit tests exercise the restricted key profile, real signatures, the wrong key and transcript, non-profile key encodings, and a valid RSA-PSS signature with a different salt length. The public interoperability fixture retains a signature produced by OpenJDK SunRsaSign. During fixture generation the independent JCA implementation also verified the OpenSSL signature, using `RSASSA-PSS` with `PSSParameterSpec("SHA-384", "MGF1", MGF1ParameterSpec.SHA384, 48, 1)`. Unit verification uses OpenSSL and has no Java build dependency. [Interoperability fixture](../tests/vectors/rsa-pss-3072-sha384-sunrsasign.json)

Eight independent keys per suite signed and verified the same 384-byte transcript on one Xeon Platinum 8573C host with OpenSSL 3.5.9. Rounded medians include CLI and temporary-file overhead. They characterize the adapter on that host. True network throughput and side-channel resistance require their own evidence.

| Suite | Public key DER bytes | Signature bytes | Generate median ms | Sign median ms | Verify median ms |
|---|---:|---:|---:|---:|---:|
| Ed25519 | 44 | 64 | 19.617 | 12.286 | 5.905 |
| ML-DSA-65 | 1,974 | 3,309 | 19.422 | 14.355 | 5.528 |
| SLH-DSA-SHA2-128f | 50 | 17,088 | 19.861 | 35.453 | 6.989 |
| RSA-PSS-3072-SHA384 | 474 | 384 | 208.534 | 15.938 | 6.268 |

[Raw timings and environment](../evidence/regenesis-reserve-benchmark.json)

## Résumé de qualification

RSA-PSS sert de réserve classique pour une expérience locale sans valeur financière. Une première transition retire la famille elliptique, puis la chaîne peut éprouver un cas distinct touchant les signatures à base de réseaux euclidiens ou de hachage. Les signatures RSA et les signatures à courbes elliptiques partagent une vulnérabilité au calcul quantique pertinent. La qualification d'une réserve postquantique indépendante pour la production demeure ouverte.
