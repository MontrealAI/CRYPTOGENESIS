# SOVEREIGN Wallet Review Snap

Run `npm run build && npm test` from this directory with Node 20 or newer. Run `npm pack` to produce the development distribution package. The build takes the exact preview handler and writes a bundle and manifest with the authenticated bundle checksum.

Use `sovereign_describe` for supported methods. For `sovereign_preview`, pass the native wallet's `actor`, `amount`, `approval`, `fee`, `operation`, `recipient` and `tip`. Amounts and fees are exact base-unit strings, with `null` where an amount does not apply. Use `wallet_invokeSnap` after the user explicitly selects the installed Snap.

For `sovereign_transfer_handoff`, pass `chain_id`, `actor`, `recipient`, `amount` and `fee`. Save the returned `proposal` text with the returned filename. In SOVEREIGN Ω Wallet, choose the sending account, open **Send → Import a transfer proposal**, and load the file. The wallet checks the network, sender and exact fee against its own verified state and rebuilds the transfer. Check the recipient and amount with the intended counterparty before explicitly signing and submitting in the wallet.

The RPC returns `verified: false` in both cases. The Snap has no seed, key, transaction-submission or network permission. Local packaging and interface verification are available. MetaMask runtime qualification, npm publication under the organization namespace and distribution review require the corresponding vendor access and owner authorization.
