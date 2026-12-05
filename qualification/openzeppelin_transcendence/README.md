# Universal Contract Transcendence · Qualification evidence

[Issue #75](https://github.com/MontrealAI/CRYPTOGENESIS/issues/75) · [Upstream pins](pins.json) · [Inventory totals](inventory-summary.json) · [Complete compressed inventory](authenticated-inventory.json.gz)

## Verify upstream identity

The inventory verified the npm SHA-512 package integrity, Git commit and bytes of every shipped Solidity source across the two OpenZeppelin packages at 4.9.6, 5.6.1 and 5.7.0. It found **1,030 exact Solidity release entries**, 1,000 published ABI artifacts and 1,228 upstream test-tree file entries. Files recurring across versions are counted per release. OpenZeppelin marks 5.6.1 as npm `latest` and distributes 5.7.0 through its `dev` channel. The archived GitHub tags, npm integrity pins and tooling versions all have explicit records.

Use one clean checkout per `<family>-<version>` directory at the pinned Git commit. Place the matching npm archive beside it as `<family>-<version>.tgz`. Save the two pinned tooling archives as `tool-<name>-<version>.tgz` in the same upstream directory, using the name without the `@openzeppelin/` prefix. The inventory reads package members without installing or executing the packages.

```sh
python -m qualification.openzeppelin_coverage \
  --pins qualification/openzeppelin_transcendence/pins.json \
  --upstream-root "$UPSTREAM" --output inventory.json
gzip -dc qualification/openzeppelin_transcendence/authenticated-inventory.json.gz | cmp - inventory.json
```

The full inventory records source matches, package-only and tagged-but-unshipped files, SPDX labels, compiler pragmas, ABI digests and upstream test paths. The declared execution denominator stays open for files without a workload receipt. Importing or inventorying a module earns source-identity evidence.

## Executed contract and authorization evidence

| Exact local scope | Result | Reproduction evidence |
| --- | --- | --- |
| OpenZeppelin 4.9.6 ERC-1155 on Native Prague and two Anvil Prague arms | 7 successful calls, 4 matching refusals, 6 ordered logs and 28 state reads. A fresh installed public RC.9 replay authenticated 13 certificates and both state proofs. | [ERC-1155 receipt](erc1155-reproduction.json) · [PR #55](https://github.com/MontrealAI/CRYPTOGENESIS/pull/55) |
| Unchanged OpenZeppelin 4.9.6 PaymentSplitter on Native V5, Geth Prague and Geth Bogotá | Six signed actions agreed on normalized events and state. The beneficiaries received 13 and 26 valueless units with zero escrow. All three histories restored from keyless stores. Native and Geth Prague charged identical EVM execution gas on every enrolled call after accounting for standard Ethereum transaction intrinsic gas. | [Matched report](payment-splitter-matched.json) · [Native readback](payment-splitter-native-replay.json) · [Geth Prague](payment-splitter-geth-prague-replay.json) · [Geth Bogotá](payment-splitter-geth-bogota-replay.json) |
| Unchanged OpenZeppelin 5.6.1 VestingWallet on Native V5 and Geth Prague | Five signed mature-stage actions matched state, ordered events and execution gas after intrinsic gas. The beneficiary received 39 units. Unauthorized ownership transfer refused and a second release paid zero. Fresh installed Native and Geth keyless replay passed. | [VestingWallet receipt](vesting-wallet-closure.json) · [Bilingual reproduction](vesting-wallet-reproduction.md) |
| Native scoped delegation and economic closeout | Two distinct mandates created 21 TEST in escrow. At the first funded checkpoint the verifier refused closeout. Revoking one mandate preserved the existing funded Job. After payment and cancellation the verified totals were 10 TEST paid, 11 refunded, zero escrow and 260,544 conserved. A fresh keyless observer restored all 11 certificates. | [Closeout receipt](native-scoped-closeout.json) · [Run and restore](../sovereign_contract_closeout.md) |

Geth's local receipt acquisition was faster in the PaymentSplitter exercise. Native and Ethereum use different signing, consensus and persistence paths in these laboratories. The measurements preserve that scope, gas schedule differences, expected refusals and cold restoration.

Full upstream suite conformance, proxy upgrades, account abstraction, cross-runtime continuity, independent production operators and complete-system superiority require distinct acceptance evidence. Immutable RC.9 remains the public valueless distribution. [RC.9 release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.9)

The VestingWallet fixture uses `start=1` and `duration=1`. It qualifies the fully matured release path. Deadline boundary and genuine elapsed-time behavior have their own evidence requirements. [VestingWallet reproduction](vesting-wallet-reproduction.md)

## Français

Les six archives des deux familles OpenZeppelin correspondent à leurs empreintes npm SHA-512. Les 1 030 entrées Solidity distribuées correspondent aux octets des révisions Git. L’inventaire dénombre 1 000 artefacts ABI et 1 228 fichiers dans les répertoires d’essais amont, par édition. La version 5.6.1 relève du canal npm `latest`. La 5.7.0 relève du canal `dev`. Les commandes ci-dessus reproduisent l’inventaire à partir des versions épinglées.

Le parcours ERC-1155 a rapproché sept appels réussis, quatre refus attendus, six événements et 28 lectures. L’installation de la RC.9 publique a rejoué 13 certificats et deux preuves d’état. Le contrat PaymentSplitter a réparti 13 et 26 unités sans valeur sur les trois profils, avec un séquestre final nul. La consommation EVM mesurée correspond sur les profils Prague pour les appels inscrits.

Le contrat VestingWallet 5.6.1 a versé 39 unités au bénéficiaire sur les deux profils Prague. Le transfert de propriété sans autorisation a été refusé et le deuxième retrait a versé zéro. Les deux rejeux à froid ont confirmé le même dénouement. L’essai couvre un calendrier déjà arrivé à échéance.

Le vérificateur de clôture natif a refusé la clôture tant que la dépense restait sous séquestre. Après révocation d’un mandat, la mission déjà financée est demeurée exécutable. Le résultat final confirme 10 TEST versés, 11 remboursés et un séquestre nul. La restauration sans clé a vérifié les onze certificats. Les résultats locaux ne certifient que les parcours exécutés. La mise en service, l’assurance indépendante et la supériorité d’exploitation conservent leurs critères.
