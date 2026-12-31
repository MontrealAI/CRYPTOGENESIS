# COMMITTEE Ω — risk-calibrated, game-theoretic sizing

**Research evidence, not admitted protocol change or financial authority.**

The Founder challenged an entire-network quorum at civilization scale and suggested approximately twenty active validators from one million. We tested this as a candidate. Full NODE verification, registry eligibility and active committee signatures are distinct. Existing native 3/4 founding design is kept.

For a committee of n with finality threshold q, two hypothetical conflicting quorums overlap by at least 2q−n seats; n−q+1 withholding seats can block a quorum. These are exposure thresholds, not necessary proof that an attack succeeds. The current native q=floor(2n/3)+1 maximizes the minimum of these thresholds for n=4…256. Asymmetric safety and liveness goals can produce other theoretical optima, but changing native quorum semantics requires separate qualification.

The finite-population hypergeometric model samples uniformly without replacement, with known hypothetical adversarial fraction and separately unavailable honest seats. Loss-of-guarantee exposure over repeated draws is conservatively union bounded, including candidate entropy grinding and adaptive additional corruption. Scenarios do not assert actual pool distribution, independent operators, bribe costs or risk tolerance. The rational adversary observes a committee and can choose not to incur corruption cost; modeled profitable opportunities depend on the relative benefit and credible incremental cost, not arbitrary stake or assumed penalties. A million machines under one operator are not a million independent authorities. The existing native seed certificate prevents a redraw after certification, but does not by itself prove unpredictability before certification.

Illustrative 1,000-year daily draws, 1e-6 combined exposure union-bound budget, no additional corruption, no honest outages, one unbiased draw per election, 1M eligible independent identities:

| Hypothetical malicious share | Smallest native-size committee | q |
|---:|---:|---:|
| 1% | 26 | 18 |
| 5% | 61 | 41 |
| 10% | 121 | 81 |
| 20% | 497 | 332 |
| 30% | 9306 | 6205 |

These are conditional optimizations, NOT proposed launch gates or fixed constitutional constraints. At 10% malicious and 2% unavailable honest identities, the optimal committee under this example criterion becomes 148 / 99; with three additional adaptive corruptions and 100 candidate seeds it is 202 / 135. Varying draw frequency changes cumulative exposure. At n=20, q=14, 10% malicious, no outages, the exact finite-population probability of a seven-seat blocking exposure is 0.23858% per draw; eight-seat conflicting-quorum exposure is 0.041556% per draw. A dual 20+20 mandatory pre-finality design reduces conditional disjoint-roster safety exposure but raises blocking exposure, and common control destroys the presumed benefit. No automatic choice of "20 forever."

Engineering constraints verified in the pinned source: actual managed native dynamic roster ceiling 13, rank-proof component limit 128, 2,097,152-byte wire limit; none is a constitutional population cap. The exact measured three-signer native certificate was 81,724 bytes. Under naive scaling, 81 signers require ~2.21 MB for native certificate alone; measured signature compression of rank proofs cannot remove this native authentication cost. A larger eligible registry and small committee are necessary but not sufficient: qualify composable, cryptographically verified proof transport, unpredictable and bias-resistant election, independent operator/fault domains, predecessor/successor handoff and native finality. Consider objectively justified adaptive committee sizes, batched finality, scoped preconfirmation versus finality and separate high-risk proof requirements; do not introduce unverified shortcuts, incentives, slashing or gates.

The model independently checked 20,494 mathematical cases including exact rational hypergeometric enumeration, recurrence, small exhaustive optimality and disjoint-roster enumeration. Source and full machine-readable output are reproducible under Python 3.12/SciPy. This is a decision instrument grounded in actual native source constraints and conditional probabilities, not a field trial. C$0, no SOV/Constitution changes.
