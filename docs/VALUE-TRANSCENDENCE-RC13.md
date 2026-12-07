# VALUE TRANSCENDENCE Ω on installed RC.13

[Français](#français) · [Signed evidence archive](https://github.com/MontrealAI/CRYPTOGENESIS/tree/e774ecb600ad1b01e26dfa4d3a5cf739c2d74570/docs/evidence/value-transcendence/rc13-installed) · [Issue #82](https://github.com/MontrealAI/CRYPTOGENESIS/issues/82) · [Immutable RC.13](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.13)

A fresh run of the registered signed OpenZeppelin 5.6.1 ERC-4626 TEST fixture passed on the published RC.13 wheel using stock EELS Prague. The pinned Geth 1.17.11 reference matched all 14 application operations. A separate verifier replayed 19 native certificates and all 14 receipts without access to signing keys. All 13 terminal accounting observations equal the original RC.11 fixture.

| Observation | Exact outcome |
| --- | --- |
| Funding transfer | 128 quintillion mock units, 128000000000000000000000000 atoms at six decimals |
| Authorized delegated withdrawal | 15 quadrillion mock units, 15000000000000000000000 atoms |
| Next withdrawal | Refused for insufficient delegated shares |
| Reserve | One mock token atom after both owners redeemed all shares |
| Conservation | 1280000000000000000000000000 contract asset atoms and 150260000 native TEST atoms |

The fixture uses disposable accounts under one administration. The portable native archive contains signed certificates for another verifier to check. The native scalar still caps at 9223372036854775807 atoms, and this fixture exercises Ethereum contract quantities under native authorization. The test asset's six-decimal unit is distinct from native TEST and the proposed SOV denomination.

## Reproduce

Authenticate the downloaded wheel using the immutable RC.13 signed manifest and the source `8aa36391db8cadd0fc80e74527261f6de66e31f9`. Install it in a fresh Linux x86-64 Python 3.12 environment with the hash-pinned `qualification/revm_prague_reader/linux-x86_64-cp312.lock.txt`. Use the verified OpenSSL 3.5+ shared library from your host. Copy the repository's Solidity toolchain lock to an isolated directory and run `npm ci --ignore-scripts` there. Obtain Geth 1.17.11 as selected by the registered protocol, and check out OpenZeppelin Contracts at `5fd1781b1454fd1ef8e722282f86f9293cacf256`.

Stage only `qualification/erc4626_portability/` under a separate `driver/qualification/` directory. This selects the qualification code while leaving the wallet, ledger, cryptographic and EVM code in the installed wheel.

```sh
launch='import sys,runpy,qualification; qualification.__path__=[sys.argv.pop(1),*qualification.__path__]; runpy.run_module("qualification.erc4626_portability.installed_wide_value",run_name="__main__")'
"$vault_python" -I -B -c "$launch" "$driver/qualification" \
  --wheel "$vault_wheel" --libcrypto "$vault_libcrypto" produce \
  --toolchain "$toolchain" --upstream "$openzeppelin" --geth "$geth" --output "$work/vault"
"$vault_python" -I -B -c "$launch" "$driver/qualification" \
  --wheel "$vault_wheel" --libcrypto "$vault_libcrypto" verify \
  --output "$work/vault" --result "$work/readback" --production-sha256 "$trusted_production_sha256"
```

For the published archive select production digest `70a8f2f2ba530f5d444a745d6f63de36ead321c8df938241d0bfd98a282e1734` and use its extracted `vault/` as the input to `verify`. A fresh producer prints a different report digest because it generates new credentials and signed checkpoints. Select the report digest from a separately trusted source before any cold verification.

## Parallel qualifications

- **Programmable productive assets.** The installed wheel certified seven operations for an Ω Asset, including offering and accepting an operating licence, exercising it, transferring ownership, and revoking it under the successor owner. Replay and state restoration matched. The 22 installed-wallet tests also exercised priced licences, exact fee separation, metered use, escrow refund, signed lot payment, and replay.
- **Fine-grained quantities.** The original typed uint256 candidate from `a80d79f77259cdc49e3f90ee01c2f8e767834cf3` passed its four focused tests against the RC.13 codec. Its two-level prefunded arithmetic check reconciles the parent and child amounts, a one-atom fee, a rounding reserve and a 257-bit gross-flow total across two bounded segments. This code operates in qualification. Its claims are neither SOV nor transferable through the native ledger.
- **Domain settlement.** The installed wheel replayed the existing signed Stellar history and its 23 refusal checks. One prefunded lot paid, one returned to its sponsor, and one remained held. The wide accounting example has two allocation levels. Signed multi-level delegation, independently operated domains and fractional settlement still need a combined qualification.

Future paid outcomes should bind the parties, entitlement and measured delivery to signed terms before accounting for final payment. The acceptance receipt should disclose gross collections, refunds, fees, operating and acquisition costs, outstanding obligations, retained rights and net realized value in their actual units. The TEST fixture establishes technical settlement, with no commercial revenue.

## Français

Le portefeuille RC.13 installé a reproduit le scénario ERC-4626 signé avec EELS Prague. La référence Geth 1.17.11 a confirmé les 14 résultats applicatifs. Un second processus a rejoué les 19 certificats natifs et les 14 reçus sans clés. Le transfert initial a porté sur 128 × 10¹⁸ jetons d’essai et le retrait délégué sur 15 × 10¹⁵. Le retrait suivant a été refusé. Toutes les parts ont été rachetées. Le coffre a conservé une unité atomique d’arrondi, et le total de la monnaie native est demeuré à 150260000 unités atomiques TEST.

Les vérifications complémentaires ont exercé les droits et les licences Ω Asset, les règlements d’utilisation et les lots Stellar. Le candidat uint256 conserve exactement les montants dans un exemple d’allocation préfinancée à deux niveaux et calcule le volume brut sur plusieurs segments. La délégation signée à plusieurs niveaux et l’exploitation par des domaines sous administrations indépendantes restent à qualifier. Les comptes et les actifs du scénario sont sans valeur financière.
