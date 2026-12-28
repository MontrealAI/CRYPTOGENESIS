# Two-owner contract account · historical compatibility only

This is a migration fixture, unsuitable for production custody. It compiles the unchanged historical [Gnosis MultiSigWallet](https://github.com/gnosis/MultiSigWallet/blob/90639984c960d281bed3e0a5d56dd4adcb9407c4/contracts/MultiSigWallet.sol) from its pinned upstream source under the [upstream licence](https://github.com/gnosis/MultiSigWallet/blob/90639984c960d281bed3e0a5d56dd4adcb9407c4/LICENSE). The fixture pins the file hash and builds with historical solc-js 0.4.26 targeting Byzantium. The resulting bytecode executes under Prague. The separate MIT test target uses solc 0.8.30 and OpenZeppelin 4.9.6 ReentrancyGuard. This is a legacy smart account with two owner approvals. It does not implement a modern Safe or a general ERC-4337 service.

Run after the parent quickstart, from the repository root with the same Python environment, Node and Anvil. Keep this old compiler isolated. Use only the fixed upstream input.

```bash
set -euo pipefail
D=$(mktemp -d)
Q=qualification/prague/developer
npm ci --prefix "$Q/accounts" --ignore-scripts --no-audit --no-fund
curl -fsSL https://raw.githubusercontent.com/gnosis/MultiSigWallet/90639984c960d281bed3e0a5d56dd4adcb9407c4/contracts/MultiSigWallet.sol -o "$D/account.sol"
echo "3af8e4f195a884097a8d3e7a4c2dffa59bf2659eeab4657840ff40667fa4a855  $D/account.sol" | sha256sum -c -
python -m qualification.prague.developer.accounts.qualify "$D/native" "$D/account.sol"
cp "$D/native/head.json" "$D/pin.json"
python -m qualification.prague.developer.accounts.qualify "$D/native" "$D/account.sol" --pin "$D/pin.json" > "$D/replay.json"
node "$Q/reference.cjs" "$D/replay.json" > "$D/reference.json"
echo "$D"
```

Two distinct PQ accounts submit independent deployments concurrently. The pool rejects a second signed operation occupying the same sender nonce. Reopening the SQLite admission pool recovers both operations, which may finalize in either order. Their original signed envelopes return certified status on retry. An owner cannot call the guarded journal directly. The first confirmation leaves its state untouched. A third account cannot confirm. The second owner releases the call. The target checks that a nested entry is refused by the OpenZeppelin guard before recording 23. A duplicate execution reverts. A second process checks the signed sequence and state at each checkpoint, then Anvil checks deployed code, outcomes, logs and final reads. These tests cover one guard pattern and one database reopen. NODE process replacement and independent signer recovery remain separate field gates.

| Action | Native execution gas | Native fee | Anvil total gas | Logs |
|---|---:|---:|---:|---:|
| Guard deployment | 261311 | 2001257 | 334035 | 0 |
| Gnosis deployment | 1199476 | 2006008 | 1344672 | 0 |
| Direct call refused | 7534 | 2000003 | 28738 | 0 |
| First confirmation | 157403 | 2000003 | 179559 | 2 |
| Non-owner refused | 2659 | 2000003 | 23851 | 0 |
| Second confirmation and nested guard | 108860 | 2000003 | 127252 | 3 |
| Duplicate refused | 7263 | 2000003 | 28455 | 0 |

## Français

Ce compte historique sert uniquement aux essais de compatibilité. Ne lui confiez aucun actif réel. Les commandes ci-dessus téléchargent le contrat d’origine, vérifient son empreinte et le compilent sans modification. Deux propriétaires temporaires doivent approuver la même action. La troisième identité et la double exécution sont refusées. Le registre protégé vérifie le refus d’un appel imbriqué et conserve 23. Les certificats sont relus sans clé privée. Anvil sert uniquement à comparer les résultats.
