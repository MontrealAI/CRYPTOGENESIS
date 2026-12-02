# Ω ASSETS commerce commissioning

The foundation, financial core Compute and financial Ω ASSETS commerce each have their own admission decision. The latter uses `sovereign-native-compute-financial-commerce-v1` with the existing strict isolated worker, sealed assets, atomic licensing and metered Job escrow. Keep production peers stopped until their external approvals, external signer and commissioning materials are in place. No provider integration may obtain wallet or validator secrets.

## Build the dossiers while activation is held

1. Prepare the proposed genesis through the existing genesis ceremony. Use `financial_authority` for owner activation, `compute_admission` for the core execution review policy and `commerce_admission` for the application policy. Record the independently obtained chain ID, release SHA and transport topology digest. Keep the exact monetary allocation material private.
2. Record the core workload on the existing strict valueless profile with its unchanged execution-only policy. For the commerce review, run a separate strict valueless history with the same fee, batch, storage and Ω Asset configuration as the proposed commerce destination. Freeze accounts, finality and process limits, minimum block count and the rates for licence purchases, funding, usage, disputes, reviews, refunds and settlements. Certify those workloads on Linux x86-64 and Arm64. Review rights, including transfer and revocation, atomic conservation, dispute and recovery procedures.
3. At the independent review workstation, prepare a request with `history`, `pins`, `manifest` and `release`. Run `python -m qualification.compute_commissioning resource-audit --commerce --request request.json` and retain its bytes as `metering`. Derive the application deployment commitment with `python -m qualification.compute_commissioning commitment --commerce --request request.json`. Fit the measured data to the existing mixed-workload result schema with the commerce operation names. A signed claim must agree with the certified application activity and exact replay pins.
4. Enroll disjoint dual-PQ application reviewers for application security, rights, settlement and operations. The core reviewers, app reviewers, operators, checkpoint and transport controllers and owner activation quorum must use independently held roles. The review dossier uses scope `commerce` with `rights`, `conservation`, `disputes`, `metering`, `performance` and `recovery` evidence. App and core requests each contain the history, pins, manifest, reviewer policy, dossier and evidence paths.
5. Run `python -m qualification.commerce_admission --genesis genesis.json --compute core.json --commerce commerce.json --release <SHA> --topology <SHA256> --at-unix <UNIX_SECONDS>`. Its two digests fill the `security` and `commerce` commitments of a future owner activation statement. The verifier cannot issue that statement. Live peer startup consumes both `--compute-admission` and `--commerce-admission` after actual authorization and requires the existing custody controls.

## Productive operations

- Run `sovereign-agent draft` against independently pinned history with a private planning catalogue and the enrolled owner's journal. The catalogue contains exact actions and limits. An optional local planner selects and combines actions by ID. The wallet receives an unsigned draft and the owner explicitly reviews and signs the mandate. A plan cannot select an unapproved action, replace its economic parameters or give itself new authority.
- Start `sovereign-supplier --check-config` with its independently administered read-only history and pins, its private store, its scoped delivery signer and the routes for enrolled services. An upstream route specifies an exact HTTPS endpoint, trusted CA and client certificate and key. The service calls that provider using the full native order in the canonical request and the stable idempotency identity in the header. The provider's response must include the schema, same order, exact request commitment and output. For effects outside the local journal, the provider must durably deduplicate the complete request under that identity before repeating any work. Reject interrupted or conflicting custody and test signed evidence, expiry, refund, denial and exact recovery before operating.
- The optional wallet Ledger path opens an explicitly selected local HID device. Install the operator-reviewed Python HID provider, select its exact path with `--ledger-hid-path` and check the device app's declared capabilities and both native signing transcripts. Independently witness displayed transaction details, button refusal, interruption, key continuity and replay rejection on each supported device. Signature fragments still require the native dual-family policy. Hardware, reviewed firmware and distribution approval are required for physical qualification.
- Local mission revocation stops further dispatch from that journal. Already authorized supplier requests may already be in flight. Commission with expiry and use the applicable native cancellation, review, dispute or refund path for outstanding escrow. The mission runner recovers the eligible signed wallet intent from the certified archive. Owner, worker, beneficiary and reviewers still act in their own roles.

## Mise en service

Préparez séparément les preuves du noyau Compute et celles de la couche commerciale. Les réviseurs et les autorités d’activation utilisent des clés distinctes sous leur propre administration. Les deux dossiers doivent correspondre exactement au réseau, au code source, à la topologie et aux mesures certifiées. La vérification produit les engagements destinés à l’autorisation future, sans démarrer de nœud financier.

Dans le portefeuille, ouvrez **Mandat d’agent** pour relire le brouillon du compagnon. Autorisez chaque engagement financier dans le portefeuille. Le fournisseur conserve une identité de commande permanente et doit récupérer la même prestation après interruption. Une révocation locale bloque les demandes ultérieures. Les commandes déjà envoyées suivent la procédure de contestation, d’annulation ou de remboursement applicable.

Avant la mise en service réelle, les opérateurs et témoins indépendants doivent reproduire l’historique, approuver la charge de lancement et réussir la reprise avec des appareils physiques. L’autorisation financière doit ensuite être donnée séparément.

Each platform's reported workload account count must fit the population in the independently replayed ledger. The measured finality percentile must fit both the prospective limit and the recorded elapsed time. The same checks apply to core execution and commerce dossiers.

Pour chaque plateforme, le nombre de comptes déclaré doit être compatible avec la population du registre reconstitué. Le délai de finalité déclaré doit respecter le seuil fixé et la durée observée. Ces contrôles s’appliquent aux deux dossiers.

## Test-network payment in a fungible lot

A new strict **valueless** genesis can select `omega-assets-commerce-fungible-lots-v1` for `native_compute.omega_commerce`, alongside sealed Ω Assets. Omitting the payment coordinates keeps native licence settlement. This extension is refused in the financial commerce profile. Existing histories retain their signed policies.

In the wallet, choose a paid licence offer. Under **Payment asset**, select **Fungible lot** and enter its collection ID, lot ID, and price in the smallest whole units of that lot. Inspect the quote from the intended buyer's account. The signing screen distinguishes the productive asset and operating rights, payment collection, lot, quantity and native fee. A collection is eligible only when it runs the original pinned multi-asset reference bytecode at epoch one and the lot is a defined transferable fungible lot. An upgrade makes old offers unpayable. The seller can cancel or replace them. Each chain authenticates its collection IDs through its own genesis.

SDK offers and purchases use the existing `omega_assets.prepare` route. A seller adds both `payment_contract` and `payment_lot` to the ordinary offer. The buyer submits exactly the certified quote. The existing staged transition executes sealed licence acceptance and the pinned Wasm transfer under the buyer's native authorization. Both effects commit together. A guest decline leaves the quote, rights and lot balances intact and charges the native execution fee. Native and application supplies remain separately accounted. The receipt exports `paid_application_units`, both coordinates, the code commitment, epoch, and native fee. Funded Jobs and metered services retain their qualified native escrow denomination.

Run and replay the four-validator local mTLS exercise with the project's pinned Compute dependency and OpenSSL PQ provider. The output contains public genesis, certified history, checkpoint pages and portable receipts. This fixture uses four commonly administered processes.

```sh
python -m qualification.omega_commerce_gate live settlement-evidence --lot
python -m qualification.omega_commerce_gate verify settlement-evidence
python -m unittest -v tests.test_lot_settlement
```

## Paiement d’une licence en lot fongible sur le réseau d’essai

Un nouveau réseau strict sans valeur peut sélectionner `omega-assets-commerce-fungible-lots-v1` pour `native_compute.omega_commerce`. Dans le portefeuille, le vendeur propose une licence payante et choisit **Actif de paiement → Lot fongible**. Il précise les identifiants de collection et de lot ainsi que le prix en unités minimales du lot. L’acheteur inspecte l’offre certifiée, puis vérifie le droit acquis, le prix, le lot et les frais natifs avant de signer. L’absence des deux identifiants conserve le règlement en monnaie native.

Le protocole accepte les lots transférables de la collection de référence à sa première version. Une mise à niveau empêche l’achat aux conditions précédentes. Le vendeur peut encore annuler l’offre. Le transfert du lot et l’octroi de la licence sont atomiques. Un refus du contrat laisse les droits et les soldes de lots intacts. Les frais d’exécution sont perçus en unités natives. Les mandats financés et les services mesurés conservent leur séquestre natif. Les commandes ci-dessus produisent et vérifient l’historique local avec quatre validateurs. L’admission financière de ce mode de paiement nécessite une qualification indépendante distincte.

For owner-authorized licence procurement in lot units, use an agent planning request with `asset_limits`. Each entry contains `payment_contract`, `payment_lot`, and `maximum`. List distinct assets in ascending collection and lot order. The v4 mandate signs the full quote in each step, including its buyer, seller, sequence, price and deadline. The budget review shows the cumulative planned quantity and ceiling for each lot separately, alongside native funds and native fees. The wallet presents the exact transaction again before signing. Earlier mandate formats cannot authorize a lot-denominated purchase. V4 refuses arbitrary contract calls whose effects on application balances it cannot bound.

Pour déléguer la préparation d’un achat en lots, indiquez `asset_limits` dans le plan. Chaque entrée fixe la collection, le lot et la dépense maximale. La révision affiche le total prévu pour chaque lot ainsi que les plafonds natifs distincts. Le portefeuille demande une signature distincte pour l’opération exacte. Les anciens mandats ne peuvent pas préparer cet achat.

### Supplier recovery rehearsal / Répétition de la reprise du fournisseur

The following valueless exercise uses the original `inputs/jobs` from the Economic Genesis qualification archive. It starts four local mTLS validators, the supplier’s production HTTP handler, its enrolled mTLS adapter and a local idempotent provider. The provider commits its reconciliation, then loses the first reply. The owner agent reopens its journal, retries the exact signed order and receives the original result. Separate worker, reviewer and sponsor signatures establish a certified settlement. The output separates the local provider’s request/effect log from the publicly replayable signed delivery and Job records.

Cet essai utilise les mandats certifiés de l’archive Economic Genesis. Après une confirmation perdue, le journal rouvre la même commande. Le fournisseur renvoie le résultat déjà enregistré. Des signatures distinctes approuvent le dépôt, son examen, l’acceptation et le règlement. Le fournisseur et les quatre validateurs sont administrés localement.

```sh
python -m qualification.supplier_recovery qualify supplier-evidence --jobs /path/to/inputs/jobs
python -m qualification.supplier_recovery replay supplier-evidence --jobs /path/to/inputs/jobs
```

A strict valueless genesis with both qualified fee sponsorship and lot settlement lets a buyer acquire a licence while holding zero native units. Select the optional fee sponsor in the Ω Asset form. Review the lot price and native network fee. Both the buyer and sponsor sign their own authorization for the same exact transaction. Run the four-validator campaign with `--lot --sponsored` to reconcile the purchase, operation and revert fees against the sponsor's balance.

Un acheteur détenant uniquement des lots peut acquérir une licence sur un réseau d’essai ayant activé le parrainage des frais et le règlement en lots. Dans le formulaire d’actif Ω, indiquez le compte qui parraine les frais. L’acheteur et le parrain signent séparément la même opération. Le reçu distingue le lot versé, ses unités et le payeur des frais natifs.
