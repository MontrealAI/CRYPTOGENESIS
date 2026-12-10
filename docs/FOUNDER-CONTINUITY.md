# SOVEREIGN DYNASTY ∞ · Continuity qualification

The [proposed constitutional amendment](dynasty-charter.md) is for the Founder and counsel to review. The candidate binds its exact charter bytes to a new native Founder Authority profile and a distinct pre-Genesis decision.

## Native transition rules

Version three of Founder Authority includes the dual-hash charter commitment. Each continuity transaction signs the chain, holder, generation, nonce, expiry, certified parent and exact decision. Every chartered Founder decision is certified on its own. Recipient and witness each prove possession at enrollment. Governance contributes its usual quorum for enrollment, activation and adjudication. Separate keys are a protocol property. Administrative independence requires external evidence.

| Condition | Transition | Evidence and effect |
| --- | --- | --- |
| Active or ordinarily unreachable | Continue authorized operations | Exact payment and reserve controls apply. Silence has no transition. |
| Active | Enroll, replace or revoke a designation | Incumbent approval. Enrollment or replacement also requires recipient and witness acceptance and a governor quorum. |
| Credential loss or compromise | Rekey the same holder | Event witness, recipient possession, governor quorum and exact evidence. Install a new policy version and authority generation. |
| Temporary incapacity | Activate bounded stewardship | Event witness, steward possession, governor quorum and exact evidence. The office remains with its holder. |
| Stewardship | Certify an exact payment permit | Pre-enrolled intent, a valid steward credential and unspent scope. Execution requires separate account custody and governor quorum after certification. |
| Expired stewardship | Continue within standing authority | Steward spending power ends. A current stewardship witness or a separately enrolled post-window witness can participate in restoration. |
| Capacity restored | Restore the incumbent | Exact active case, recovery evidence, eligible witness, incumbent proof and governor quorum. Remove unused stewardship permits. |
| Retirement | Install a designated successor | Signed incumbent decision, recipient possession, eligible designation, governor quorum and retirement evidence. |
| Permanent incapacity or death | Install a designated successor | Event witness, recipient possession, governor quorum and exact evidence. An alternate requires signed displacement evidence for each higher designation, including expired credentials. |
| Disputed | Hold or resolve the contested case | Enrolled witness, governor quorum and exact case evidence. Succession requires a subsequent transition. |
| Qualified path unavailable | Retain the current holder and any certified hold | Continue within authorized mandates and existing consensus safety rules. |
| New holder | Begin a new generation | Fence former credentials and unused permits. Preserve vetoes, suspension, spending records and personal accounts. The new holder can establish further designations. |

Standby reserve mandates and previously certified payments retain their limits and veto conditions. A disputed case holds new discretionary approvals and stewarded permits. While the holder is active, enroll independent witnesses for events that could remain open past an activation window. The holder can include a `post_window_witness_policy` in a designation, with distinct credentials and possession proof by the independent witness at enrollment. This policy may sign a resolution of an exact held case for the same event or restore a proven incumbent under a temporary-incapacity case. Its validity survives the designation's activation window while it remains enrolled and its credentials remain admissible. A hold must name the event when a designation with this policy covers several events. The route requires a fresh certified predecessor, current authority generation, exact case, independent evidence and governor quorum. Activation, new holds and spending retain their original credential and height requirements. When every lawful route is unavailable, retain the current holder, certified holds and authorized standing obligations.

Once a designation is enrolled natively, its pseudonymous role IDs, policies and event classes enter certified history. Retain actual names and original records in protected custody. Run `python -m qualification.founder_continuity_model` to check the bounded lifecycle across a designation window and three generations. The native tests certify and replay a hold at the last eligible height, resolution after all activation witnesses expire and incumbent restoration after the stewardship window. Independent conformance assessment and production enrollment require their own evidence.

## Pre-Genesis review and signing

1. Counsel identifies the legal entities, governing instruments, scope of preparatory authority, qualifying events, evidence and dispute process. The Founder adopts the exact instrument through the protected process.
2. Retain `dynasty-charter.md` in the founding package. Set `continuity_charter` in the v3 native profile to its exact `financial_gate.document_commitment`. Enroll the v5 financial authority profile. Changing the holder or charter changes the prospective chain commitment.
3. Retain `pre-genesis-continuity.json` with schema `sovereign.pre-genesis-continuity.v1`, enrolled `holder`, `disposition`, and dual-hash commitments `legal_authority`, `designation`, `independent_retention` and `disposition_evidence`. Retain the underlying records independently.
4. Obtain a signed founding quorum review. Use `financial_gate.package_commitments(directory, continuity=True)` for the signed package commitments and include the `founder-continuity` external acceptance commitment. A disposition of `preparation-only`, `reauthorization-required` or `held` withholds signing requests and bars activation. `holder-cleared` proceeds to the separate protected decisions.
5. Open the [offline Genesis Control](FOUNDING-QUALIFICATION.md#genesis-control-%CF%89-offline-review). DYNASTY CONTROL Ω shows the disposition and exact charter in English and French. Verify a distinct continuity request using `--verify-signing-request` with `--decision continuity_adoption` in the protected signing environment. The accompanying assurance view exposes the review and charter commitments and a limited status.
6. Operators independently obtain the current quorum review commitment and pass it as `--pre-genesis-continuity-pin` for first SOV startup. Reconfirm the disposition immediately before execution. The preflight verifies all three protected Founder signatures, reviewer quorum, exact package and expiry. A superseding hold requires withholding the current pin and signer operation pending resolution.

## Production acceptance evidence

| Responsibility | Evidence |
| --- | --- |
| Constitutional adoption | Exact charter, protected consent, independent legal review and verified correspondence to native rules |
| Event adjudication | Enrolled role holders, conflict and recusal procedure, qualified event evidence and independent retention |
| Personal continuity | Separate asset inventory, lawful estate and custody arrangements, and verified recovery |
| Corporate continuity | Governing documents, beneficial ownership, voting rights, board and executive succession, and applicable corporate, tax and estate review |
| Operational continuity | Current standing mandates, actual witnessed progression, tested backup, restoration and exclusive custody |
| Production software | Exact source and tree, hosted qualification, independent technical and custody acceptance, protected publication and public readback |

For Québec legal review, a protection mandate takes effect after homologation. Have a qualified Québec notary and applicable counsel reconcile the instruments, personal custody and entities with governing law. [Gouvernement du Québec](https://www.quebec.ca/en/justice-and-civil-status/legal-protection/protection-mandate/having-protection-mandate-homologated) · [Civil Code of Québec](https://www.legisquebec.gouv.qc.ca/en/document/cs/CCQ-1991)

Review cryptographic lifecycle controls under NIST SP 800-57 Part 1, business continuity and risk controls under ISO 22301 and ISO 31000, and board oversight and executive succession under the G20/OECD Principles of Corporate Governance. [NIST](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) · [ISO 22301](https://www.iso.org/standard/75106.html) · [ISO 31000](https://www.iso.org/standard/31000) · [OECD](https://doi.org/10.1787/ed750b30-en)
