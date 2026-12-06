# Direct SPL TEST recovery and Ethereum storage proofs

## Direct SPL round trip

Three signed transactions executed under the SPL Token and Memo programs in LiteSVM. The source holder moved `765432` raw six-decimal TEST units to a separately controlled token account. The signed memo bound the native settlement contract and route. The RC.12 candidate certified six destination actions across eleven native blocks, including the claim, burn, completed return and duplicate-confirmation refusal. Both sides replayed without signing keys. The source holder recovered the starting `4000000` raw TEST units and both escrows finished at zero. [Verification receipt](direct-spl-local-verification.json)

The source was an isolated Solana execution runtime. It required no Ethereum account or transaction. Public Solana Devnet consensus, route custody, and fee provisioning remain open. Both tested Agave validators failed to start in the available sandbox because it lacks `io_uring` support.

Keyless replay checks the exact test scope and receipt order. The signed deposit memo binds the native recipient, and the signed return memo binds its exact redemption claim. The association controls in the hosted archive exercise a different expected recipient, a different settlement, a duplicate receipt and an unsupported scope.

Use a clean RC.12 Python 3.12 environment with the bridge qualification dependencies and a separate Python environment installed from `qualification/sovereign_exchange/spl-linux-x86_64-cp312.lock.txt`. Stage `qualification/sovereign_exchange` and `qualification/erc4626_portability` beside the installed qualifications modules. The driver accepts `--receipt-sha256` with an existing archive for keyless replay. The signed transactions and native certificates are in the standalone evidence bundle. [Round-trip source](../../../../qualification/sovereign_exchange/spl_local_roundtrip.py)

## Ethereum accounting snapshot

At block 26,573,603, the account and storage proofs returned the official supply of `68362951948693001000000001` raw eighteen-decimal units and the vault’s interim balance of `68363013627693` raw six-decimal units. The official supply matches recorded gross issuance less the recorded burn. The interim balance matches the recorded deposits less the observed administrative withdrawal. The compiler-derived layouts were checked against the deployed token runtime bytes.

The interim proxy’s beacon pointer has a storage witness. The first reconstruction of the beacon logic failed an exact bytecode comparison. The difference was confined to the 53-byte Solidity metadata trailer. The full executable bytes, including the reconciled deployed immutable address, now match the authenticated contract code. The supplemental account and storage proofs establish the beacon implementation and deBridge gateway pointers at the same state root. Geth independently executed both getter calls using the proved state, checked every storage read, and reproduced both values. Independent consensus finality, the Solana/deBridge backing chain, and user redemption rights remain open. [Original storage verification](ethereum-storage-verification.json) · [Beacon proof replay](ethereum-debridge-beacon-replay.json)

```sh
folder=docs/evidence/market-ascension/follow-on
gzip -dc "$folder/ethereum-storage-proof.json.gz" > "$folder/ethereum-storage-proof.json"
python -m qualification.sovereign_exchange.verify_agialpha_storage "$folder/ethereum-storage-proof.json" \
  --block-hash 0xe5362b6e0d521ed93b7980d8b7a07503935256d66883dedee3e48070605a50a8 \
  --state-root 0xead65ed78205efeb0bd1bffeab81084f05e6822368ad237e000ac07818e9e45f \
  --evidence-sha256 dfd744c909180e7af2ec4e9d81259389210034cda7983084e8678d80306f1ea3
```

The supplemental verifier uses the deployed source metadata for `0x4c7ca8fcffe77281a8b81d4580cff8257d785491`, the pinned Solidity 0.8.7 compiler and the pinned Geth 1.17.11 binary. Its source input, contract code, execution block and state root are checked explicitly. The repository carries the state proof and replay receipt alongside the verifier. [Source metadata](https://eth.blockscout.com/api/v2/smart-contracts/0x4c7ca8fcffe77281a8b81d4580cff8257d785491)

```sh
gzip -dc "$folder/ethereum-debridge-beacon-proof.json.gz" > "$folder/ethereum-debridge-beacon-proof.json"
python -m qualification.sovereign_exchange.verify_agialpha_beacon \
  "$folder/ethereum-storage-proof.json" beacon-source.json ./solc-0.8.7 \
  "$folder/ethereum-debridge-beacon-proof.json" --geth ./geth
```

At execution block 26,573,763, the authenticated deBridge gateway state maps interim Ethereum AGIALPHA to source chain identifier `7565164` and the original Solana mint `tWKHzXd5PRmxTF5cMfJkm2Ua3TcjwNNoSRUqx6Apump`. Geth replayed the deployed getter using the two proved accounts and all five storage reads. The earlier capture at block 26,573,603 reached an RPC proof-window limit. This receipt uses a fresh provider-corroborated anchor. It establishes the Ethereum-side registered asset identity. Solana escrow, historical liabilities and independent source finality remain open. [Gateway receipt](ethereum-debridge-origin-verified.json)

```sh
gzip -dc "$folder/ethereum-debridge-origin-proof.json.gz" > "$folder/ethereum-debridge-origin-proof.json"
python -m qualification.sovereign_exchange.verify_debridge_origin \
  "$folder/ethereum-debridge-origin-observed.json" "$folder/ethereum-debridge-origin-proof.json" ./geth \
  --block-hash 0xa7b4252e0321b96686f889b35d2372db4c3143b3bb299787bee84e81be70c110 \
  --state-root 0x0608fe6e7b489ac36237c5b53d3a0aabc75e2424b0a1ea0bff37e7cc5224ac5f
```

## Français

L’essai local SPL a signé trois transactions sources et six opérations natives, scellées dans onze blocs RC.12. Le rachat a restitué les `765432` unités brutes TEST. Le rejeu sans clé a reproduit les opérations et les soldes. La qualification de Solana Devnet demeure ouverte.

Les preuves d’état Ethereum attestent l’offre officielle et le solde intérimaire détenu par le coffre au bloc 26 573 603. Les valeurs concordent avec les événements réconciliés. Après vérification du code exécutable déployé, deux preuves de stockage supplémentaires confirment les adresses de l’implémentation et de la passerelle deBridge sous la même racine. Geth a reproduit localement les deux lectures à partir de l’état prouvé. La finalité indépendante du consensus, la couverture intégrale de deBridge et les droits de rachat restent à établir.

Au bloc 26 573 763, une preuve distincte établit que la passerelle deBridge sur Ethereum associe le jeton intermédiaire au mint Solana d’origine. Le rejeu Geth a utilisé l’état prouvé de deux comptes et vérifié les cinq lectures de stockage. La preuve laisse ouverts le séquestre Solana, les obligations historiques et la finalité indépendante des chaînes sources.
