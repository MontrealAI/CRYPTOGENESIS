# Governed Prague V5 deadline and rollback

The same deployed contract receives four identical empty-calldata calls on one disposable native chain. Its deadline is one day after certified fixture deployment. The equivalent signed Geth 1.17.11 calls run sequentially under Prague and BPO2. Each reference call starts from the previous allocation so contract state and signer nonces persist.

| Certified time | Contract outcome | Required slot zero | Required committed logs | Message gas |
| --- | --- | --- | --- | --- |
| D − 1 | Early revert with word 2 | Unset | 0 | 23,179 |
| D | Early revert with word 2 | Unset | 0 | 23,179 |
| D + 1 | Success with word 1 | 1 | 1 | 23,172 |
| D + 2 | Duplicate revert with word 3 | 1 | 0 | 2,132 |

The contract tentatively writes the slot and emits the log before evaluating the deadline. The two early calls must roll back both effects and keep their revert data. The duplicate path checks the existing slot and refuses to repeat the effect. Each submitted native transaction consumes one signer nonce and charges the measured execution gas plus the three-TEST base fee. The fee collector must receive the identical amount and total native supply must be conserved. [EIP-140](https://eips.ethereum.org/EIPS/eip-140)

The fixture uses synthetic certified timestamps and common administrative control over disposable validator keys. This check covers a minimal contract’s deadline and revert semantics. The original AGIJobManager real-clock campaign, full Fusaka conformance, production security and cross-host operation retain separate acceptance decisions.

Use the [pinned Geth and Prague setup](PRAGUE-V5-GETH-CONTEXT.md). The command generates public genesis and bounded native seals, reopens the emitted files for keyless replay and stores both Geth references’ transaction inputs, post-state allocations, receipts and raw opcode traces. The two early traces must show the write and log executing before the revert. The duplicate trace must show neither operation.

```sh
python -m qualification.superiority.prague_v5_deadline \
  --geth-evm /path/to/evm \
  --geth-protocol-params /path/to/protocol_params.go \
  --source "$(git rev-parse HEAD)" \
  --output /path/to/new-evidence-directory
```

The `--source` value identifies the measured runtime revision. The disposable signatures and checkpoint identities vary on fresh runs. The outcome vector, complete message gas and exact contract-level effects must reproduce.

## Reproduction en français

Utilisez les dépendances Prague et les fichiers Geth 1.17.11 épinglés dans le guide associé. Exécutez la commande pour vérifier, sur le même contrat, les refus à D − 1 et D, le succès à D + 1 et le refus du doublon à D + 2. Les refus précoces annulent l’écriture et l’événement tout en conservant les données de retour. Comparez les reçus, les traces et les états dans le répertoire produit. Les timestamps de ce scénario sont synthétiques. Le règlement réel d’AGIJobManager reste une qualification distincte.
