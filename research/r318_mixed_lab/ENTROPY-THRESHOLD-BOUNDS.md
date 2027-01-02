# ENTROPY Ω — sizing fault tolerance without unnecessary seats

This is an exact combinatorial sizing study, **conditional on a correctly implemented, authenticated publicly verifiable secret sharing scheme and a common dealer set frozen by the predecessor before any opening**. It is not a PVSS implementation, asynchronous agreement theorem or security proof for the existing hash-bound fixture.

Let n be independent holders, f the maximum static Byzantine holders, o additional simultaneously unavailable honest holders, t the number of valid shares needed to recover one committed opening, and q the minimum number of qualified independent dealers in the frozen set.

* t > f prevents a coalition of at most f holders reconstructing a contribution before the opening phase.
* t ≤ n−f−o ensures recoverability from honest available holders.
* q > f ensures at least one honest contributor in the frozen dealer set.
* q ≤ n−f−o permits forming the set despite those outages.

Thus the smallest conditional holder count for given f and o is **2f+o+1**, with minimum threshold and dealer count f+1. This is not the validator consensus quorum. Existing predecessor consensus must fix a single certified dealer set, enforce identical scope, and prevent known-output redraws. A source may impose additional constraints, e.g. asynchronous agreement, adaptive corruption, multi-session composition, participant availability and independent fault domains. Do not count machines sharing custody as independent.

The executable study exhaustively matched 17,589 small configurations, 15,587 infeasible, and confirmed minimal counts for 231 (f,o) pairs. Examples: 3 holders support one Byzantine and no additional honest outage; 4 support one Byzantine plus one additional honest outage; 5 support two Byzantine and no further outage. The prior local 2-of-3 fixture does not establish the assumed VSS and therefore cannot claim these guarantees.

## Candidate research routes (not implemented)

- Pham Nhat Minh et al., [Publicly Verifiable Secret Sharing: Generic Constructions and Lattice-Based Instantiations in the Standard Model](https://arxiv.org/abs/2504.14381v3), LWE-based PVSS candidate, published in Computer Standards & Interfaces (2026). Examine exact parameter selection, available code, license, correctness and independent cryptographic review before adoption.
- Pham Nhat Minh and Khuong Nguyen-An, [Post-Quantum Secure Decentralized Random Number Generation Protocol](https://arxiv.org/html/2505.07536v1) (2025), two-round construction under static corruption below half, synchronous broadcast and trusted common reference string; estimated quadratic communication and higher computational costs. These assumptions cannot silently transfer to asynchronous SOVEREIGN Ω. Independently assess setup and benchmark an actual implementation.

Priority: preserve current certified entropy commitment and payment continuity; qualify a dealer-consistency proof and a common pre-opening qualified set with honest-source unpredictability. Measure actual encoded bytes, compute and completion under malicious withholding before proposing any production rule. No invented threshold or mandatory committee size. No production activation, financial effects or substantive constitutional changes. All 163 operations HOLD. C$0.
