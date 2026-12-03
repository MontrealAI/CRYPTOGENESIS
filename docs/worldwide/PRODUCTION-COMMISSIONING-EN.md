# Production commissioning and security

<a id="security"></a>

## Threat model and cryptographic evolution

Use [the security and incident guide](SECURITY-AND-THREAT-MODEL-EN.md#threat-model) to assign custody, understand shared failure domains and agree when a signer may resume. Use [the cryptographic evolution guide](CRYPTOGRAPHIC-EVOLUTION-EN.md#crypto-evolution) before rotating, migrating or retiring a key or cryptographic family.

For the recorded 3-of-4 and 5-of-7 profiles, safety assumes respectively at most one or two Byzantine validators, honest verification of certified parents and durable, non-equivocating voting state. Reachability, proposer changes, availability of each required witness, fresh independent pins, runtime behavior and correlated provider/custody failures have separate assumptions. Test the exact protocol version in use. The optional rotating-proposer direct-quorum profile can stall when its scheduled proposer disappears. [Threat model and scope](../../SECURITY.md) · [Consensus scope](../EVOLUTION-CONSENSUS.md)

For a cryptographic transition, inventory affected signatures, wallets, consensus, witnesses, archives and shared providers. Require ownership and governance authority under the existing policy, verify replacement-key possession, set a certified activation point, rehearse retirement against open obligations and custody state, and renew historical commitments. Record the prospective recovery path and independent acceptance before promotion. Research candidates and provider tests have their own qualification. [Governed evolution](../UNIVERSAL-EVOLUTION.md) · [Qualified profile](../SOVEREIGN-PQ-ONLY-LAUNCH.md)

<a id="financial"></a>

## Authorize a financial production profile

**Financial NO-GO.** The commissioning package must bind source, environment, topology, genesis, monetary controls, signed manifest, providers and device identities to the exact financial profile. Named external operators, witnesses, custody owners, and cryptography, runtime, security, financial, legal and recovery reviewers sign and authenticate their decisions. The monetary authority reconciles supply, fees and every escrow or liability under the confidential approved constitution. Obtain the owner’s separate authenticated activation decision before exposing funds. Base money, Compute, and Assets/Frontier Capture commerce each require their own disposition. A reviewer’s software-replay signature conveys no spending authority. [Release gates](../SOVEREIGN-GATES.md) · [External commissioning requirements](../SOVEREIGN-EXTERNAL-REVIEW.md)
