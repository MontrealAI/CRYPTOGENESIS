# SOVEREIGN Ω · Constitutional Founder Authority

This development revision adds a native control for sovereign founding. It is a review branch. It carries no production authorization.

## Genesis enrollment

The separately authenticated financial authority uses `cryptogenesis.financial-authority.v4` for a new SOV launch. Its initial founder identity and key policy and all five allocation bindings must agree with the native `founder_authority` Genesis field. The founder attests the exact Genesis as a separate role at sealing. Both existing protected founder decisions still bind the full accepted founding package, and the founding quorum must additionally bind independent `founder-authority` evidence. Legacy financial policies remain usable for their original historical verification. New SOV startup requires the permanent native authority.

The opened asset is SOV with nine decimal places, 10¹⁸ atoms, no further issuance, and the exact five constitutional amounts. The personal allocation has its own credential and ordinary native ownership. Founder authority uses a separate credential. Four institutional allocation accounts and the fee collector enter the governed registry at Genesis. A new, unused, empty account can enter the registry only with proof of custodian consent, the governor quorum, and an explicit founder enrollment decision. Independently held balances remain in the ordinary native ownership domain.

## Certified execution

An enrolled holder publishes a `founder_decision` transaction using the exact unsigned body from the certified ledger. The transaction uses the founder domain defined by `founder_authority.message`. It binds the chain, holder, generation, nonce, expiry, action and reviewed evidence. An authorization identifies the exact execution body and its expiry height. A permit first becomes usable at the height after its certification. The execution body still needs its required governor quorum, and an institutional payment or custody change also needs the account's own authorization and any applicable proof of possession. A valid certified execution consumes its exact permit.

A veto is enforced at native execution and persists until the active founder authority withdraws it. Payment vetoes survive a change of source institution, nonce, envelope expiry, and the choice of native transfer or sponsored account provisioning for the same payee and atom amount. A withdrawal does not restore an earlier permit. Different economic effects require their own certified founder approvals. Routine personal transactions, native validation and protocol fee distribution proceed during institutional suspension. A bounded schedule can approve multiple exact payments with individual execution heights in a single certified founder decision. Suspension revokes unused authority for prospective commitments while preserving certified history.

An individual authorization may include `from_height`. The signed execution window opens at that height, with certification required in an earlier block, and ends at the signed `through_height`.

For a same-holder credential rotation, the new key policy must prove possession, preserve the threshold and exclude credentials already enrolled for other roles. Designated succession also requires the current holder's domain-separated decision, the incoming holder's proof and the separate governor quorum. The signed document commits to independently reviewed succession evidence. Certified succession carries forward vetoes and removes unspent authorizations from the prior holder. An unavailable holder can be replaced only under a contingency certified while the current holder could still act.

The holder may designate one exact contingency for same-holder credential loss or a specifically named successor. The designation commits to the replacement policy, a separate witness policy, an activation deadline and opening height, and independently reviewed authority evidence. Certification requires the current founder, rightful recipient's proof of possession, and the governor quorum. The holder can cancel the exact designation before it takes effect. While an intent is enrolled, ordinary authorities cannot reuse the reserved identity or credentials.

Activation requires the designated witness's dual-family authorization, current proof of possession of the designated replacement credentials, separate governor quorum, and an exact independently reviewed event commitment. The rule has no timing-based default. Recovery preserves vetoes and suspension, discards the predecessor's pending permits, and cannot change personal account ownership or custody. The witness and governor signatures attest the event; consensus does not itself determine death, incapacity, or the truth of a custody claim.

Independent checkpoint witnesses keep distinct credentials from the active Founder and the designated successor and recovery witness. Financial continuity verifies that separation throughout the certified history. A canceled designation remains part of the verified history.

The existing operational-successor preflight also checks a founder permit for the exact predecessor, release source, topology and manifest from the current independently witnessed ledger state. The runtime still uses the already established admitted topology and continuity path. Future governed protocol migrations need their own acceptance and runtime handoff.

## Review and operating scope

The offline founding viewer reads the genesis-enrolled holder, independent policy commitment and exact native account bindings from the verified input. The original review and signatures remain separate. Keep production keys, beneficial-owner and custody material, and the underlying evidence in their protected private systems.

The ledger admits Founder permits for signature-family retirement, governor and validator rotation and replacement, and validator payee changes. New governance decisions require explicit enrollment in the constitutional execution rules before a permit can authorize them. This increment also covers direct institutional spending and custody, prospective suspension, scheduled exact payments, account enrollment and operational-successor preflight. It refuses third-party fee sponsorship by protected institutional capital and indirect debits from protected accounts. It does not admit institutional spending via unmediated Compute entry points. Certification cannot attest beneficial ownership, institutional independence, device qualification, economics, external legal obligations or a separate system's execution. Production capital and delegated app adapters, reserve budgets, interoperability and upgrade handoff still require exact integration and independent review before definitive founding.

Run the focused checks with:

```sh
python3 -m unittest discover -s tests -p 'test_founder_authority.py' -v
python3 -m unittest discover -s tests -p 'test_sov_constitution.py' -v
```
