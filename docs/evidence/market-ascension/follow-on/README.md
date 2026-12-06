# Direct SPL TEST recovery and Ethereum storage proofs

## Direct SPL round trip

Three signed transactions executed under the SPL Token and Memo programs in LiteSVM. The source holder moved `765432` raw six-decimal TEST units to a separately controlled token account. The signed memo bound the native settlement contract and route. The RC.12 candidate certified six destination actions across eleven native blocks, including the claim, burn, completed return and duplicate-confirmation refusal. Both sides replayed without signing keys. The source holder recovered the starting `4000000` raw TEST units and both escrows finished at zero. [Verification receipt](direct-spl-local-verification.json)

The source was an isolated Solana execution runtime. It required no Ethereum account or transaction. Public Solana Devnet consensus, route custody, and fee provisioning remain open. Both tested Agave validators failed to start in the available sandbox because it lacks `io_uring` support.

Use a clean RC.12 Python 3.12 environment with the bridge qualification dependencies and a separate Python environment installed from `qualification/sovereign_exchange/spl-linux-x86_64-cp312.lock.txt`. Stage `qualification/sovereign_exchange` and `qualification/erc4626_portability` beside the installed qualifications modules. The driver accepts `--receipt-sha256` with an existing archive for keyless replay. The signed transactions and native certificates are in the standalone evidence bundle. [Round-trip source](../../../../qualification/sovereign_exchange/spl_local_roundtrip.py)

## Ethereum accounting snapshot

At block 26,573,603, the account and storage proofs returned the official supply of `68362951948693001000000001` raw eighteen-decimal units and the vault’s interim balance of `68363013627693` raw six-decimal units. The official supply matches recorded gross issuance less the recorded burn. The interim balance matches the recorded deposits less the observed administrative withdrawal. The compiler-derived layouts were checked against the deployed token runtime bytes.

The interim proxy’s beacon pointer has a storage witness. The final beacon getter resolved to the same token implementation through two RPC providers at the selected block. The available source for the beacon logic failed exact bytecode reproduction and the getter therefore retains its observed-view classification. Independent consensus finality, the Solana/deBridge backing chain, and user redemption rights remain open. [Storage verification](ethereum-storage-verification.json)

```sh
folder=docs/evidence/market-ascension/follow-on
gzip -dc "$folder/ethereum-storage-proof.json.gz" > "$folder/ethereum-storage-proof.json"
python -m qualification.sovereign_exchange.verify_agialpha_storage "$folder/ethereum-storage-proof.json" \
  --block-hash 0xe5362b6e0d521ed93b7980d8b7a07503935256d66883dedee3e48070605a50a8 \
  --state-root 0xead65ed78205efeb0bd1bffeab81084f05e6822368ad237e000ac07818e9e45f \
  --evidence-sha256 dfd744c909180e7af2ec4e9d81259389210034cda7983084e8678d80306f1ea3
```

## Français

L’essai local SPL a signé trois transactions sources et six opérations natives, scellées dans onze blocs RC.12. Le rachat a restitué les `765432` unités brutes TEST. Le rejeu sans clé a reproduit les opérations et les soldes. La qualification de Solana Devnet demeure ouverte.

Les preuves d’état Ethereum attestent l’offre officielle et le solde intérimaire détenu par le coffre au bloc 26 573 603. Les valeurs concordent avec les événements réconciliés. La résolution finale du contrat beacon demeure une observation RPC concordante. La couverture intégrale de deBridge et les droits de rachat restent à établir.
