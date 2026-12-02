# SOVEREIGN COMPUTE Ω

[Français](#français)

The native Compute profile runs on the sustained dual-post-quantum network. Validators execute each Compute action before voting and commit application state alongside balances. Enable `sovereign-native-compute-valueless-v1` in a new valueless genesis with native fees. Historical profiles retain their original state format and transaction rules. Financial genesis rejects this execution profile.

## Run and inspect

Use Python 3.12 or later and the OpenSSL and libsodium versions documented for the native foundation. Install the pinned Wasmtime 51.0.0 dependency. A financial operator should continue to use the foundation's reviewed installation path.

```sh
python -m pip install -r sovereign_compute/requirements.txt
python -m pip install -e '.[compute]'
python -m unittest tests.test_native_compute -v
sovereign-compute compile sovereign_compute/contracts/collection.wat collection-build.json
python -m sovereign_compute.native_campaign run ./native-evidence
python -m sovereign_compute.native_campaign replay ./native-evidence --pins ./retained-pins.json
```

For recovery, obtain the expected report pins through the trusted reviewer channel before downloading the archive. The report supplies the chain, terminal block, application state root, terminal Job record and witness policy pin. Keep the genesis, seals, witness policy and signed checkpoint. The replay verifies each certificate and compares full history against a checkpoint followed by its certified suffix. A signed checkpoint adds a witness trust requirement.

The CLI `inspect` returns records from verified local seals. `proof` exports one authenticated page with its position and manifest. Pass the certified state root and expected section and record ID to `native_sdk.verify_record_proof`. The chain stores the last 32 execution receipts in state. Keep full seals to replay older receipts.

## Work with the wallet

Connect to an independently pinned valueless Compute network. Select your native account. In **Send**, **Compute applications** opens the proposal reviewer and application explorer. Import a JSON proposal made with `sovereign-compute propose` or `native_sdk.proposal`. Review the named action, account, fee, module commitment, operation arguments, pinned dependencies and any native deposit. The app simulates the request locally before displaying it. A proposal authorizes nothing until the owner approves an exact request and signs with both required families.

Wallet-generated proposals expire at the next height. If another action certifies first, synchronize and review a fresh request. Receive status from your locally verified state or an authenticated proof. The explorer looks up contract IDs, Job IDs, grants and recent transaction receipt IDs. With generic Wasm the module determines the meaning of operation words. Review the module and known protocol before approving deposits.

## Execution and accounting

| Area | Valueless profile rules |
| --- | --- |
| Encoding | Canonical bounded ASCII JSON. Numbers in transactions and the host ABI are exact signed 63-bit magnitude. Wasm uses core v1 binaries and native engine arithmetic with canonical NaNs and no SIMD or threads. |
| Installation | Numeric contract IDs, one owner, exact module digest. Upgrades require the owner, previous code and epoch. An optional migration runs atomically on existing words and the contract vault. |
| Calls | Use exact code and epoch and pin up to eight nested dependencies. Calls forward remaining fuel and use the calling contract identity. Every call frame can access only its own persistent words and vault. Query effects are forbidden. |
| Host | `read`, `write`, `emit`, `call`, `owner`, `account`, `pay`. Four Wasm memory pages, 256 table entries, eight frames, 48 emitted events, 2,048 storage words per contract, 24 KiB module and 250,000 fuel per invocation. Every host call costs 16 fuel in addition to instructions. |
| Native value | The envelope can fund its target vault. The vault may credit registered accounts via `pay` under its program. Ordinary accounts, vaults, escrow and existing fee distributions sum to the genesis supply. Trap or negative return discards application effects, including deposits. |
| Fees | A valid action debits the existing native fee path. The signed amount is the base fee plus the declared fuel limit times the genesis fuel price. The charged amount includes a bounded revert. Invalid authorization or malformed admission does not produce a certified action. One Compute action per block. The ordinary transfer batch policy applies to native transfers. |
| State | Version two partitions contract, Job, grant and receipt records into independently checked pages. The genesis profile permits 48 contracts, 256 Jobs and 256 grants. Closed Job IDs and revoked grants remain reserved. |

The fungible and collection modules ship as reproducible reference WAT. Collection operations cover ownership transfer and revocable non-transferable credentials. Token issuance changes only application storage. A holder's ledger record carries only the rights the application and applicable agreement establish.

## Grants and escrow

An owner can grant a separately keyed account one exact contract version, call and argument set, with pinned dependencies, per-call and total deposit ceilings, and a height deadline. The agent signs with its own keys and pays its own fee. Revocation and owner key rotation invalidate the reusable authority. The code under review receives the agent's identity. There is no delegation of custody.

A Job freezes the acceptance commitment, participants, escrow and deadline. The worker commits evidence. The reviewer signs the evidence and verdict before the deadline. The worker or sponsor can raise one challenge and a separate designated arbiter can issue a fresh verdict. The sponsor must accept the exact approved review. The worker or sponsor can then settle once. The worker can cancel before submission. After expiry an unresolved escrow can be refunded to the sponsor. Accepted escrow remains payable. Applications must establish reviewer administrative independence separately.

The versioned FRONTIER adapter consumes an authenticated opportunity brief and frozen AGI Jobs docket pins. It returns unsigned proposals and can retain an evidence-only reference after verifying the docket and a matching native settlement. The adapter exposes no signing operation and does not enroll or impersonate protected members. The protected member resource at FRONTIER PR #646 supplies an authenticated member brief. End-to-end operation requires the approved HTTPS issuer, member session, configured membership verifier and a paired HARNESS agent. The public catalogue handoff uses its existing independent qualification.

## Qualification boundary

The colocalized mTLS campaign uses distinct PQ principals. Independent assurance still requires externally administered validators and reviewers, independent production security review of the VM and host environment and fresh wallet/device qualification. Contribution 0001 keeps its pending external review. The comparison measures the reference asset workloads against fixed direct rules. No universal workload, production throughput or profitable successor performance is established by the campaign.

## Français

Ce profil de recherche s’active dans une nouvelle genèse native à double signature post-quantique avec frais natifs. Les validateurs exécutent les actions avant le vote. Les soldes, les états des contrats et les fonds sous séquestre sont inclus dans l’engagement certifié.

1. Installez les dépendances et lancez les commandes de la section **Run and inspect**. Conservez les engagements attendus par un canal indépendant avant de vérifier un dossier téléchargé.
2. Dans le portefeuille, choisissez le réseau de recherche vérifié et votre compte. Dans **Envoyer**, ouvrez **Applications Compute**, puis importez la proposition. Relisez les frais exacts, les arguments, le contrat, les versions des dépendances et le montant du dépôt. Les signatures des deux familles sont requises. La demande préparée par le portefeuille expire à la hauteur suivante.
3. Pour vérifier une fiche, choisissez le type et saisissez l’identifiant du contrat, du mandat, de l’autorisation ou du reçu récent. Le portefeuille ne présente que les données de l’état certifié local.
4. Confiez à un agent son propre compte. Autorisez seulement un appel précis, ses arguments, ses dépendances, le budget et la date d’expiration en hauteur de bloc. Vous pouvez révoquer l’autorisation. L’agent paie lui-même ses frais.
5. Pour commander un mandat, fixez les critères, le travailleur, l’examinateur, l’arbitre, le prix et l’échéance. Confirmez l’avis signé avant d’autoriser le règlement. En cas de contestation, l’arbitre réexamine les éléments. Les fonds des mandats non acceptés sont remboursables après l’échéance.

Le profil demeure réservé aux unités sans valeur. L’intégration du parcours membre FRONTIER exige une session membre autorisée et un compagnon HARNESS jumelé. La qualification financière exige une vérification externe et l’autorisation explicite des responsables.

### Sponsored execution / Exécution parrainée

A strict valueless Compute configuration may enable `"fee_sponsorship": "cosigned-compute-fee-v1"`. Create a handoff with `native_sdk.proposal(chain, actor, action, inputs, fee_sponsor=payer)`. Import it in the wallet, review the simulated operation, the application principal and the native fee payer, and collect `authorize` and `sponsor` fragments. The same signed envelope can be retried. Every certified action consumes both account nonces and the exact native fee, including a certified Wasm revert. Invalid envelopes leave both accounts unchanged. Fee sponsorship conveys no authority to debit the payer for contract deposits, application prices or Job escrow. Financial profiles require separate admission of any future extension. Reproduce the two-block campaign with `python -m qualification.compute_fee_sponsorship --output runs/sponsored-compute`.

La configuration de test stricte accepte `"fee_sponsorship": "cosigned-compute-fee-v1"`. Le développeur indique `fee_sponsor=payer` lors de la création de la proposition. Après la simulation dans le portefeuille, l’auteur signe avec le rôle `authorize` et le payeur avec le rôle `sponsor`. Le payeur assume uniquement les frais natifs exacts. Une exécution Wasm certifiée peut être annulée tout en consommant ces frais. Un prix, un dépôt ou un séquestre reste à la charge du participant prévu par le contrat. Chaque signature est liée à la chaîne, aux deux compteurs, à la date d’expiration en blocs et à l’opération complète.
