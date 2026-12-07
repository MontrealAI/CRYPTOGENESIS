# SOVEREIGN KEY Ω — ONE · Recovery candidate

**24 words + your optional secret. No mandatory secret backup file.**

This source-only qualification increment preserves RC.12 and every legacy randomly generated wallet. It does not add a production wallet command or change any consensus rule. Never enter real recovery words into this candidate. The product target is the familiar BIP-39 recovery experience, not Ethereum address or signing compatibility.

## Specification under review

- 256 bits from a qualified CSPRNG, 8 checksum bits, 24 indices in the exact BIP-39 English list. Use BIP-39 NFKD, PBKDF2-HMAC-SHA512, 2048 iterations and salt `mnemonic` plus the exact optional secret. The secret is not trimmed. The candidate limits encoded salt to 4096 bytes (including prefix); document this before any release.
- Apply HKDF-SHA512 (RFC 5869) with salt `MONTREAL.AI/SOVEREIGN-KEY-ONE/recovery/v1`. Expand one block per suite with info `SOVEREIGN/native-key/v1 || NUL || full native chain identity || NUL || uint32be account index || NUL || lowercase suite name`. Append HKDF block counter 1. Take 32 bytes for ML-DSA-65 and 48 for SLH-DSA-SHA2-128f (SK.seed, SK.prf, PK.seed). The authenticated public chain ID and first index 0 are not additional secrets. Do not interpret this as BIP-32 derivation or an Ethereum wallet.
- The default OpenSSL provider's in-memory seed parameter is used **only for qualification**; its SLH-DSA explicit seed parameter is documented as testing-only. Do not admit this path to production without independently reviewed implementation and standards-conformance decisions. Do not move seeds through subprocess argv, shell history, logs, network services or browser pages. Python cannot guarantee wiping all secret copies, and this is not secure hardware custody.
- The proposed initial native ID is a SHA-256 commitment to the full chain ID and length-bound DER public keys, domain-separated as in reference.py. It does not establish registration, ownership or current spending authority. Existing named accounts and future rotated policies require authenticated, bounded account discovery and governed recovery/rotation. No assumption that this prototype already solves discovery. Preserve active policy and signed recovery paths; never auto-register a new account merely because a wrong optional secret derives a different valid keyset.
- The user's unlock PIN/password is separate from the optional BIP-39 secret. A wrong optional secret produces different keys, not a checksum failure. Check the recovered public identity/current certified policy before access. The complete mnemonic and secret are a common compromise domain for both families; a weak extra secret can be guessed offline. Preserve independent-key custody modes.

## Upstream provenance

English wordlist byte-identical to bitcoin/bips ce1862ac6bcffa1dd20aad858380e51e66e949ea/bip-0039/english.txt and trezor/python-mnemonic b57a5ad77a981e743f4167ab2f7927a55c1e82a8/src/mnemonic/wordlist/english.txt. Public 24-word vectors selected from the English vectors at the same pinned Trezor revision; optional passphrase TREZOR. Upstream MIT notice is included unchanged in UPSTREAM-LICENSE.txt. References: https://github.com/bitcoin/bips/blob/ce1862ac6bcffa1dd20aad858380e51e66e949ea/bip-0039.mediawiki ; https://github.com/trezor/python-mnemonic/tree/b57a5ad77a981e743f4167ab2f7927a55c1e82a8 ; https://docs.openssl.org/3.5/man7/EVP_PKEY-ML-DSA/ ; https://docs.openssl.org/3.5/man7/EVP_PKEY-SLH-DSA/ ; https://www.rfc-editor.org/rfc/rfc5869 .

## Evidence boundary

The dedicated workflow runs actual public-vector checks, dual-family key recreation, native signatures and fresh encrypted vault recovery. Expected SPKI hashes were independently generated using the local OpenSSL 3.5.5 C API on the public all-zero entropy vector; these are candidate interoperability vectors, not independent algorithm implementations. Hosted results are not claimed until complete. No real accounts, financial custody, live validator changes, physical hardware, wallet UI, production seed generation or release qualification are established here.

## Next promotion requirements

Freeze derivation only after independent cryptographic review; independent FIPS 204/205 implementation vectors, platform and physical-device tests, protected entropy and memory, secure boot and updates, clear signing, deterministic discovery across registered accounts and rotations, authenticated backup-free restoration on a replacement device and native TEST registration/spend/recovery. Integrate a guided create/confirm/restore flow locally without displaying secrets on an ordinary web page. Preserve legacy encrypted backups and use explicit governed key rotation for legacy migration. Keep the new candidate opt-in and valueless until all applicable security gates and owner authorization pass. Never use Ledger seed export as a shortcut.

## Français

Objectif : **24 mots + un secret facultatif**, sans fichier secret de sauvegarde obligatoire. Le profil expérimental reproduit BIP-39, puis dérive séparément les deux familles postquantiques natives. Il ne modifie ni RC.12, ni le consensus, ni les portefeuilles existants. Ne jamais saisir de véritables mots de récupération dans ce prototype. Un secret supplémentaire erroné produit d'autres clés valides; vérifier l'identité et la politique certifiées. La qualification matérielle, la découverte des comptes, la rotation, la restauration sur appareil de remplacement et l'admission financière restent à établir.
