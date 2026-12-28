# SOVEREIGN Ω · Prague write lab

[English entrance](../../../docs/developer/index.html) · [Entrée en français](../../../docs/developer/fr.html) · [Migration and acceptance](MIGRATION.md)

**Disposable TEST only.** This lab generates its own Genesis, keys, TEST balances and admission history. The optional wallet adapter lives in [ethereum_intent.py](../../../sovereign_compute/ethereum_intent.py). Public checkpoint services stay read-only. No external wallet, HTTPS service, faucet or live testnet is configured.

[Developer kit 1.0 · Matrice et parcours en français](PORTABILITY.md)

## Configure → Compile → Deploy → Interact → Verify

Use Linux x86-64, Python 3.12, OpenSSL 3.5, libsodium, libseccomp, Node 24, Chromium, Foundry 1.3.1 and native solc 0.8.30. Install the official binaries in PATH. The script checks SHA-256 for Forge, Cast, Anvil and solc. Use a clean checkout and a dedicated virtual environment. Set LIBCRYPTO or CHROMIUM if the shared library or browser is installed elsewhere. Run from the repository root.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r sovereign_compute/prague-requirements.txt
bash qualification/prague/developer/qualify.sh
```

The first output line identifies the result directory. Keep pin.json independently, including its exact bytes. The wallet verifies admission through the native pool and waits for the certificate and record proof. A second process replays the seals, checks signatures and state changes against locally rebuilt artifacts, then a separate Anvil chain executes the same calls for comparison. Anvil has no role in native settlement. Expect native/clients.json, native/hardhat-test.txt, replayed.json, controls.json and reference.json. To verify an archive after building the same artifacts, use the commands below with absolute paths. A copied pin from the same archive provides a consistency check only.

```bash
python -m qualification.prague.developer.verify "$EVIDENCE/native" "$PIN" > "$EVIDENCE/recheck.json"
python -m qualification.prague.developer.controls "$EVIDENCE/native" "$PIN"
node qualification/prague/developer/reference.cjs "$EVIDENCE/recheck.json"
```

## Configurer → Compiler → Déployer → Interagir → Vérifier

Utilisez Linux x86-64, Python 3.12, OpenSSL 3.5, libsodium, libseccomp, Node 24, Chromium, Foundry 1.3.1 et solc 0.8.30. Installez les exécutables officiels dans PATH. Lancez les commandes ci-dessus depuis la racine du dépôt. Les variables LIBCRYPTO et CHROMIUM permettent de préciser les chemins. Les identités et les soldes TEST sont temporaires. Aucune clé de valeur ne doit être importée.

La première ligne indique le dossier de résultats. Conservez pin.json par un canal indépendant. Vérifiez les certificats, le code déployé, les frais, les événements et les soldes avec les commandes de relecture. Les opérations Anvil servent à comparer les résultats. Elles ne règlent aucune opération native. Aucun point d’accès public, portefeuille externe ou distributeur public n’est configuré.

## RPC

The only listener with signing capability runs on a random loopback port and path for this fixture. It rejects browser Origin headers. The bundled page uses a test-only EIP-1193 bridge restricted to the registered journal operation. A local test vault automatically approves only preselected zero-value fixture programs and calls within its budget. Never reuse that automation for a real wallet. The fixed test chain policy and 20-operation cap belong to this harness. There is no universal SOVEREIGN chain ID. Read the full sovereign_getCheckpoint identity and verify it out of band. eth_chainId is the existing 64-bit projection. Some tools cannot represent it as a safe JavaScript Number.

| Methods | Implemented scope |
|---|---|
| eth_chainId, net_version, web3_clientVersion, eth_accounts, eth_blockNumber | One fixture and one local signing actor. |
| eth_getBalance, eth_getTransactionCount, eth_getCode, eth_getStorageAt, eth_call | Single requests at retained numeric heights from block 2 or current head. Only enrolled callers, bounded static reads. The serial server maps pending to the latest verified state. Read batches include the extended historical methods, simulation and quote. See the kit for budgets. |
| eth_estimateGas, sovereign_quote | Native simulation. Estimate tests a padded execution budget against the supplied ceiling. Quote reports the exact native fee, nonce, code or creation bytes, expiry and verified head. Requote if the budget changes. |
| eth_gasPrice | Zero Ethereum gas price. The native fee is nonzero and uses native atomic units. Never price a transaction by multiplying projected gas by gasPrice. |
| eth_sendTransaction | Explicit from, gas and nonce. Supply data or input, or identical aliases. Omit to for creation. Optional chainId must match. Only zero Ethereum gas price and untyped or type-0 message shapes. The lab resolves after native certificate replay. Repeating an identical request returns the original native ID. A conflicting nonce is refused. |
| eth_getTransactionByHash, eth_getTransactionReceipt | Hash is SHA-256 of the native envelope. Projection uses type 0 for the legacy execution message and nativeEnvelope=compute. No Ethereum signature or raw Ethereum receipt exists. Nonces, gas, outcomes and logs derive from the certified block. effectiveGasPrice is zero in ETH. nativeFee is separately charged. Each projected block has one message. |
| eth_getBlockByNumber, eth_getBlockByHash | Partial native projection. Number, projected hash, parent, transaction list, gas, bloom, native IDs and state commitment. No invented timestamp, mining fields or Ethereum Merkle roots. Strict Ethereum block decoders may reject these responses. |
| eth_getLogs, eth_newFilter, eth_getFilterChanges, eth_getFilterLogs, eth_uninstallFilter | Bounded event history and local polling filters. The optional kit has a separate event socket. Filter IDs are temporary. |
| sovereign_getCheckpoint, sovereign_getNativeReceipt | Native commitments and receipt. Verify with the exported proof and independently pinned history. |
| Unsupported | eth_sendRawTransaction, eth_sign, typed Ethereum envelopes, fee history, blob transport, general WebSocket RPC, arbitrary unregistered signers and public writes. |

## Integrating a wallet

Use ethereum_intent.prepare with an independently selected native actor, full chain ID and fee cap. It produces the native SDK proposal and exact transaction body. Use review to obtain the wallet request. Show the user the complete wallet review and obtain explicit native authorization through their own wallet. Call submit only with the approved assembly. Retain its ID before submission. A queued response means admission only. Wait for the certified proof and pin before advancing application state. On interruption, look up that ID and reconcile the nonce before signing anything else. A public or persistent provider also needs durable request mapping, custody, failover and authenticated admission. The in-memory lab is deliberately insufficient for those duties.

## Optional Osaka qualification · Essai Osaka

Follow the [fork setup](../../forks/README.md), then run `bash qualification/prague/developer/qualify.sh --osaka`. The ledger opens for client messages at height 4 after two additional governed transitions and closes the seven-client run at height 11. Omit the flag for the original heights 2 and 9. Both modes support block-receipt lists, transaction counts and lookup by block number or hash and index, polling for new blocks, plus retained EIP-1898 state selectors. Block counts cover the projected EVM messages only.

The [ethers v6 runner](native-runner.cjs) lets a standard ContractFactory call deploy and wait. Supply a trusted local provider, independently pinned full chain, account, native actor, runtime, native fee cap and explicit approval callback. The callback sees the complete proposal. The wallet recomputes the body and head before accepting sovereign_sendReviewed. A changed quote is refused. The lab preapproves only its fixture deployment. Its standard eth_sendTransaction route still uses the disposable allowlist. Signature serialization and raw Ethereum signing are unsupported. Verify the native seal and independently pinned state after a write.

Après avoir installé le moteur séparé, lancer la commande avec `--osaka`. Le portefeuille vérifie le réseau complet, la version du moteur, les frais et le contenu avant signature. Le reçu doit être vérifié à partir des certificats natifs et du point de contrôle indépendant. Ne jamais raccorder ce laboratoire à un portefeuille permanent.
