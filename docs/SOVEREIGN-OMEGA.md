# SOVEREIGN Ω · Integration release

[Français](#français)

The separate valueless revision family `sovereign-native-compute-valueless-v2` adds ordered native transaction batches, shared application state reservations, a multi-asset standard and an evidence-only workbench. Genesis commits to the runtime profile, fee policy, batch action and byte budgets, total declared fuel, and storage policy. The original foundation and Compute v1 retain their historical commitment formats and activation rules.

## Use the wallet

Choose an independently verified valueless Compute network and an account. Open **Send → Compute applications → Digital assets**. To own a new collection, choose **Deploy collection** and enter a free contract ID. Use **Define an asset** with an unused asset ID and a lifetime issuance cap. Unique items and credentials have a cap of one. Choose a verified recipient for **Issue units** or **Transfer units**. Issuers use **Revoke credential** for an issued credential. The local signing prompt shows the collection, asset, amount or cap, recipient or credential holder, fee, native chain and approved request. Sign with the vault only after reviewing those values.

**Inspect balance** reads the holder's proven balance, type, lifetime cap, live supply and historical issuance. The SDK recognizes the reference module by its complete code commitment. It does not infer execution semantics for arbitrary modules. The existing authenticated address format pins the recipient's network. Ownership of a ledger record is governed by the application and any applicable agreement.

The public example lives in `sovereign_compute/contracts/multi_asset.wat`. Build or verify it with `sovereign-compute compile`. Use `sovereign_compute.assets.prepare` to construct an unsigned owner proposal and `assets.inspect` for an authenticated view at an already verified head.

| Operation word | Action and three arguments |
| --- | --- |
| 1 | Define with asset ID, kind and cap. Kinds 1, 2 and 3 represent a transferable lot, unique item and bound credential. |
| 2 | Issue with asset ID, recipient Compute ID and quantity. |
| 3 | Transfer with asset ID, recipient Compute ID and quantity. |
| 4 | Revoke with asset ID, holder Compute ID and quantity. |
| Query 1–5 | Balance, live supply, cap, kind and lifetime issued. Balance takes an asset ID and Compute ID. |

An issuer cannot redefine an asset or exceed its issuance cap. A credential cannot be transferred or reissued after revocation. All quantities use the signed exact integer format. Issuance affects application words and cannot increase canonical native supply.

## Reproduce live qualification

```sh
python -m pip install -r sovereign_compute/benchmark-requirements.txt
python -m pip install -e '.[compute]'
python -m sovereign_compute.batch_campaign run comparison
python -m sovereign_compute.batch_campaign replay comparison
```

The frozen matched workload uses four concurrent verification Jobs and 20 signed actions per profile. Each phase runs on four local mTLS validators. Both profiles keep the same native fees and signatures. The batched profile must produce a composite block without changing payouts or balances. It exports a witness-signed version-three checkpoint and reproduces its exact state against full replay. Retain the genesis, chain, terminal root and witnesses through an authenticated independent channel when relying on the evidence.

Batches are homogeneous. Each paying principal signs the optional `batch: true` field, authorizing execution in a block with earlier actions. Wallet asset proposals continue to request individual execution at the next height. Contract installations, upgrades and ordinary transfers retain separate rules. A valid certified order is evaluated sequentially. A reverted contract invocation follows the existing fee-and-nonce rule. An invalid constituent rejects the whole proposal. If individually admissible queue entries conflict, the proposer falls back to a deterministic shorter prefix or a single action.

Version-three snapshots pool the predecessor's application page and reserved-byte envelope. The permissible mix of contracts, Jobs and grants depends on the signed page and byte limits. Each creation reserves space for its record type's maximum size. Subsequent evidence, refunds and settlement updates consume space already reserved. Receipts retain their independent bounded window. This run establishes fixture capacity. A launch profile requires representative long-running demand, state growth and churn data, operator costs, and independent security review.

`asset-engine-plan.json` freezes the local multi-asset comparison. Compile the independent Solidity control with the pinned `solc` node package in a trusted build directory.

```sh
node sovereign_compute/comparators/build-evm.mjs /path/to/node_modules/solc multi-asset.hex
python -m sovereign_compute.asset_comparison multi-asset.hex asset-comparison.json
```

## Work through the native economy

A local companion can call `sovereign-economy` or import `sovereign_compute.workflow.Workbench`. Enroll using the trusted registry pin, signed FRONTIER evidence, an independently sourced catalogue or authorized member artifact, frozen Jobs docket pins, and explicit parties, escrow terms and deadline. Read current phase or prepare one named principal's next transaction from verified native history. The workbench returns an unsigned wallet handoff. User authorization, custody and submission stay in the wallet. The workbench bears no token, consensus, signing or membership authority.

Review and dispute use explicit decisions. The worker proposal verifies the frozen AGI Jobs docket. Sponsor acceptance requires the certified evidence and authorized recorded verdict. Retention verifies the exact settled escrow and stores capability references locally. Existing dependencies and signed invalidation determine current eligibility. References commit to evidence and own storage. They confer no spending permission or licence. A real protected member run still requires the deployed authenticated member resource, an authorized member and the paired companion. Public handoff and native accounting remain available independently.

## Français

Le profil de recherche v2 conserve les anciennes histoires certifiées. La genèse fixe les frais, la taille des lots d’opérations et les réservations d’espace. Chaque compte signe son consentement à une exécution ordonnée. Les demandes préparées par le portefeuille pour les actifs restent individuelles.

Dans **Envoyer → Applications Compute → Actifs numériques**, choisissez **Déployer une collection** ou saisissez l’identifiant d’une collection vérifiée. Pour créer un actif, indiquez son identifiant, son type et son plafond d’émission. Pour émettre ou transférer des unités, confirmez le compte destinataire. Pour un justificatif, seul l’émetteur peut le révoquer. **Consulter le solde** affiche le solde vérifié, le plafond, les unités émises et les unités en circulation.

Vérifiez l’opération, le réseau, le montant exact et ses frais avant d’ouvrir le coffre de signature. Un dossier du compagnon contient une proposition non signée. Le portefeuille conserve les clés et exige une autorisation explicite. Les résultats cryptographiques, les avis indépendants et l’autorisation financière relèvent de procédures distinctes.
