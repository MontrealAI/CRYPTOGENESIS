# ERC-4626 asset and vault portability

The registered workflow uses OpenZeppelin Contracts 5.6.1, the audited npm channel observed for this campaign. It compiles the original upstream implementation and a small test fixture using the RC.9 toolchain lock. The fixture mints a fixed valueless asset supply, wraps an ERC-20 in an ERC-4626 vault, and puts authorizable shares through a full accounting cycle. The compiler reads the upstream Git blobs directly and records each import hash and each runtime location that Solidity fills at deployment.

## Verify your first outcome / Vérifier votre premier résultat

Start from a checkout of this evidence revision. The following read-only command checks the retained receipt and recomputes its balances from the registered integer oracle. It needs Python 3.12 or later and runs without installing a wallet, contacting a chain or handling signing credentials. [Comparison receipt](../../docs/evidence/civilization-genesis/acceptance/release-transcendence/victory-through-evidence/erc4626-vault-readback.json)

```sh
receipt=docs/evidence/civilization-genesis/acceptance/release-transcendence/victory-through-evidence/erc4626-vault-readback.json
python3 qualification/erc4626_portability/verify_receipt.py "$receipt" \
  --sha256 3556141d5627ecdef7ac704d1f212a1bb71f2086de29fca86b239b7af578a676
```

The result reports 13 successful operations, one expected refusal, 1,000,000 test asset units conserved, zero shares and one test unit of rounding in the vault. Add `--lang fr` for French or `--json` for automation. If the digest check fails, get a fresh copy of the receipt from the same evidence revision. Complete the fresh producer and restore steps below to reproduce the actual transactions yourself.

Cette commande vérifie le reçu et recalcule les soldes avec les règles d’arrondi du scénario. Elle fonctionne en lecture seule, hors ligne, avec Python 3.12 ou plus récent. Ajoutez `--lang fr` pour obtenir le résultat en français. Le résultat annonce 13 opérations réussies, un refus attendu, un million d’unités d’essai conservées et un solde d’arrondi d’une unité dans le coffre. En cas d’empreinte différente, reprendre le reçu de la même révision de preuve.

## Registered outcomes

| Operation | Expected accounting |
| --- | --- |
| Deposit 2,101 assets after the seeded vault receives a 500-unit yield transfer | Mint 2,000 shares |
| Mint five shares | Debit six assets |
| Withdraw 100 assets with an authorized 100-share allowance | Burn 96 shares and leave an allowance of four |
| Attempt the next 50-asset withdrawal with that remaining allowance | Require 48 shares, refuse and leave economic state unchanged |
| Redeem the two remaining holdings | Pay 2,105 and 10,401 assets and close all shares |
| Reconcile the terminal state | Preserve all 1,000,000 assets, including one vault asset left by the virtual-share rounding rule |

The integer oracle derives the amounts and running balances directly from the registered inputs. The comparison checks the ABI effects, ordered logs, runtime wiring, checkpoint balances and allowances, exact ordinary refusal, native currency or Ethereum fee accounting, and two keyless restorations. Application operations have separate local signing roles. The Geth profile is enrolled at Prague with the four system allocations extracted from the pinned public Prague genesis used for the earlier VestingWallet qualification. All application accounts are fresh. Both arms use the RC.9 two-million gas call ceiling.

## Reproduce

Use a clean Python 3.12 environment with the authenticated RC.9 wheel and its pinned Prague dependencies. Use the Geth 1.17.11 Linux amd64 binary and the exact OpenZeppelin Contracts Git checkout named in [protocol.json](protocol.json). Install Node dependencies into a temporary copy of the canonical RC.9 `qualification/prague/toolchain` directory. The scripts pin the wheel, executable, upstream source and toolchain bytes.

```sh
npm ci --ignore-scripts --prefix "$TOOLCHAIN"
node qualification/erc4626_portability/compile.cjs "$TOOLCHAIN" "$OZ_SOURCE" "$WORK/compiled.json"

# Run the producer and replay commands consecutively in a fresh private output directory.
for mode in geth native replay-geth replay-native compare
do
  "$RC9_PYTHON" -B qualification/erc4626_portability/qualify.py "$mode" \
    --compiled "$WORK/compiled.json" --wheel "$WHEEL" --geth "$GETH" --output "$WORK"
done
```

Use a separate bounded disposable filesystem for the trial when space is constrained. The Geth subprocesses use LevelDB, a small cache, loopback RPC and a 96 MiB datastore budget. The private producer and restoration datastores are temporary. Retain the public genesis, block archive, native certificates, observed checkpoint pins and JSON receipts separately. The copied native terminal pin exercises technical replay in this one-administration laboratory.

To extend the example, start with [the small vault wrapper](QualificationVault.sol) and the [versioned workload](protocol.json). Give any new experiment a fresh output directory and its own scenario, expected accounting and verification evidence. Match the intended deployment under the supported native resource ceiling before using a new integration. [RC.9 downloads](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.9)

The wrapper constructors and upstream implementation remain fixed across both engines. The vault carries the deployed asset address as an immutable, so each engine has its own wired address within the independently verified runtime template. SOVEREIGN uses native dual-PQ payloads. Geth uses signed EIP-155 transactions. The gas and wall-clock observations describe the registered local accounting and recovery cases. Distributed costs, real-value capacity, and system-wide superiority require separate qualification.

## Reproduction en français

Le scénario compile OpenZeppelin Contracts 5.6.1 à partir des objets Git amont consignés. Il utilise le paquet officiel RC.9 et Geth 1.17.11 avec Prague. Préparez une installation propre du paquet Python et le verrou npm de RC.9, puis lancez les commandes ci-dessus avec un répertoire privé et borné.

La comparaison couvre les parts, les arrondis, le retrait délégué, le refus en cas d’allocation insuffisante et la restauration des deux historiques sans clés. Les deux rachats paient 2 105 et 10 401 unités; le solde d’une unité dans le coffre provient de l’arrondi vérifié. L’archive publique, les certificats natifs et les reçus permettent un rejeu séparé. Les deux parcours demeurent des essais locaux sans valeur sous administration commune.
