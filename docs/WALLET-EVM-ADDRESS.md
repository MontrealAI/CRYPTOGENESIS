# SOVEREIGN KEY Ω — native EVM-style identifiers

**The native identity and authority remain unchanged.** This candidate presents the existing 20-byte native Compute account projection in ERC-55 mixed-case hexadecimal. It does not derive an Ethereum EOA from PQ public keys, add a truncated hash, change a consensus rule, or make a classical signature sufficient.

## Identity and payment boundaries

- The existing native EVM namespace is the 12-byte reserved prefix followed by the certified eight-byte Compute identity. The native account mapping and the reserved namespace are existing protocol invariants. The wallet checks the current account, unique identity, and absence of an overlapping EVM record. Profiles without a certified Compute identity retain the existing native address only.
- The **primary payment address** and QR remain the complete `sovereign:v1:<full chain identity>:<native account>` URI. A secondary, explicitly labeled 0x identifier is for compatibility reference only. It has no copy/payment button; it is not an Ethereum deposit address. A bare 20-byte hex string is refused by wallet recipient parsing. A legacy native account name that happens to be hex remains usable through the full native URI.
- Both the display and structured reference are derived from the same locally verified ledger. The structured reference binds the full dual chain commitment, native ID, URI and exact ERC-55 spelling. Resolve only by recomputing against the independently verified selected chain. Identical raw 0x strings can exist on separate chains. ERC-55 is typo detection, not chain authentication, ownership proof, or protection against a malicious counterparty replacing an entire payment request.
- No new registry, permission, balance, private key, address allocation, RPC write interface or alias-only transfer path. Native transfer preparation and signing remain unchanged after resolution. Existing native account IDs survive key rotation. Continue verifying intended recipient and network before signing. Do not transfer assets from Ethereum to the 0x identifier; use qualified bridge routes.

## Standards and qualification

ERC-55: https://eips.ethereum.org/EIPS/eip-55 . Use the selected OpenSSL default-provider KECCAK-256 implementation (not standardized SHA3-256); no additional wallet dependency. Local qualification of the exact new module reproduced all eight published vectors using OpenSSL 3.5.5 through both CLI and the in-memory EVP API (16 matching outputs and 10 invalid-input refusals). Hosted tests cover full native resolution, same alias on different networks, collision refusal, legacy URI compatibility, dual-signature transfer certification and rotation. Hosted results and browser/platform qualification must be obtained before integration and release.

This is a proposed post-RC.12 change. RC.12, live validators, native financial authority, PR #106's mnemonic candidate and its derivation profile remain unchanged. Do not claim MetaMask raw transaction support, globally unique Ethereum addresses, bare 0x transfer support, physical hardware qualification or mnemonic account discovery from this work. No assertion that external wallets can prevent users from manually copying a displayed identifier onto a different network.

## Français

L’identifiant de compatibilité 0x reprend l’espace natif Compute existant et utilise la somme de contrôle ERC-55. L’adresse de paiement et le code QR conservent intégralement l’identité du réseau et du compte natif. Une adresse 0x seule est refusée; elle ne constitue ni une adresse de dépôt Ethereum ni une autorisation de dépense. Aucune modification des signatures postquantiques, de l’état économique ou du consensus. L’identifiant reste stable lors d’une rotation certifiée. La qualification et la publication restent distinctes de la version RC.12.

## Successor payment experience

The primary Receive action on certified Compute networks copies the canonical native destination `sovereign:pay-native:v1:<full chain ID>:<ERC-55 identifier>:<native account>`. Its QR carries identical text. The identifier is displayed separately; the original native address and QR remain in the API, with a legacy-copy option in the interface. Scan resolution checks the full chain and both account identifiers before populating Send. No amount, routing URL, executable request or authority is embedded. Native signing and transaction bytes remain unchanged. The format is not an Ethereum deposit address. Users must independently confirm the intended recipient. The new candidate remains subject to hosted, browser and historical replay qualification.

## Exact installed reader qualification

The PR #105 successful STELLAR receipt artifact (run 47720994444, artifact 16017746076) supplies the exact previous installed inventory. Its tree equals the merged main tree 64a2d6b1524df16c51bb2416bb9fe96f371ae25a. Recomputed the original producer, wallet selector and full closure before adding a distinct successor profile using the exact new Git source. The existing source-integrity checks and all old profiles remain. The successor also binds the new resolver and wallet HTML/JavaScript. Altered resolver or presentation assets must be refused. This enrollment is a candidate for hosted historical replay, not a claim that the new historical replay has already passed.

The dedicated campaign adds a real local Chromium wallet journey for clipboard, QR save/decode, native recipient review and stale receive-display clearing. A separate signed test exercises the new payment reference after actual certified key rotation, refuses missing native signatures and verifies settlement. No production accounts or funds are used.
