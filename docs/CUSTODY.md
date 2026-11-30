# Offline account custody

The offline workflow supports account registration, transfers, rotation, recovery enrollment, recovery and recovery revocation. The coordinator prepares a public intent. Each signer holds a separate key file. The combiner receives only signed fragments and produces the same account transaction envelope accepted by the existing ledger. Validator votes and governance approvals stay in their respective roles.

## Trust and operator roles

1. Obtain the full dual-hash genesis commitment and exact terminal block commitment over independently authenticated channels. Replay the archive against both. An archive can describe its own tip, so a tip copied from the archive does not establish provenance or freshness.
2. Review the account, recipient, integer amount, nonce, policy version, expiry height and any new public keys on a trusted offline device. Confirm the request ID through a separately authenticated human approval channel. A signer needs the same pinned archive and approved request ID. An offline tool cannot infer which independently trusted tip is current.
3. Sign on separate offline devices using one wallet file per signature family. Keep spending keys and prepared recovery keys under separate custody. Distribute a sufficient number of distinct eligible family keys and their backups among separate operators or failure domains. Generate the keys independently. Splitting an existing pooled file still leaves any copies of that original file as a shared compromise risk.
4. Combine the signed fragments and submit the standard envelope from the online coordinator. The combiner verifies each ledger signature and a separate receipt binding the same signature, purpose and algorithm to the approved request ID. It then runs the ledger's authorization, proof, expiry and balance checks against the pinned state. Nodes repeat their normal checks against the current state. A competing transaction can make a prepared request stale.

For a prepared recovery transaction, use `--purpose authorize` with the enrolled recovery keys, and `--purpose proof` with each replacement key. Enrollment uses the current spending policy to authorize and requires every proposed recovery key to prove possession. The account identifier stays the same. Recovery credentials are consumed on successful recovery. A spending rotation clears the prepared policy, so enroll new recovery credentials after migration.

## Test transfer

Generate wallets on their respective signers using `keygen --algorithm NAME --output FILE` and register the public keys with the account before attempting a transfer. Wallet files belong on the signers. The archive, request and fragments can be transferred as public protocol artifacts with ordinary confidentiality precautions for business data.

The example assumes `alice` already holds a valueless balance, `bob` is registered, the requisite test wallets are separately held, and `CHAIN`, `TIP` and `APPROVED_REQUEST` come from the appropriate independently authenticated channels.

```sh
printf '%s\n' '{"to":"bob","amount":7}' > intent.json
python -m cryptogenesis.custody prepare --archive ledger.jsonl \
  --expected-chain-id "$CHAIN" --expected-tip "$TIP" --kind transfer \
  --actor alice --payload intent.json --output request.json
python -m cryptogenesis.custody inspect --archive ledger.jsonl \
  --expected-chain-id "$CHAIN" --expected-tip "$TIP" --request request.json

# Signer A executes only this signing command.
python -m cryptogenesis.custody sign --archive ledger.jsonl \
  --expected-chain-id "$CHAIN" --expected-tip "$TIP" --request request.json \
  --approved-request "$APPROVED_REQUEST" --wallet alice.ed25519.wallet.json \
  --algorithm ed25519 --output alice.ed25519.fragment.json

# Signer B executes only this signing command.
python -m cryptogenesis.custody sign --archive ledger.jsonl \
  --expected-chain-id "$CHAIN" --expected-tip "$TIP" --request request.json \
  --approved-request "$APPROVED_REQUEST" --wallet alice.mldsa.wallet.json \
  --algorithm ml-dsa-65 --output alice.mldsa.fragment.json

python -m cryptogenesis.custody combine --archive ledger.jsonl \
  --expected-chain-id "$CHAIN" --expected-tip "$TIP" --request request.json \
  --approved-request "$APPROVED_REQUEST" \
  --fragment alice.ed25519.fragment.json --fragment alice.mldsa.fragment.json \
  --output transaction.json
python -m cryptogenesis submit --directory runs/operator --transaction transaction.json
```

The archive head is an offline authorization and receipt anchor. It does not change the existing consensus transaction format. Once signed, the transaction can remain valid through its block-height expiry as long as its current chain, nonce, policy and other ledger conditions still match. Preserve the exact returned envelope during retry. If intent or state changes, prepare and independently approve a fresh request.

## Backup and rehearsal

```sh
python -m cryptogenesis.custody backup --wallet alice.ed25519.wallet.json \
  --output alice.ed25519.encrypted.json
python -m cryptogenesis.custody restore --backup alice.ed25519.encrypted.json \
  --output alice.ed25519.rehearsal.wallet.json
```

The backup profile uses libsodium Argon2id v1.3 with three passes and 256 MiB of memory, a fresh 128-bit salt, and XChaCha20-Poly1305 with a fresh 192-bit nonce and an authenticated format header. Restore rejects unsupported or inflated parameter profiles before running the KDF. Both commands prompt for the passphrase through a local terminal. Every output is written with mode `0600` and the destination must be new. Restore authenticates the backup and checks each public and private key association before writing a wallet. Choose a strong and independently retained passphrase. Encryption does not grant on-chain recovery rights. Keep independent copies and rehearse recovery from the actual removable media and keys, with valueless assets.

The local Sign and Restore paths use software PEM custody. OpenSSL handles signature primitives and writes an ephemeral private key file in a mode-restricted temporary directory. Python manages passphrase and key objects in memory, so the tool provides no complete memory erasure guarantee. Restoration writes a plaintext private wallet. Institutional deployment still requires separately qualified non-exportable key devices, custody ceremony and attestation, display and intent review, chain-specific active algorithm support, independent review, and recovery rehearsal across operational failure domains. Neither a passphrase nor a restored file replaces quorum or grants administrator control.

Primary algorithm references are the [libsodium password derivation API](https://doc.libsodium.org/password_hashing/default_phf) and the [XChaCha20-Poly1305 API](https://doc.libsodium.org/secret-key_cryptography/aead/chacha20-poly1305/xchacha20-poly1305_construction).

## Exploitation hors ligne

Utilisez des signataires séparés, chacun avec une seule clé de famille. Vérifiez les engagements de genèse et du dernier bloc par un canal indépendant. Examinez la transaction et approuvez son identifiant avant de signer. Assemblez uniquement les fragments publics sur le coordinateur, qui soumet ensuite l'enveloppe normale à la chaîne.

Pour une récupération préparée, utilisez `--purpose authorize` avec les clés de récupération déjà inscrites et `--purpose proof` avec chacune des nouvelles clés. L'identité du compte est conservée. Les sauvegardes chiffrées exigent une phrase secrète saisie localement. `restore` écrit un nouveau fichier privé en clair et ne remplace jamais un fichier existant. Répétez la récupération avec des actifs sans valeur avant tout usage institutionnel.
