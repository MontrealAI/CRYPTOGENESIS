# SOVEREIGN KEY Ω — ONE · Combined TEST qualification

This exact-source integration combines the disjoint changes from PR #106 at `50e966d854dffa0d8cdf4d1dca4aab2e5daa7964` and PR #107 at `56ea7f19844ab85e92d52b4a3bceeec0230cd008`. Their common base is `5e01c98d3feb7ef165636cd21ea4bd31ea130e21`. Neither source branch is modified. The integration is a draft candidate and is not a new released wallet.

The focused campaign uses disposable BIP-39 phrases and an optional secret, the current memory-backend candidate, native Compute account registration, current wallet APIs, two independent signature families and signed native certificates. It exercises sponsorship, a network-bound receiving address, certified funding, independent recovery enrollment, destruction of the original test vault directory, restoration in a fresh local vault from words and secret, refusal of incorrect secrets and recovery-key spending, governed recovery, another clean local vault restoration, unchanged receiving identity, receiving and spending after rotation, missing-signature refusal, exact native balance reconciliation and keyless replay. Retain only public evidence. This is an in-process signed certificate and wallet API test, not separate physical hardware or live validator commissioning. The separate exact-head mnemonic and address workflows retain their existing installed and browser campaigns.

The same mnemonic is not an Ethereum EOA and the 0x projection is not a standalone payment destination. A full chain-bound reference is mandatory. Both native private keys are recoverable from one master secret in this proposed personal-custody mode; independently controlled recovery/custody options remain valuable. The current mnemonic implementation uses the OpenSSL SLH-DSA test-only seed interface and remains TEST-only. No claims of commercial readiness, production cryptographic approval, complete hardware custody, live operation or worldwide superiority are made. Existing wallet recovery and RC.12 are preserved.

## Clean installed recovery and payment

Run the installed campaign with the exact integrated wallet wheel and the pinned Wasmtime wheel. It uses two separate wheel installations and four isolated mTLS validators. The French wallet copies the same chain-bound address before and after recovery. The first installation's QR credits the account after governed recovery, and the recovered credentials sign a new QR payment. The resolver and Send reject a bare alias, an address for a different chain and a mismatched account. The run retains only public genesis data, certified blocks and a receipt.

```bash
python -m qualification.sovereign_key_recovery.public_payment_journey ./receipt-history \
  --wheel "$EXACT_WALLET_WHEEL" --compute-wheel "$PINNED_WASMTIME_WHEEL" \
  --libcrypto "$LIBCRYPTO" --chromium "$CHROMIUM" \
  --source "$WALLET_SOURCE_SHA" --output ./receipt-history/journey.json
```

## Français

Qualification combinée des deux révisions candidates. Les 24 mots et le secret facultatif permettent de retrouver les clés du compte TEST; l'identifiant 0x et l'adresse complète restent liés au même compte après une récupération gouvernée. Le test utilise des certificats natifs signés et vérifie la conservation de la monnaie. Il ne constitue pas une qualification d'appareil physique ni une activation financière. Le protocole et les versions de production restent inchangés.

L’essai sur des installations distinctes vérifie aussi le code QR du portefeuille en français. Un paiement vers le code QR d’origine est certifié après la récupération, puis le portefeuille restauré signe une nouvelle dépense.
