# Developer kit 1.0 · SOVEREIGN Ω TEST · 28 December 2026

[Français](#parcours-en-français) · [Original journeys](MIGRATION.md) · [Forks](../../forks/README.md) · [Human and agent paths](../participants/README.md)

**Use only the supplied disposable networks.** Each has its own Genesis, temporary actors and valueless units. No external wallet, bridge, assets, public service, institutional assent or operational chain is needed. The lab automatically approves a fixed fixture list. Never reuse its approval policy, ephemeral URLs or identities.

## Install and verify

Linux x86-64, CPython 3.12, Node 24, OpenSSL 3.5, libsodium, libseccomp and the [Foundry 1.3.1](https://github.com/foundry-rs/foundry/releases/tag/v1.3.1) Linux amd64 anvil executable in PATH. Run from the root of a clean pinned checkout. The script verifies the binary and installs pinned Python and npm dependencies. Network access is needed for dependency installation. Use a dedicated environment.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
bash qualification/prague/developer/portability.sh
```

Keep each printed pin digest outside the evidence folder. The copied pin checks internal consistency. Authenticate it independently before relying on someone else's history. The second Python process rebuilds all 12 and 5 blocks respectively, checks native proofs and supply, and opens a new signer-free HTTP endpoint for historical reads. Anvil executes the same bytes under the projected chain ID for comparison. Independently rerun either case after installation.

```bash
python -m qualification.prague.developer.portability "$E/oz" --pin "$PIN_OZ" > "$E/oz-check.json"
python -m qualification.prague.developer.portability "$E/markets" --markets --pin "$PIN_MARKETS" > "$E/markets-check.json"
node qualification/prague/developer/reference.cjs "$E/oz-check.json"
node qualification/prague/developer/reference.cjs "$E/markets-check.json"
```

E is the printed evidence directory. PIN_OZ and PIN_MARKETS identify trusted JSON files. No resubmission is needed. Anvil uses impersonated local aliases with no funded external account. Its gas includes Ethereum transaction costs. Compare execution gas, native fees and Ethereum totals in separate columns. A block projection contains only the native fields described in the [RPC reference](README.md#rpc).

## Migrate the provider

Keep the upstream sources, ABI and constructor arguments. Use the network in [hardhat.config.cjs](hardhat.config.cjs) for the original remote-account fixture. In this kit route every write through [nativeRunner](native-runner.cjs) or the [request adapter](adapter.cjs). This is an EIP-1193 request subset for trusted Node clients. The application supplies the message. Only the local wallet may choose identity, fee ceiling and consent. Pin them outside the RPC and never hand approval callbacks or local wallet access to an agent.

```js
const {createWalletClient, custom} = require('viem');
const {localProvider} = require('./adapter.cjs');
const wallet = localProvider({provider, chain, account, actor, runtime, feeCap, approve});
const client = createWalletClient({transport: custom(wallet, {retryCount: 0})});
const hash = await client.request({method:'eth_sendTransaction', params:[{
  from:account, to:contract, data:calldata, gas:'0x1e8480'
}]});
```

See [the working fixture](markets/client.cjs). The injected provider is a local ethers JsonRpcProvider with batchMaxCount 1 for writes. The native runner requests a quote, checks its contents, asks for consent, and submits the reviewed body and head. The local wallet rebuilds the exact intent, signs under its native policy and verifies the certified record. Only an independently verified native seal and proof establish finality. A server can misreport reads. Never treat a receipt JSON object alone as proof. After a lost reply reconcile the retained native ID and nonce before another request. This development adapter provides no durable authorization journal, distributed signer exclusion or persistent permission management.

## Compatibility matrix 1.0

PASS applies only to the described test. FAIL records an incompatible case. HOLD means evidence is incomplete. Earlier results are marked separately and are not added to this kit's counts.

| Area | Result | Exact scope and migration effort |
|---|---|---|
| Compilation | PASS | Hardhat 2.26.3, solc-js 0.8.30 Prague, optimizer 200. Five OpenZeppelin 4.9.6 targets, zero upstream edits. Imports only. |
| ERC-20 and proxy | PASS | Fixed supply 1,000, transfer 125. ERC1967Proxy delegates approve(47). Proxy allowance 0 → 47, implementation allowance stays 0. Constructor supply exists only on implementation. This is a storage isolation test, not an upgradeable token recipe. |
| Escrow and registry | PASS | Escrow deposit and withdrawal of zero, events checked. UpgradeableBeacon pointer changes from token to proxy. No funded escrow, migration safety or application upgrade claim. |
| Signature-dependent | PASS | MinimalForwarder invalid signature length returns exact ABI Error bytes from call and estimate. Valid EIP-712 forwarding HOLD. Classical contract signatures remain application dependencies. |
| DEX token | PASS | @uniswap/v2-core 1.0.1 unchanged UniswapV2ERC20 artifact. Deployment and allowance 73. No liquidity, swap or permit authority. |
| DEX factory | FAIL | UniswapV2Factory 13,859 runtime bytes. Simulation reverted. Code deposit alone requires 2,771,800 gas. |
| DEX pair | FAIL | UniswapV2Pair 11,293 runtime bytes. Simulation reverted. Minimum deposit 2,258,600 exceeds the same 2,000,000 message ceiling. A larger governed runtime requires separate qualification. |
| Lending | PASS | @aave/core-v3 1.19.3 DefaultReserveInterestRateStrategy artifact, synthetic parameters. At 0/80/90/100% utilization the variable rate is 1/5/35/65% in ray units. All three output words compared with Anvil. No pool, borrowing, liquidation, oracle or economic exposure. |
| Artifact provenance | PASS | Exact creation bytes rebuilt from local Hardhat outputs or integrity-locked upstream npm artifacts. Same deployed code on Anvil including constructor immutables. Independent market source rebuild PASS in the extension. Public explorer verification HOLD. Respect upstream licences. |
| Native execution | PASS | Sparse Prague v2 lab. 13 certified zero-value writes, native proof replay, fee and conserved supply checks. Anvil 1.3.1 compares status, addresses, runtime, ordered logs and selected state. No Ethereum root or envelope equivalence. |
| Tool path | PASS | ethers 6.15.0 runner, viem 2.38.5 custom transport with explicit request, Node 24. No assumption of arbitrary signer support. |
| Read batching | PASS | Up to 16 requests and two execution units. Estimate costs two. Mixed historical selectors, logs, receipts, transactions, partial batch errors and revert bytes. Writes and filter mutation excluded. Positional parameters and explicit IDs required. |
| WebSockets | PASS | Optional separate loopback channel. Future newHeads and logs, address/topic filter, unsubscribe, ten block hashes and one Approval matched. No browser Origin, signing, durable ID, general WS RPC or push recovery. Reconcile missed heights over HTTP. |
| Authority | PASS | Twelve adapter tests include declined review, wrong chain with same projection, changed actor, nonce, data, fee, gas, expiry and runtime. Only disposable native approval. Untrusted remote wallet or arbitrary agent operation HOLD. |
| Envelopes | FAIL | Raw Ethereum signing, typed fees, access-list transactions, blob transport, wallet switching and Ethereum fee history unsupported. Gas price zero in ETH. Native charge separate. |
| Block context | HOLD | Native height, native tip projection, native aliases, 64-bit projected chain ID, zero beneficiary, bounded state, one projected message. No fabricated roots, time, pending pool or Ethereum fee market. Time, gas and randomness dependent contracts require individual review. |
| Earlier language and client evidence | PASS | [Installed predecessor](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8144656308) covers Forge/Cast 1.3.1, Hardhat, ethers, viem, web3.js 4.16.0, Vyper 0.4.3, ERC-721/1155, interrupted browser reply and governed Osaka. Separate histories. |
| Earlier smart accounts | PASS | [Two-owner historical Gnosis](accounts/README.md), simultaneous distinct senders, duplicate nonce refusal and guarded reentry. Modern Safe, ERC-4337 bundling and general account abstraction HOLD. |
| Fork scope | HOLD | [Projected EEST cases](../../forks/README.md) exclude original transaction envelopes and nonrepresentable state. CREATE2, destruction, precompiles, rollback and access warming have bounded coverage only. Full fork conformance remains open. |
| Field operation | HOLD | No commissioned chain, independent custody, human consent session, agent spending, durable failover or provider replacement on a retained network demonstrated here. Only the existing controller can return that evidence through #184 and #188. Preserve LIGHT and outstanding requests. |

## Optional extension · separate resource profile

Run `bash qualification/prague/developer/extended.sh` after the base kit in the same environment. The extension uses pinned original source files, solc-js 0.5.16 and 0.8.10 for the Uniswap and Aave artifacts. It checks the complete creation bytes and deployed templates. The original EntryPoint 0.7.0 artifact is integrity-locked, without an independent source build. Retain each new pin independently. [Root comparison](extended/geth_roots.py) is a separate Geth-only check of the original selected EEST v4.5.0 state fixtures. Run it using the authenticated Geth executable from the [Osaka procedure](../../osaka_candidate/README.md).

Two additional disposable histories start from the reviewed cd0d98d5 engine tree. Each preserves a certified token deployment and original receipt through a governed change from sparse Prague v2 to resource v3. The successor accepts up to 8M creation gas and 2M call gas. These are native SDK transactions with programmatic TEST approval. The ethers and viem write adapters above remain on their own profiles. No activation on a retained network, Osaka transition from v3, or production permission follows.

| Case | Result | Exact finding |
|---|---|---|
| EntryPoint 0.7.0 | FAIL v2 / PASS v3 | v2 simulation consumed 2M gas and reverted. Same creation bytes certified at 3,355,248 execution gas on v3. UserOperations, bundling, paymasters and wallet signing remain HOLD. |
| Uniswap V2 Factory and Pair | PASS v3 | Top-level creation uses 2,797,063 and 2,327,803 gas. Original v2 failures retained. |
| Direct factory.createPair | FAIL v3 | Nested creation still exceeds the call budget. Anvil also reverted with the constrained budget and succeeded with a higher one. |
| Directly initialized pair | PASS v3 | Isolated, unregistered pair, funded and synced, then swapped. No LP mint claim for this path. |
| Factory through [PairBootstrap](extended/PairBootstrap.sol) | PASS v3, deployment adapter | One new helper. No upstream edits. The permissionless factory sees the helper as caller. Its CREATE2 address, registry, code and ordered logs match Anvil. The two 10,000-unit test deposits mint 9,000 LP units to the owner. Swap 1,000 for 906. Final reserves 11,000 and 9,094. |
| Independent replay | PASS | Both histories reach height 15. Native supply, nonce, fee, signature policy, runtime and record proofs checked. Anvil compares code, outcomes, events and selected balances. Native height-based time differs. No oracle, cumulative price, router, permit or public liquidity claim. |

## Parcours en français

Dans une copie propre de la révision retenue, installez les prérequis Linux indiqués plus haut. Exécutez les trois commandes de la section d’installation. Utilisez uniquement les identités TEST temporaires. Chaque essai possède sa propre genèse. Aucun service public ne reçoit de transaction.

Conservez les empreintes des deux points de contrôle séparément. La relecture reconstruit les certificats, les frais, les soldes et les événements sans portefeuille de signature. Comparez ensuite les résultats avec Anvil. Une copie locale du point de contrôle sert à vérifier la cohérence. Son authenticité doit être établie séparément.

Gardez les contrats et leur ABI. Configurez le fournisseur local et le consentement du propriétaire. Vérifiez le réseau complet, le moteur, le destinataire, les données, le nonce, les frais et l’échéance. La signature Ethereum ne donne aucun droit de dépense native. Après une interruption, réconciliez la transaction avant tout nouvel envoi.

Les treize opérations portent sur des contrats précis. Sur le profil v2, Factory et Pair dépassent le plafond de déploiement. L’essai séparé v3 permet ces déploiements. La création par la fabrique exige encore un contrat auxiliaire. La paire créée par la fabrique a permis un échange de 1 000 unités contre 906. Aucun contrat amont n’a été modifié. Le calcul des taux Aave ne valide aucun marché de crédit. Les abonnements sont locaux et temporaires. PASS indique le cas vérifié, FAIL une incompatibilité observée et HOLD une preuve encore attendue. La mise en service publique reste à qualifier.
