# Ω ASSETS

Own the means of creating tomorrow’s value. [Français](#français)

## Native record and commitments

Ω Assets v1 uses the opt-in `omega_assets: "omega-assets-v1"` setting of strict valueless native Compute v4. The ordinary blockchain can operate with Compute and Ω Assets disabled. No consensus mechanism, monetary rules or financial activation gate is added. Strict native replay uses Linux with the pinned worker and Wasmtime build.

An asset’s persistent identity is the `sovereign-omega-native-id-v1` dual commitment over its chain and contract number. Its issuer is the certified deploying account. Ownership and licence principals are persistent native account IDs. Native key rotation and recovery preserve that identity. The portable verifier resolves numerical IDs at the supplied certified root. The wallet resolves the corresponding verified account names locally.

The reviewed reference module is sealed when deployed. Its bytecode contains only the dual commitment to the description, in a custom section. Genesis-pinned rules refuse upgrades of or into this template and refuse nested rights calls. Native invocation supplies the certified block height after checking the signed third argument is zero. The template cannot accept deposits. Add an improved implementation as a new contract with the predecessor link. Existing ownership, licences and earlier evidence remain verifiable at their original roots.

The description needs `schema`, `type`, `version`, `implementation` and `rights`. Capability names, exact dependency IDs, capability requirements, provenance, scoped Job evidence, arrangements, predecessor and namespaced extensions are optional. The structural schema is in `sovereign_compute/omega-asset.schema.json`. The canonical encoder also enforces ASCII strings, integer bounds, sorted unique lists and the 16 KiB description limit. Implementations and terms can remain private. Registration does not require a market value, expected returns, or publication of proprietary documents.

The asset identity binds its record. `implementation` is SHA-384 and SHA3-384 of the exact selected artifact bytes. `rights` commits to terms supplied and evaluated outside consensus. The on-chain record provides digital permissions. Legal title, rights in other works, exclusive legal rights and revenue entitlements require their own agreements and evidence.

## Rights and operations

| Action | Authorization and effect |
| --- | --- |
| Register | Native sender deploys the deterministic module bound to an exact description. |
| Offer ownership | Current owner selects a recipient at the exact ownership revision. A zero recipient clears the proposal. |
| Acquire | Offered recipient accepts the current owner and ownership revision. Existing accepted licences survive. |
| Offer licence | Current owner specifies the recipient, exact rights mask, expiry and flags. Four bits cover operate, modify, reproduce and distribute. |
| Accept licence | Recipient confirms the exact terms against the current ownership revision. A signed pending offer from an earlier ownership revision cannot authorize acceptance. |
| Revoke licence | Current owner can revoke an exact accepted licence marked revocable. Other licences expire under their terms. |
| Authorize operation | The account holds an active operating right at execution height. An exclusive grant suppresses the owner’s operation for its duration. A monotonically increasing sequence and exact capability code are certified in the receipt. |
| Retire | Owner retires the record after the exclusive period and conservative nonexclusive ceiling. The historical state and proofs remain available. |

The licence word encodes `expires * 64 + rights + flags`, with rights 1, 2, 4, 8, exclusive operation 16 and revocability 32. The first invalid block is `expires`. Exclusive grants are for operation only and cannot begin during the conservative nonexclusive ceiling. Revoking a nonexclusive grant does not shorten that ceiling. The checked code runs what was authorized by the receipt. The reference instrument compares the committed artifact with separately installed, reviewed bytes. Retrieving a description or proving ownership never executes software.

## Six objects and the graph

| Object | Implemented boundary |
| --- | --- |
| Opportunity Ω | The existing FRONTIER public catalogue and authenticated opportunity handoff. Private opportunities can stay entirely in the existing local workspace. |
| Mission Ω | Existing signed agent plans, frozen acceptance and native Job milestones. Use a separate authority for any economic action. |
| Proof Ω | Certified native record bundles and exact Job evidence reference. `exact-settled-job` identifies certified acceptance of scoped evidence. The qualification’s meaning depends on the actual criteria, provenance, independent verification and risks. |
| Ω Asset | Sealed Wasm record, portable state proof, digital operating permissions and accepted licences. |
| Capture Ω | A voluntary scoped native Job service agreement with fixed parties, exact frozen asset/input/acceptance commitments, dispute and refund routes. The reference binds a service Job and operating receipt. It creates no implicit royalties. |
| Successor Ω | A new version carries its exact predecessor, separately scoped proof and optional required dependencies. The graph can resolve alternatives and report missing capabilities, rights, evidence and available artifacts. |

## Wallet, proofs and developer workflow

Install the exact Python wheel with the pinned `compute` dependencies. Configure the wallet using authenticated native history. In **Send → Compute applications → Ω Assets**, choose the record and action. Import the exact description to verify the contract and its rights. Accept an offered licence from the verified view. Review and sign the exact native intent separately. Download its proof for another verifier. Always obtain its chain, height, tip and root together from a trusted certified source. Verification requires the genesis whose commitment is that chain ID.

```sh
sovereign-omega-asset inspect --history native-archive --pins certified-head.json --input inspect.json
sovereign-omega-asset prepare --history native-archive --pins certified-head.json --input action.json --inbox private-inbox
sovereign-omega-asset discover --history native-archive --pins certified-head.json --input catalogue-query.json --artifacts approved-artifacts
```

`inspect`, `prove`, `verify`, `discover`, `prepare`, `commission` and `receipt` are separate operations. A prepared intent has `authority: "unsigned-only"`. An inbox is a private directory explicitly selected by the operator. The installed instrument reconciles each terminal Job record against its signed archive resolution. Use `python -m sovereign_compute.omega_instrument archive pins.json` for voluntary direct operation.

## Commissioning register

The implemented reference supports valueless opt-in registries, canonical proofs, native rights, scoped service escrow, operating receipts and capability composition. The campaign covers locally administered validators and reviewers and a public FRONTIER signal. The protected member resource and paired bridge require member enrollment, deployed issuer and exact role, consent and custody configuration. Contribution 0001 awaits its actual independent authenticated verdict.

Further software includes divisible rights, subscriptions and usage pricing, atomic paid licence settlement, broad general-purpose planning, field qualification revocation, and the complete member and enterprise experience. External legal rights and any fractionalized financial participation require separate authority and review. Independent production security and economic review, separate operators and witnesses, physical signing hardware, platform approval and explicit financial activation remain separate commissioning requirements. The valueless branch supplies no financial activation authority.

## Français

Le profil strict sans valeur peut activer la norme `omega-assets-v1`. L’identité de l’actif découle de sa chaîne et de son contrat. Son module scellé contient l’engagement de la description. Le titulaire du registre, l’émetteur et les personnes autorisées correspondent à des comptes natifs. Le renouvellement des clés préserve l’identité. Les droits numériques certifiés et les titres juridiques suivent des procédures distinctes.

Le titulaire propose un transfert ou une licence. Le destinataire accepte les conditions exactes. Une licence acceptée survit à un transfert et expire à la hauteur prévue. Les licences révocables peuvent être révoquées. Les opérations utilisent la hauteur certifiée et un numéro de séquence. Une nouvelle version conserve le lien vers son prédécesseur et sa propre qualification.

Dans **Envoyer → Applications Compute → Actifs Ω**, sélectionnez le contrat, importez la description pour vérifier l’actif, puis relisez l’opération avant une signature distincte. Téléchargez la preuve et transmettez les engagements certifiés par un canal de confiance. Le compagnon peut acheminer une proposition non signée dans la boîte locale du portefeuille. L’exploitation conserve ses propres limites, preuves et autorisations.

Le laboratoire mesure des résultats avec des unités sans valeur. Le membre réel et HARNESS doivent être autorisés et jumelés. Les opérateurs et relecteurs indépendants, les dispositifs physiques et l’autorisation financière demeurent des étapes séparées.

## Atomic commercial licences

Enable `omega_commerce: "omega-assets-commerce-v1"` in a fresh strict valueless genesis that also enables `omega-assets-v1`. Existing assets, genesis configurations and histories retain their original rules. A commercial quote is certified by the current owner for a particular buyer and sealed contract. It commits to an exact price in native base units, rights, licence expiry, last acceptable purchase block, and ownership revision. Create distinct terms for each buyer. An offer can be cancelled or replaced. A transfer makes the old owner's outstanding quotes stale and leaves accepted licences in force according to their own terms.

Choose **Quote a paid licence** in the wallet. The buyer verifies the description and current quote, then independently chooses **Buy the verified licence**. The purchase signs the exact parties, price, terms, sequence, code, chain and revision. The verifier stages the existing sealed licence acceptance and native payment together. Failed execution can consume the separately disclosed network fee under the existing Compute policy. The seller receives no licence price and the buyer gains no new right on that failure. The reference supports voluntary test-unit payment and confers no production admission.

Use `purchase-receipt` with the exact native transaction packet and the certified history at a root that still contains its receipt. Use `verify-purchase` with the exported proof and independently authenticated history pins. A successful proof binds the signed purchase to the certified accepted-licence event. A reverted proof reports zero proceeds. For old purchases, use the signed historical archive at an eligible height. These native proofs establish settlement in test units. Operating costs, legal terms and economic returns require separate records.

The original reviewer or arbiter can prepare `invalidate-qualification` using the sealed description and a dual commitment to their reason. This deliberately places the exact description in the signed transaction. Keep confidential knowledge and legal documents in off-chain artifacts. A verified invalidation blocks new paid licensing and qualified discovery. Existing operating rights remain inspectable as separate legal and digital commitments. A successor needs its own qualification.

Run `python -m qualification.omega_commerce_gate live DIRECTORY` on a local Linux test executor to exercise the reference on four mTLS validators. Use `verify` against the archived data and retain its pins separately.

### Licences payantes et invalidation

Le profil sans valeur active les achats avec `omega-assets-commerce-v1`. Le titulaire fixe un acheteur, un prix exact, les droits accordés et les échéances. Le portefeuille présente ces conditions et les frais avant la signature. Le règlement et l’acceptation de la licence réussissent ensemble. Une exécution annulée peut entraîner les frais affichés, tandis que le prix demeure chez l’acheteur.

Le relecteur ou l’arbitre attesté peut invalider la qualification en signant la description exacte et l’engagement de sa justification. La description fait partie de la transaction publique. Conservez les documents confidentiels hors chaîne. La preuve de règlement doit être comparée à une racine d’état certifiée obtenue par un canal de confiance.

## Funded service schedules

`fund-schedule` creates an unsigned native milestone proposal for an exact set of nonoverlapping service windows. The schedule names a sponsor, worker, reviewer and arbiter. It sets an exact price, total approved escrow ceiling, a frozen acceptance commitment per window and a finite number of units. A subscription schedules one charge per reviewed period. A metered schedule may schedule multiple exact units per tranche. Funding consumes only the explicit cap and signed fees. Renewal requires a fresh wallet decision. Job review, sponsor acceptance, dispute, cancellation, expiry and refunds reuse native milestone rules.

`verify-usage` checks the native operating receipts required by a metered period. The receipts must be distinct and certified, within the declared window, and issued for the enrolled operator and asset. Their commitment can be submitted as Job evidence. The native protocol does not infer off-chain service delivery from an operating receipt. The appointed reviewer must evaluate the actual delivered work against the exact terms. This adapter covers fully verified tranches and does not automatically pro-rate or charge across agreements. Independently audit any separate agreements that could cover the same service.

### Calendriers financés

`fund-schedule` prépare un mandat natif à échéances définies. Le portefeuille autorise le plafond et les frais. Un abonnement comporte une tranche vérifiée par période. Une tranche mesurée exige des reçus d’exploitation distincts, certifiés dans la période prévue, pour l’actif et l’opérateur désignés. Le relecteur doit aussi vérifier la prestation réelle. Tout renouvellement exige une nouvelle autorisation.

## Agreement-bound metering and partial settlement

A new strict valueless genesis may enable `omega_usage: "omega-assets-usage-v1"` alongside the existing sealed asset and commerce flags. Existing histories and generic Jobs keep their original rules. New commercial schedules fund native metered milestones. The payment cap, unit rate, service window, exact worker, parties and acceptance requirements are part of the signed funding transaction. The asset description used for admission is disclosed in that transaction. Keep proprietary material behind its commitment.

Every metered operation signs one funded Job, its scope, the next native operating sequence and the capability code. The sealed asset executes its existing rights check and advances the operator's sequence. In the same staged transition, the selected Job records one unit in its authenticated usage accumulator. An already used sequence cannot bill another agreement. A failed operation may consume its signed network fee. Its usage counter, rights and payment stay unchanged. Changes in ownership, qualification or licence continue to govern future operations.

When the service period closes or fills its capacity, the worker can submit the exact certified usage commitment. Native reviewer, dispute, arbiter and sponsor rules apply. Settlement pays the verified count times the rate and atomically refunds the unused escrow. A sponsor may cancel an unused period before its start. A worker may cancel an unused open period. Refunds follow expiry or a refunded prerequisite under the existing Job rules. Previously performed work can still undergo review after a later rights change. Renewal uses an explicitly authorized new funded schedule.

Use the wallet's **Metered services** panel or `fund-schedule`, `prepare-usage`, `usage-receipt` and `verify-usage-receipt` from the SDK. Receipts distinguish funded maximum, remaining escrow, actual payment and actual refund. The proof requires an independently authenticated state root. Metering records the unique native action. The appointed reviewer still verifies the real service. The native meter has no authority over unrelated invoices or independent activity outside the agreement.

Run `python -m qualification.omega_usage_gate live DIRECTORY --public-source FRONTIER_CHECKOUT` from the exact source on a local Linux test executor with the existing peer qualification dependencies. The optional catalogue comes from the pinned public FRONTIER source. Use `verify DIRECTORY` for detached replay and checkpoint verification.

### Facturation certifiée et règlement partiel

Le profil sans valeur lie chaque opération signée à un mandat financé, à sa portée exacte et au prochain numéro d’opération. Une opération déjà comptabilisée ne peut pas être facturée dans un autre mandat. Le règlement paie le nombre d’opérations acceptées au tarif signé et rembourse le solde sous séquestre. Le portefeuille présente le montant financé, le paiement, le remboursement et les frais. Le renouvellement exige une autorisation explicite. Le relecteur vérifie la prestation réelle et les droits, en plus des reçus natifs.

## Certified portfolio and exact procurement

Use `sovereign-omega-asset portfolio` with the verified history and retained pins. The input contains an account, an operator-enrolled catalogue and an optional contract cursor and contract scope. Portfolio amounts are decimal strings and cover the displayed page. Received and paid test units, refunds and escrow are separate. Net returns require off-chain operating costs and cannot be inferred from the native record. Use `portfolio-proof` to export the enrolled asset's exact authenticated state and qualification record, then verify it against independently sourced pins. The export contains committed data. Review it before sharing.

An available paid quote includes a commitment to its exact price, parties, rights, ownership revision, expiry and sequence. `prepare-purchase` checks this same commitment against the current certified quote before staging the unsigned request. SOVEREIGN Wallet supplies a separate signing review.

`sovereign-agent prepare` compiles an unordered typed task graph into a canonical, bounded mandate. The current owner policy authorizes the exact versioned statement. An enrolled agent can run authenticated reads and enrolled capability discovery with `advance`. It stops at the first economic action for wallet review. Native licence purchases and funded service schedules consume the signed funds and fee budgets, and require the owner as actor. Transaction confirmation and retry still require certified evidence. Models may prepare a graph. They receive no signing power, transaction authority or authority to establish the truth of an observed result.

### Portefeuille certifié et acquisition

Le portefeuille affiche les droits, les preuves, les mandats et les montants de la page certifiée. Les unités d'essai reçues, versées, remboursées et sous séquestre sont distinctes. Un calcul des résultats nets exige les coûts d'exploitation hors chaîne. Exportez la preuve de l'actif et vérifiez-la avec des points de confiance obtenus séparément. Relisez les données avant de partager la preuve.

La proposition d'acquisition est liée à l'offre exacte. Le portefeuille exige une autorisation distincte avant toute signature. Le compilateur de missions ordonne les étapes, vérifie le budget et s'arrête devant une décision économique. L'agent ne reçoit ni clés, ni autorité de signature.

## Resource accounting for independent review

Run `python -m qualification.compute_commissioning resource-audit --request review.json` with the exact historical archive and its independent terminal pins. It replays each certified block and reports deterministic action counts, signed fees, declared fuel, observed receipts, state size and reserved storage peaks. Reverted operations with no observed fuel value and receipts that aged out within a block remain observable limits on the totals. The resource audit supplements independent timed workload, process memory and recovery evidence. Financial Compute admission and the separate foundation launch remain separately held.

## Signed third-party procurement

A type-`service` step in `sovereign-agent prepare` takes `parameters: {quote, input}`. The quote contains the enrolled provider's signature over the network, native Job, buyer, provider, service, exact price, expiry, frozen acceptance specification and input commitment. Prepare the existing non-metered Job and fund its exact escrow separately. The wallet's **Agent mandate** form opens the prepared document, shows the exact steps and budgets, and requires a local vault decision. A configured private `--agent-store` enrolls the signed mandate directly. The exported packet can also be enrolled with `sovereign-agent enroll`. Each supplier receives only its signed step consent, exact quote and approved input. Unrelated workflow steps and the wallet keys stay local.

The supplier endpoint accepts the order from an operator-enrolled HTTPS route. Use `service_order.Supplier.fulfill` with the provider's pinned certified history, a private durable journal, an approved pure or externally idempotent operation, and the provider's separately authorized signing callback. The order ID binds the chain and funded Job. Resume an interrupted exchange with the same ID and durable supplier journal. The provider checks the current account policy and exact unexpired funded escrow before producing and signing the artifact. The buyer verifies receipt bytes and can retrieve them with `sovereign-agent delivery`. The provider's receipt supplies evidence for the existing Job review process. It confers no automatic acceptance, wallet-access or payment authority. For an unattended agent, pass only operator-enrolled routes through `--suppliers`, never model-proposed URLs. Use a fresh independently pinned history at both ends.

The member portfolio pages asset and service records against an exact state root and catalogue fingerprint. The live Job determines which existing actions can appear. A changed root invalidates a management proposal before it enters the wallet inbox. Browser and companion actions remain unsigned.

### Achats auprès d'un fournisseur

Le fournisseur signe une offre liée au mandat, aux fonds exacts, à la période de validité, au besoin et aux données autorisées. Le portefeuille présente le mandat et exige une décision explicite. Seules les données et l’autorisation du fournisseur concerné quittent le journal privé. Après une interruption, le fournisseur réutilise l’identifiant déterministe et le reçu conservé. Le reçu ne vaut ni acceptation ni règlement. Le registre et le portefeuille appliquent encore les règles du mandat d’origine.

## Financial core Compute commissioning

The optional `sovereign-native-compute-financial-v1` profile is a fresh-genesis candidate for core Compute and native Jobs. It carries no Ω Assets commerce or automated supplier authority. Existing valueless profiles cannot be attached to a financial genesis. The foundation-only deployment still accepts its previously qualified profile and may launch independently, subject to its own evidence and approval.

Pin the distinct execution reviewer policy in `compute_admission`. The strict valueless measurement history must use identical resource and fee settings apart from the profile version. Its independently signed commissioning manifest names the precise destination chain and transport topology. Bind the exact runtime, metering, isolation, determinism, performance, economics and recovery evidence to that review. Run `python -m qualification.compute_admission --genesis FILE --request FILE --release REVISION --topology SHA256 --at-unix NOW`. The command checks the reviewed source, destination and both architecture records, replays signed metering and refuses performance counts that exceed certified committed work. It emits the exact security evidence commitment for a **different** owner activation quorum. A reviewed dossier by itself starts no peer.

For an independently authorized install, supply `--compute-admission` to the existing peer startup alongside the separate owner approval, exact release, independently witnessed trust and mandatory external device signing. Reviewer keys must be disjoint from activation, operator and enrolled witness keys. Approval for a foundation-only network gives no approval for Compute. Local positive tests use disposable keys and valueless certificates. No production dossier or activation exists in this release.
