# OpenZeppelin 5.6.1 VestingWallet mature-path comparison

The fixture uses the unchanged `finance/VestingWallet.sol` from the npm package `@openzeppelin/contracts@5.6.1`. Verify package SHA-256 `bd202ef9a2fd09f6005edc18437b4d3090841d0f676c01c814ee9608581d2e63`. Extract the package into `WORK/modules/@openzeppelin/contracts` and make the canonical RC.9 lockfile's `solc` 0.8.30 module available as `WORK/modules/solc`. Run `node build.cjs WORK/modules splitter` from any directory. The builder creates `vesting-wallet-solidity.json` beside the script. It retains the compiled immutable offsets and derives the expected runtime for `start=1, duration=1` without editing source or initcode.

Use the same Geth and official RC.9 wheel pins as the PaymentSplitter harness. Put a public Geth developer genesis at `WORK/geth-genesis.json` as a template. The harness removes Osaka and later activation times and creates fresh local disposable roles. Invoke `compare.py native`, `compare.py native_replay`, `compare.py geth_prague` and `compare.py compare` with the portable `--output`, `--installed`, `--geth` and `--research` arguments documented in `--help`. Use the archive export and clean import steps from PaymentSplitter before calling `restore_geth.py geth-prague`. Check the 39-unit beneficiary payment, zero final escrow, ownership-transfer refusal and no economic effect on the repeated release.

## Français

Le banc utilise le contrat `finance/VestingWallet.sol` intact, issu du paquet npm `@openzeppelin/contracts@5.6.1`. Vérifiez l’empreinte SHA-256 ci-dessus. Décompressez le paquet dans `WORK/modules/@openzeppelin/contracts`, rendez le module `solc` 0.8.30 accessible dans `WORK/modules/solc` et lancez `node build.cjs WORK/modules splitter`. Les paramètres `start=1, duration=1` sont inscrits dans les champs immuables au déploiement. La source et le code de création restent intacts.

Utilisez les mêmes versions épinglées de Geth et de RC.9 que pour PaymentSplitter. Placez un modèle public de genèse Geth dans `WORK/geth-genesis.json`. Exécutez les commandes `native`, `native_replay`, `geth_prague` et `compare` à l’aide des arguments indiqués dans `--help`. Reprenez les étapes d’exportation et d’importation de PaymentSplitter, puis lancez `restore_geth.py geth-prague`. Vérifiez le versement mûr de 39 unités, le séquestre final nul, le refus du changement de propriétaire et l’absence d’effet économique lors du second appel de versement.

La maturité est acquise avant les deux exécutions. Ce banc ne mesure aucun franchissement de seuil réel.
