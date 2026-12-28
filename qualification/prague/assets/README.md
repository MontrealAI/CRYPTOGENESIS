# Native Prague asset qualification · TEST only

**Field status UNKNOWN.** These commands generate random disposable authorities, local quorum certificates and independent Ethereum comparisons. They do not contact a public chain. See [compatibility and launch acceptance](MATRIX.md). The same address can identify different code on two histories. Use the full chain ID, block ID and state root together.

## English quickstart

Use a full checkout containing 942737e8d66f59c0d59931c3af306cfcb0e95866, Linux x86-64, Python 3.12, Node 24, libsodium, libseccomp, OpenSSL 3.5 and Foundry 1.3.1. From the repository root, run the commands below. The script checks the Linux Anvil and Cast binary digests. Set LIBCRYPTO to the absolute path for your installation. Hardhat 2.26.3 is optional. Its dependency tree is resolved at install time. The Solidity and ethers dependencies are locked.

## Démarrage en français

Utilisez un dépôt complet contenant la révision ci-dessus, Linux x86-64, Python 3.12, Node 24, libsodium, libseccomp, OpenSSL 3.5 et Foundry 1.3.1. Exécutez ces commandes à la racine du dépôt. Adaptez le chemin absolu de LIBCRYPTO. Le script vérifie les empreintes des exécutables Anvil et Cast. Hardhat est facultatif. Chaque parcours génère ses propres clés temporaires et ses propres certificats de quorum. Aucun actif de valeur et aucune opération sur le réseau public.

```bash
python3.12 -m venv /tmp/sov-asset-venv
source /tmp/sov-asset-venv/bin/activate
python -m pip install -r sovereign_compute/prague-requirements.txt
export ANVIL="$(command -v anvil)" CAST="$(command -v cast)"
export LIBCRYPTO=/lib/x86_64-linux-gnu/libcrypto.so.3 HARDHAT_READ=1
bash qualification/prague/assets/run.sh
```

The first output line gives the evidence directory. Save the two .pin files independently. Each native/report.json lists transaction IDs, ordered logs, gas, fees and addresses. verified.json requires keyless certificate replay and record proofs. view.json displays Bob's balance and NFT from the replayed checkpoint. Hardhat and Cast read ownership. Anvil handles the separate signed type-2 comparison. Metadata URIs use example.invalid intentionally. VTEST has 18 decimals. 125 atomic units display as 0.000000000000000125 VTEST.

La première ligne indique le répertoire des preuves. Conservez les deux fichiers .pin séparément. Dans chaque dossier, native/report.json contient les identifiants, les journaux, les frais et les adresses. verified.json exige la relecture des certificats sans clé privée et la vérification des preuves d’état. view.json affiche le solde de Bob et son NFT. Les URI fictives ne publient aucun contenu. Les transactions Ethereum signées restent dans Anvil.

## Independent replay · Vérification indépendante

Use a fresh checkout of the pinned base as the source link inside each suite, with the locked npm install under toolchain. Copy the three drivers from ../erc1155 and the registered source and protocol into each working directory as in run.sh. Rebuild compiled.json locally with node compile.cjs compiled.json. Retain the exact protocol used for each history. Rebuild Vyper with the pinned compiler as in the universal programmability workflow and compare its JSON before relying on the checked-in artifact. The temporary worktree is removed on script exit. To revisit a run, recreate it with git worktree add --detach "$root/source" 942737e8d66f59c0d59931c3af306cfcb0e95866.

Pour rejouer le parcours, rétablissez le lien source vers la révision exacte et réinstallez les dépendances verrouillées dans toolchain. Recompilez les contrats localement. Utilisez une empreinte obtenue indépendamment. Les fichiers de preuve seuls ne confirment ni l’origine opérationnelle ni le redémarrage du réseau.

```bash
# Inside the staged assets directory / Dans le dossier assets préparé
python native_port.py verify native --compiled compiled.json --pins ../assets.pin
PYTHONPATH=../source python explore.py ../assets.pin
PYTHONPATH=../source python isolation.py ../assets.pin ../erc1155/native
# Read-only sequence check / Contrôle en lecture seule
python replay_window.py "$HISTORY" "$BEFORE_PIN" "$AFTER_PIN" "$ISSUER" "$RECIPIENT"
```

The last command takes a directory with genesis.json and seals/, two independently authenticated native head JSON files and two native actor names. It checks the registered sequence, exact SDK payloads, runtimes, signatures, native fees, nonces, supply, outcomes and ABI reads. It accepts unrelated blocks between actions. Use dedicated actors and one action per observed actor block for this verifier. Mixed blocks or alternative gas budgets need an extended verifier. This restriction applies only to this test harness. A successful replay does not attest host identity, wallet recovery or authorization to open.

La dernière commande vérifie la séquence enregistrée entre deux points de contrôle, avec deux comptes dédiés. Elle accepte les blocs intermédiaires sans opération des deux comptes. Pour cet outil, isolez chaque action dans son bloc. Validez séparément le réseau autorisé, le redémarrage du NŒUD et la récupération du portefeuille.
