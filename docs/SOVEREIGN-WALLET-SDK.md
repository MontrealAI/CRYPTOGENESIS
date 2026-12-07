# SOVEREIGN Ω Wallet SDK and integration protocol

Use `cryptogenesis.wallet_sdk` from the pinned source or wheel. The installer isolates the runtime from other Python packages. Applications can use the SDK without MetaMask, Ledger, hosted accounts or an extension registry.

| Operation | Interface |
| --- | --- |
| Generate and restore user keys | `Vault.create(name, passphrase)`, `Vault.extract(name)`, `Vault.restore(name, ciphertext, passphrase)` |
| Share an active address | `address(chain_id, account)` creates `sovereign:v1:<dual-chain-id>:<account>`. `recipient(value, chain_id)` checks the full chain binding before parsing an address. |
| Enroll by sponsorship | `receive_card` and `inspect_receive` bind the exact chain, account and public policy. The applicant and sponsor review the same request and sign their own roles. |
| Prepare a request | `prepare(verified_ledger, kind, actor, payload)` returns the unsigned request and its review fingerprint. Submit amounts as decimal strings at boundaries that cannot preserve signed 63-bit integers. |
| Review an application proposal | `prepare_transfer_handoff(verified_ledger, proposal, selected_account)` validates a public `cryptogenesis.wallet.transfer-handoff.v1` document. The fields are `schema`, `chain_id`, `actor`, `recipient`, `amount`, and `fee`. Amount and fee are exact decimal strings in base units. The SDK freshly prepares a review and requires the native fee to match. This operation uses public data. |
| Check an encrypted backup | `Vault.check_backup(encrypted, passphrase)` verifies the ciphertext and both standard native key pairs. It returns the public keys by algorithm and writes no vault. The desktop compares the verified keys with its pinned, current certified policy when an active account is selected. |
| Authorize locally | `Vault.prove` requires the vault passphrase, exact approval commitment, active ledger policy and explicit purpose. `assemble` verifies all signatures and proofs before returning the exact envelope and transaction ID. |
| Submit and retry | `Gateway.submit` sends the signed envelope to an explicitly selected HTTPS origin. The app stages the bytes before sending. `Gateway.receipt` reads a typed gateway report, which must be independently verified before acceptance as final. |
| Verify and display activity | `certify` and `activity` consume an already certified block stream. Use `NativeHistory` or `Follower` to verify that stream. |
| Sign on a selected device | `sign_with_device` verifies both the transaction signature and detached receipt against the exact reviewed request and enrolled public key. |

## Network profile and public gateway

The profile fields are `schema`, `chain_id`, `genesis`, `witness_policy`, `witness_pin`, and `minimum_height`. The schema is `cryptogenesis.wallet.network.v1`. Use `cryptogenesis.wallet_network.profile_pin` to compute the independent profile commitment. Deliver the pin through a separately trusted channel. The profile does not choose the gateway or deliver authority to it.

The gateway provides `GET /v1/head`, `POST /v1/transactions`, `GET /v1/transactions/{id}` and `GET /v1/sync/{manifest,bundle,page/<digest>,seal/<height>}`. An archival gateway also provides `GET /v1/sync/body/<height>`. A synchronized wallet verifies the witness signatures, state-page commitments, each seal and the terminal tip. An expired witness checkpoint prevents new signatures until renewed. Renewal preserves the verified suffix. The wallet walks earlier bodies from the authenticated checkpoint through their exact `parent_hash` links. The returned `retained_from` field reports the earliest verified height. A typed gateway receipt declares the gateway's view.

## Release updates

The root policy `cryptogenesis.wallet.release-policy.v1` defines a minimum sequence, named public ML-DSA and SLH-DSA authorities and their threshold. Publish its pin separately. Each authority signs `cryptogenesis.wallet_update.message(manifest)` with both enrolled keys. The target manifest `cryptogenesis.wallet.release.v1` names the exact source commit, sequence, validity and installation package digest. The verifier checks the signed bytes, package size and retained sequence. Installation is explicit and separates per-version runtime files from user custody.

## Commercial integrations

The desktop file and QR transfer importers accept the same v1 JSON. QR text carries the unsigned document. Either transport can be supplied by an untrusted application, so the user checks the resulting native review before authorizing the transfer. [User guide in English and French](WALLET-BACKUP-AND-HANDOFF.md)

- [MetaMask Snap package](../wallet-adapters/metamask/) exposes an unverified exact-amount preview and creates unsigned transfer proposals for native authorization. Its manifest permits only dapp RPC. Entropy, network access and signing are outside its capability. Official distribution remains a vendor qualification path.
- [Ledger protocol](../wallet-adapters/ledger/) ships a tested host-side APDU encoder, chunk reader and interoperability vectors in the wallet tests. A qualifying device application needs the native signing schemes, independent secure-element review, correct on-device clear signing, and vendor approval. The native vault is available without this integration.

The local app uses Project Nayuki QR Code generator v1.8.0 and jsQR 1.4.0 with their upstream licenses, retained with the source. The embedded QR code reader and encoder run locally. The app loads no vendor scripts or wallet bridges from the network. [Wallet source license](WALLET-LICENCE.md)

## Portable native account proof

```python
from cryptogenesis.sdk import verify_balance_proof
from cryptogenesis.codec import loads

exported = loads(proof_file.read_bytes())
head = locally_verified_ledger
base_units = verify_balance_proof(exported, account="alice", chain_id=head.chain_id,
                                  height=head.height, tip=head.tip, state_root=head.state_commitment())
```

`base_units` is a decimal string. A tip or state root copied from the downloaded proof has no independent authority. The proof covers one account at one certified height. An archive client can call `WitnessedClient.supply()` to reconcile native custody against the fixed genesis allocation.
