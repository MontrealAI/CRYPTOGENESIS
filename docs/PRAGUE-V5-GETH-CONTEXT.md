# Governed Prague V5 context comparison

This disposable valueless campaign runs the same contract message through governed native Prague V5 and Geth 1.17.11 under its Prague and BPO2 rules. It compares block-number, timestamp and chain-identity opcodes, transient storage, memory copy, persistent storage, contract nonce and balance, return data, logs and message gas. Native certification advances one height across a simulated 86,400-second interval. The separately reported historical replay uses the published fixture genesis and seals without signing keys.

The comparison applies to a single ordinary empty-calldata, zero-value contract invocation. Native deployment uses a signed dual-PQ transaction through five governed execution profiles. Geth starts with the matching deployed runtime at the resulting address and signs a disposable legacy transaction locally. The two systems retain their respective authorization, fee and commitment rules. Geth includes 21,000 units of envelope intrinsic gas outside the compared message. The trace and receipt independently disclose the gas boundary. The three successful cases must charge exactly 111,886 units of message gas. A shifted timestamp must change exactly the timestamp storage word. Cold access to address zero must add 2,500 gas and preserve the observed effects. [EIP-3651](https://eips.ethereum.org/EIPS/eip-3651)

The Geth fixtures load the original four system contracts from the pinned protocol parameters. The generated fixture chain chooses an ID within the signed range of the Geth 1.17.11 command-line flag. Full Fusaka compatibility, blob operation, physical elapsed-time qualification, operator independence and real-value operation retain separate acceptance requirements. [Fusaka mainnet announcement](https://blog.ethereum.org/en/2025/11/06/fusaka-mainnet-announcement) · [Geth 1.17.11 protocol parameters](https://github.com/ethereum/go-ethereum/blob/v1.17.11/params/protocol_params.go)

Use the Linux amd64 `evm` binary from Geth 1.17.11, commit `8f1cb155`, and the raw `params/protocol_params.go` file from the same tag. Use Python 3.12 or later, the pinned Prague dependencies and a supported OpenSSL provider for ML-DSA-65 and SLH-DSA-SHA2-128f. The runner checks both Geth file digests before executing. Run from a checkout at the measured revision or from a checkout with only the qualification files added.

```sh
python -m pip install -e '.[prague]'
python -m qualification.superiority.prague_v5_context \
  --geth-evm /path/to/evm \
  --geth-protocol-params /path/to/protocol_params.go \
  --source "$(git rev-parse HEAD)" \
  --output /path/to/new-evidence-directory
```

The output includes native public genesis and seals, Geth input files, post-state allocations, receipts, opcode traces and each decision in `result.json`. Fresh fixture signing changes native keys, derived coordinates and commitments. The specified relative effects and gas targets stay fixed.

## Reproduction en français

Installez les dépendances Prague et utilisez le binaire Linux amd64 `evm` de Geth 1.17.11 ainsi que le fichier brut `params/protocol_params.go` de la même version. La commande ci-dessus vérifie leurs empreintes et génère un historique natif public à partir de signatures postquantiques de qualification. Les journaux Geth et `result.json` consignent les lectures du numéro de bloc et de l’heure, les effets de stockage, les événements et le gaz. Le déplacement temporel de ce scénario est simulé. Le règlement à échéance réelle et la compatibilité intégrale avec Fusaka conservent leurs décisions d’acceptation distinctes.
