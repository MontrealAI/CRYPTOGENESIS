# SOVEREIGN Ω · Constitutional Founder Authority

The published GENESIS ∞ software includes the native controls described here. Constitutional adoption, financial activation, commissioning and public opening each have separate approval and evidence. [Public network record](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis)

## Genesis enrollment

The separately authenticated financial authority uses `cryptogenesis.financial-authority.v5` for a new SOV launch. Its initial Founder identity, key policy and five allocation bindings must agree with the chartered native `founder_authority` Genesis field. The Founder attests to the exact Genesis as a distinct sealing role. The owner of the personal allocation attests under that account's separate custody policy. The v5 founding statement contains separate `founder-authority`, `reserve-mandates` and `founder-continuity` review commitments. The Founder signs continuity adoption, constitutional adoption and financial activation under their respective domains. Historical verification uses its original enrolled financial policies.

The opened asset is SOV with nine decimal places, 10¹⁸ atoms, no further issuance, and the exact five constitutional amounts. The personal allocation has its own credential and ordinary native ownership. Founder authority uses a separate credential. Four institutional allocation accounts and the fee collector enter the governed registry at Genesis. A new, unused, empty account can enter the registry only with proof of custodian consent, the governor quorum, and an explicit founder enrollment decision. Independently held balances remain in the ordinary native ownership domain.

## Certified execution

An enrolled holder publishes a `founder_decision` transaction using the exact unsigned body from the certified ledger. The transaction uses the founder domain defined by `founder_authority.message`. It binds the chain, holder, generation, nonce, expiry, action and reviewed evidence. An authorization identifies the exact execution body and its expiry height. A permit first becomes usable at the height after its certification. The execution body still needs its required governor quorum, and an institutional payment or custody change also needs the account's own authorization and any applicable proof of possession. A valid certified execution consumes its exact permit.

A veto is enforced at native execution and persists until the active founder authority withdraws it. In version one, payment vetoes bind the same payee and atom amount across native transfers, sponsored account provisioning and changes of institutional source, nonce or expiry. In version two, a payment veto covers every discretionary institutional payment to that recipient, including partial payments and payments from another reserve. A bounded schedule can approve multiple exact payments outside the reserve mandates with individual execution heights in a single certified founder decision. Suspension clears unused exact permits and pauses reserve mandates. Routine personal transactions, native validation and protocol fee distribution proceed during suspension.

An individual authorization may include `from_height`. The signed execution window opens at that height, with certification required in an earlier block, and ends at the signed `through_height`.

## Constitutional reserve mandates

Genesis profile `sovereign.founder-authority.v2` binds `reserve_mandates` for the Frontier, Network Security and Ecosystem reserves and the Treasury. Each mandate states a commitment to its reviewed purpose, approved native recipients, opening and closing block heights, and per-payment and cumulative ceilings in atoms. A held reserve has zero ceilings and an empty recipient list. Consensus verifies the native restrictions. Independent reviewers authenticate the underlying purpose, beneficiaries, custody and actual budget.

The native ledger's unsigned transfer builder includes the current `reserve_mandate` commitment when the source is a constitutional reserve. Each transfer needs the reserve custodian's signature and the current governor quorum. The same ledger transition debits the reserve and charges the signed amount plus fee against both ceilings. An active standing mandate supplies the Founder authorization for a payment within its scope. The mandate applies to direct transfers to existing accounts.

To revoke a mandate, certify a `revoke_reserve_mandate` Founder decision naming its reserve `role` and the current mandate commitment as `predecessor`. To replace a mandate, use `set_reserve_mandate` with those fields, the exact `expected_spent_atoms` and new `terms`. A replacement retires the previous mandate and its future payments with that commitment. The new window opens after certification. Certified history retains each mandate and its debits across succession and credential changes.

### Mandats constitutionnels des réserves

Le profil de genèse oblige à inscrire un mandat pour chacune des quatre réserves institutionnelles. Il fixe l’empreinte de l’objet examiné, les comptes bénéficiaires, la période d’exécution et les plafonds par paiement et par mandat en unités atomiques. Le registre exige la signature du dépositaire et le quorum des gouverneurs. Il décompte le montant et les frais du plafond. Le fondateur peut révoquer le mandat en vigueur ou certifier un mandat de remplacement qui prend effet après le bloc de certification. L’interface hors ligne présente les mandats inscrits et leurs empreintes.

For a same-holder credential rotation, the new key policy must prove possession, preserve the threshold and exclude credentials already enrolled for other roles. Designated succession also requires the current holder's domain-separated decision, the incoming holder's proof and the separate governor quorum. The signed document commits to independently reviewed succession evidence. Certified succession carries forward vetoes and removes unspent authorizations from the prior holder. An unavailable holder can be replaced only under a contingency certified while the current holder could still act.

The holder may designate one exact contingency for same-holder credential loss or a specifically named successor. The designation commits to the replacement policy, a separate witness policy, an activation deadline and opening height, and independently reviewed authority evidence. Certification requires the current founder, rightful recipient's proof of possession, and the governor quorum. The holder can cancel the exact designation before it takes effect. While an intent is enrolled, ordinary authorities cannot reuse the reserved identity or credentials.

Activation requires the designated witness's dual-family authorization, current proof of possession of the designated replacement credentials, separate governor quorum, and an exact independently reviewed event commitment. The rule has no timing-based default. Recovery preserves vetoes and suspension, discards the predecessor's pending permits, and cannot change personal account ownership or custody. The witness and governor signatures attest the event; consensus does not itself determine death, incapacity, or the truth of a custody claim.

Independent checkpoint witnesses keep distinct credentials from the active Founder and the designated successor and recovery witness. Financial continuity verifies that separation throughout the certified history. A canceled designation remains part of the verified history.

In the constitutional reserve profile, the Founder and current governor quorum can certify an operational successor from an independently witnessed parent. The native decision consumes the exact certified permit for that predecessor, release source, topology and manifest. The certified deployment survives succession and recovery alongside the existing vested rights and monetary terms. The incumbent peer stops signing at the cutover. Continuing operators verify the witnessed deployment against the same durable chain before reopening transport. [Operational successor procedure](SOVEREIGN-CONTINUITY.md#verify-a-governed-successor)

## Review and operating scope

The offline founding viewer reads the genesis-enrolled holder, independent policy commitment and exact native account bindings from the verified input. The original review and signatures remain separate. Keep production keys, beneficial-owner and custody material, and the underlying evidence in their protected private systems.

The ledger admits Founder permits for signature-family retirement, governor and validator rotation and replacement, and validator payee changes. New governance decisions require explicit enrollment in the constitutional execution rules before a permit can authorize them. This increment covers direct institutional spending and custody, prospective suspension, scheduled exact payments, account enrollment and native deployment handoff for the constitutional reserve profile. It refuses third-party fee sponsorship and indirect debits from protected accounts. Independent acceptance still covers physical custody, actual reserve budgets, institutional capital and delegated application adapters, interoperability and the operator deployment procedure.

Run the focused checks with:

```sh
python3 -m unittest discover -s tests -p 'test_founder_authority.py' -v
python3 -m unittest discover -s tests -p 'test_sov_constitution.py' -v
```
