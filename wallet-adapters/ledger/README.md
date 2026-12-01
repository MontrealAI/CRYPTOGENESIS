# SOVEREIGN Wallet Ledger integration

The Python SDK exposes `cryptogenesis.ledger_adapter.LedgerTranscriptAdapter`. Supply a blocking APDU exchange for the explicitly selected device. Use the adapter as the callback to `wallet_sdk.sign_with_device`. The SDK checks the exact enrolled key, the signature and the signed receipt.

| Instruction | Purpose | Data |
| --- | --- | --- |
| `E0 10` | Device capabilities | Canonical JSON with `schema=cryptogenesis.wallet.ledger-transcript.v1`, `suites` and `device_review=true` |
| `E0 11` | Begin review | Four-byte big-endian payload length, then SHA-256 of exact payload. Position zero for signature or one for receipt. |
| `E0 12` | Write | 220-byte maximum chunks. The two position bytes encode the zero-based chunk index. |
| `E0 13` | Confirm on device | Position binds the stage. On approval return a four-byte signature length. |
| `E0 14` | Read | Read exact signature chunks by index. All successful commands end in `9000`. |

The request binds the canonical transaction, witness anchor and detached wallet transcript. The device must independently validate the association between the displayed operation and the signed message. It must display the network, account, destination, amount, fee, expiry and any credential fingerprint, with an explicit on-device approval for the exact request. The receipt stage must remain bound to the enrolled key and the approved signature stage. It must never sign arbitrary host-provided bytes.

The host transport is verified with real disposable signatures in a controlled APDU fixture. Completing a device app requires choosing a supported Ledger target, verifying the secure element has a reviewed implementation of the needed SOVEREIGN suite, implementing device-side review and key handling, and qualifying the software on the actual physical target. Device app publication requires the vendor review and authorized release process. [Ledger app requirements](https://developers.ledger.com/docs/device-app/integration/requirements/cryptography) · [Submission guide](https://developers.ledger.com/docs/device-app/submission-process/process)
