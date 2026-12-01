# SOVEREIGN Wallet Review Snap

Run `npm run build && npm test` from this directory with Node 20 or newer. Run `npm pack` to produce the development distribution package. The build takes the exact preview handler and writes a bundle and manifest with the authenticated bundle checksum.

The Snap accepts only dapp RPC calls to `sovereign_describe` and `sovereign_preview`. Pass `actor`, `amount`, `approval`, `fee`, `operation`, `recipient` and `tip` from the native wallet's review record. Amounts and fees are exact decimal strings, with `null` where an amount does not apply. Use `wallet_invokeSnap` only after the user explicitly selects the installed Snap. The result has `verified: false`. Verify and approve the real request in the independently installed native wallet.

The package has no seed, key, transaction-submission or network permission. Local packaging and interface verification are available. MetaMask runtime qualification, npm publication under the organization namespace and distribution review require the corresponding vendor access and owner authorization.
