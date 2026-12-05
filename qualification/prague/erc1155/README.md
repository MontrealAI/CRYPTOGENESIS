# ERC-1155 portability qualification

This fixture compares unchanged OpenZeppelin 4.9.6 `ERC1155` and `ERC1155Holder` bytecode on SOVEREIGN native Prague and a separate Anvil Prague engine. The 11 registered cases cover deployment, ERC-165 discovery, multi-token balances, single and batch transfers, a repeated token ID, operator approval and revocation, and ordinary reverts. A fresh native run uses disposable dual-PQ owner credentials on a valueless four-validator fixture. Both Anvil arms run on loopback. One uses matching fixture addresses for byte-for-byte comparison. The other uses independent disposable secp256k1 signers and compares effects after normalizing the role addresses.

The qualifying run matched seven successes, four reverts, six ordered logs, 14 intermediate reads and 14 terminal reads in all three arms. The Anvil runs matched all four raw revert payloads. Both certified native contract records verified against the separately retained height-13 head.

The Solidity fixture carries an MIT identifier. The unchanged OpenZeppelin imports use the [upstream MIT notice](../toolchain/OPENZEPPELIN-LICENSE.txt). Dependencies use the [existing pinned npm lock](../toolchain/package-lock.json) for ethers 6.15.0, OpenZeppelin 4.9.6 and solc 0.8.30. The [registered protocol](protocol.json) fixes the native base and test cases. Its SHA-256 is `42777eed3e2d1655a17d8a1a252ce9ce85bb521913f981559af9e5f49bd7bc66`.

## Reproduce

Install Python 3.12 or later, OpenSSL 3.5 with libcrypto, libsodium and Node.js. Set `qualification_anvil` to the Foundry 1.3.1 Linux Anvil binary and `qualification_libcrypto` to the absolute path to `libcrypto.so.3`. The comparison verifies Anvil binary SHA-256 `9c2a7370a788ea175e37f7958f164991c9eae612f6c965dd85d1b5392eef6ac2`. Run these commands in Bash from the root of this checkout with an activated Python virtual environment. The harness is copied to a temporary directory so evidence and installed dependencies stay outside the tracked source.

```sh
qualification_repo=$(git rev-parse --show-toplevel)
qualification_run=$(mktemp -d)
qualification_base=3dc9812dacf9587ade1e024d2c55e30bbde80f24

git -C "$qualification_repo" worktree add --detach "$qualification_run/source" "$qualification_base"
cp "$qualification_repo"/qualification/prague/erc1155/{QualificationMultiToken.sol,compile.cjs,ethereum_reference.cjs,native_port.py,protocol.json} "$qualification_run/"
mkdir "$qualification_run/toolchain"
cp "$qualification_run"/source/qualification/prague/toolchain/{package.json,package-lock.json} "$qualification_run/toolchain/"
cd "$qualification_run"
python -m pip install './source[prague]'
npm ci --ignore-scripts --prefix toolchain

node compile.cjs compiled.json
sha256sum compiled.json
python native_port.py certify native --compiled compiled.json --libcrypto "$qualification_libcrypto"
cp native/pins.json replay-pin.json
python native_port.py verify native --compiled compiled.json --pins replay-pin.json

node ethereum_reference.cjs aliases native/report.json compiled.json "$qualification_anvil" anvil-aliases.json
node ethereum_reference.cjs signed native/report.json compiled.json "$qualification_anvil" anvil-signed.json
```

Expected compile receipt SHA-256 is `4c1ad36c5fd0a40d9a7ff3d8d600d88b0bff5f6a09517c485ca8eaea0bcd65b5`. Each fresh run generates new signing credentials, addresses and commitments. For independent replay of a retained campaign, provide the authenticated pin obtained from an independent channel to `--pins`. The copy in the example is sufficient to exercise local replay. The fixture uses shared test administration and establishes only the registered application behavior.

## Verify a published installation

Authenticate the public wheel and its signed release manifest. Install the wheel with its `prague` extra in a new virtual environment. Copy `verify_installed.py` beside the harness files in the run directory, then activate that environment and run the following command. Keep the historical source checkout for the registration checks. The wrapper loads the verification runtime from the installed package and needs only the public history and its externally retained checkpoint.

```sh
python -I -B verify_installed.py native --compiled compiled.json --pins replay-pin.json
```

## Reproduction en français

Ce banc d’essai compile sans modification `ERC1155` et `ERC1155Holder` d’OpenZeppelin 4.9.6. Le même code binaire est exécuté sur Prague natif et sur deux parcours Anvil. Le premier compare les données binaires à adresses égales. Le second produit des signatures EIP-1559 ordinaires et compare les effets après transposition des adresses. Les cas couvrent les soldes multijetons, les transferts groupés, les identifiants répétés, la délégation, la révocation et les refus usuels.

Installer les dépendances indiquées, puis exécuter les commandes ci-dessus dans un environnement Python virtuel activé. Définir `qualification_anvil` avec le chemin absolu du binaire Anvil et `qualification_libcrypto` avec celui de `libcrypto.so.3`. Vérifier le condensat du fichier compilé et les résultats des deux parcours. Pour vérifier une campagne conservée, fournir à `--pins` un point de contrôle obtenu par un canal indépendant. Les essais utilisent uniquement des actifs fictifs et une administration commune.

Pour vérifier une version publiée, authentifier le fichier wheel et le manifeste signé, puis installer ce fichier avec l’option `prague` dans un nouvel environnement virtuel. Copier `verify_installed.py` à côté des fichiers du banc d’essai, activer cet environnement et exécuter la commande de la section précédente. La copie du code source historique sert à vérifier les paramètres enregistrés. Le programme charge le moteur de vérification depuis le paquet installé. Seuls l’historique public et le point de contrôle conservé séparément sont nécessaires au rejeu.
