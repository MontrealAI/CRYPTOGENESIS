# OpenZeppelin 5.6.1 VestingWallet mature-path comparison

## English

Use Linux x86-64 with Bash, Git, Node.js, npm, GNU coreutils and a Python 3.12 virtual environment. Install the dependencies from `sovereign_compute/prague-requirements.txt` at the RC.9 commit and `eth-abi==5.2.0`. Use OpenSSL with both native post-quantum signature algorithms available.

Prepare these inputs. The runner verifies their identities before it starts.

| Input | Required identity |
| --- | --- |
| RC.9 checkout | `055de3aea48d240a2f9cda152abfc3b7a31acbed` |
| Separate V5 fixture checkout | `d06f4da7b86c3d790c4906722da629f8c73a7cd5` |
| Official RC.9 wheel | SHA-256 `63a653f2d23df8d5f0097e2ac9795e04b1af72765d770f6656b728c64435c5b2` |
| Geth 1.17.11 Linux amd64 executable | SHA-256 `0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2` |
| OpenZeppelin Contracts 5.6.1 npm archive | SHA-256 `bd202ef9a2fd09f6005edc18437b4d3090841d0f676c01c814ee9608581d2e63` |

From this directory, invoke the [standalone runner](vesting_wallet/run.sh). Supply the virtual environment’s Python executable and a new output path. The package location is in the [upstream pins](pins.json). Get the wheel from the [official RC.9 release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.9).

```bash
./vesting_wallet/run.sh RC9_CHECKOUT V5_FIXTURE_CHECKOUT RC9_WHEEL GETH VENV_PYTHON OZ_5_6_1_TGZ NEW_OUTPUT
```

The runner uses the RC.9 npm lockfile to install the compiler, then rebuilds the package’s unchanged `finance/VestingWallet.sol` with the [archived builder](vesting_wallet/build.cjs). It checks the compiler output against the archived bytecode bundle SHA-256 `249942ad8ee45e2587e46b7bb91e1187e1053b1ace3a24ffb06439b69522e3f9`. The [comparator](vesting_wallet/compare.py) uses a fresh official RC.9 install and generates a local Geth genesis with Prague enabled and later forks unscheduled. The [Geth replay verifier](vesting_wallet/restore_geth.py) opens a clean import of the campaign’s public blocks. The [archived receipt](vesting-wallet-closure.json) pins all three helper sources, the original public histories and the original results.

Inspect `matched-result.json`, `native-keyless-restoration.json` and `geth-prague-keyless-restoration.json` in `NEW_OUTPUT`. Expect five matching actions and ordered events, 39 valueless units paid to the beneficiary, zero final escrow, one unauthorized ownership-transfer refusal and a second release that pays zero. The Native history closes at h10 and Geth closes at h7. For independent replay, retain the public histories, the compiled fixture and the execution reports. Keep the writable developer datastores private.

Keep enough free space for both fresh Geth datastores. Pebble can preallocate space beyond the logical size of its logs. If Geth’s disk safeguard stops the readback, preserve the public archive and fault log, free space and retry the keyless verifier on the imported history.

The constructor uses `start=1` and `duration=1` to qualify the already-mature release path. Deadline boundaries and physical elapsed time require separate campaigns.

## Français

Utilisez Linux x86-64 avec Bash, Git, Node.js, npm, GNU coreutils et un environnement virtuel Python 3.12. Installez les dépendances de `sovereign_compute/prague-requirements.txt` à la révision RC.9 et `eth-abi==5.2.0`. Utilisez une installation d’OpenSSL qui prend en charge les deux algorithmes natifs de signature post-quantique.

Préparez les deux dépôts aux révisions indiquées dans le tableau, le paquet Python officiel de RC.9, l’exécutable Geth Linux amd64 et l’archive npm OpenZeppelin Contracts 5.6.1. Le [script autonome](vesting_wallet/run.sh) vérifie chaque identité. L’adresse du paquet se trouve dans les [versions amont épinglées](pins.json). Téléchargez le paquet Python dans la [version publique RC.9](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.9).

Depuis ce répertoire, lancez la commande suivante avec le Python de l’environnement virtuel et un nouveau répertoire de sortie.

```bash
./vesting_wallet/run.sh DEPOT_RC9 DEPOT_BANC_V5 PAQUET_RC9 GETH PYTHON_VENV ARCHIVE_OZ_5_6_1 NOUVEAU_REPERTOIRE
```

Le script installe le compilateur à partir du fichier de verrouillage npm de RC.9. Le [compilateur archivé](vesting_wallet/build.cjs) reconstruit la source intacte `finance/VestingWallet.sol`. Le script vérifie l’empreinte de l’artefact, installe RC.9 dans un environnement propre et crée une genèse Geth locale avec Prague. Le [comparateur](vesting_wallet/compare.py) exécute les deux parcours. Le [vérificateur Geth](vesting_wallet/restore_geth.py) rejoue les blocs publics dans un nouveau magasin dépourvu de clés. Le [reçu archivé](vesting-wallet-closure.json) épingle les trois auxiliaires, les historiques publics et les résultats originaux.

Consultez `matched-result.json`, `native-keyless-restoration.json` et `geth-prague-keyless-restoration.json` dans le répertoire de sortie. Attendez cinq actions et leurs événements concordants, 39 unités sans valeur versées au bénéficiaire et un séquestre final nul. Le changement de propriétaire sans autorisation est refusé. Le second retrait verse zéro. L’historique natif se termine à h10 et l’historique Geth à h7. Pour le rejeu indépendant, conservez les historiques publics, l’artefact compilé et les rapports d’exécution. Gardez privés les magasins modifiables de développement.

Prévoyez assez d’espace pour les deux nouveaux magasins Geth. Pebble peut réserver de l’espace au-delà de la taille logique de ses journaux. Si la protection de disque arrête le rejeu, conservez l’archive publique et le journal d’échec, libérez de l’espace et relancez le vérificateur sans clés sur l’historique importé.

Le constructeur utilise `start=1` et `duration=1` pour vérifier un calendrier déjà arrivé à échéance. Les limites de délai et le temps physique écoulé exigent des essais distincts.
