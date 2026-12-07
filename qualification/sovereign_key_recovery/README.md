# SOVEREIGN KEY Ω — ONE · Recovery candidate

**24 words + your optional secret. No mandatory secret backup file.**

This research build uses the BIP-39 English word list and supports guided creation and restoration in a private terminal. Both operations require a locally verified loopback TEST network. Use disposable words and TEST units for this qualification.

## Open a TEST account

1. Connect the installed desktop wallet to an independently pinned local TEST profile. Sync to a certified block, then close the wallet window and its local service.
2. Run the mnemonic command below using the installed wheel and its local OpenSSL library. Write down the 24 words and confirm them. Enter an optional secret or leave that field blank, then confirm and choose a passphrase to unlock the vault on this device.
3. Reopen the wallet. Use the new vault and its public account ID to prepare a receive card. A funded TEST sponsor completes registration with the sponsor's authorization and proof of possession of the new keys.

```bash
python -I -m qualification.sovereign_key_recovery create \
  --data-dir "$WALLET_DIRECTORY" --libcrypto "$LOCAL_LIBCRYPTO"
```

## Restore on another installation

1. Install the qualified TEST wallet, verify its public network profile and sync. Close the wallet and its local service.
2. Run the restore command. Enter the words and the same optional secret. The wallet finds matching keys in the current certified policy and shows the account, role, policy version and block.
3. Confirm the account and choose a local unlock passphrase for this installation. Reopen the wallet and check the account in **Overview**. The new vault can authorize the role shown in the terminal.

```bash
python -I -m qualification.sovereign_key_recovery restore \
  --data-dir "$WALLET_DIRECTORY" --libcrypto "$LOCAL_LIBCRYPTO"
```

The default search covers indices zero through seven. Use `--index` and `--count` to search another range of up to 16 indices per operation. Backups of public network profiles help the replacement wallet select and verify the network. The words and optional secret supply the private recovery material.

Use `prepare-rotation` and a fresh vault name to create replacement keys for an existing account. In the desktop wallet, authorize **Rotate spending keys** with the current and replacement vaults. The ledger checks both native signature families and preserves the account ID and balance. Later restoration looks up the current certified keys, including on accounts created before mnemonic support.

## Specification under review

- 256 bits from a qualified CSPRNG, 8 checksum bits, 24 indices in the exact BIP-39 English list. Use BIP-39 NFKD, PBKDF2-HMAC-SHA512, 2048 iterations and salt `mnemonic` plus the exact optional secret. The secret is not trimmed. The candidate limits encoded salt to 4096 bytes (including prefix); document this before any release.
- Apply HKDF-SHA512 (RFC 5869) with salt `MONTREAL.AI/SOVEREIGN-KEY-ONE/recovery/v1`. Expand one block per suite with info `SOVEREIGN/native-key/v1 || NUL || full native chain identity || NUL || uint32be account index || NUL || lowercase suite name`. Append HKDF block counter 1. Take 32 bytes for ML-DSA-65 and 48 for SLH-DSA-SHA2-128f (SK.seed, SK.prf, PK.seed). The public chain identity and account index bind the keys to the native network and account.
- The default OpenSSL provider's in-memory seed parameter is used **only for qualification**; its SLH-DSA explicit seed parameter is documented as testing-only. Do not admit this path to production without independently reviewed implementation and standards-conformance decisions. Do not move seeds through subprocess argv, shell history, logs, network services or browser pages. Python cannot guarantee wiping all secret copies, and this is not secure hardware custody.
- The initial native ID commits by SHA-256 to the full chain identity and length-bound DER public keys. Native sponsor registration establishes the account. Restoration checks two exact enrolled keys against the current certified spending or recovery policy before creating a local vault. A wrong optional secret derives another keyset and fails the account match.
- A local unlock passphrase protects the encrypted vault of each installation. The words and optional secret can recover both signature families, so possession of both recovery inputs can compromise both. A weak additional secret can be guessed offline. Operators can continue to use independent custody arrangements.

## Upstream provenance

The English list matched the pinned Bitcoin and Trezor sources byte for byte. The BIP-39 vectors use the same Trezor revision and its published test secret. The upstream MIT notice is included. [Bitcoin BIP-39](https://github.com/bitcoin/bips/blob/ce1862ac6bcffa1dd20aad858380e51e66e949ea/bip-0039.mediawiki) · [Trezor vectors](https://github.com/trezor/python-mnemonic/tree/b57a5ad77a981e743f4167ab2f7927a55c1e82a8) · [RFC 5869](https://www.rfc-editor.org/rfc/rfc5869)

The ACVP fixture records independently published expected public-key digests for 25 ML-DSA-65 and 10 SLH-DSA-SHA2-128f seed cases. It identifies the exact source files and their SHA-256 hashes. [NIST ACVP key-generation vectors](https://github.com/usnistgov/ACVP-Server/tree/c719d09ba78c58c8a2083f0967c23fafb2e088bc/gen-val/json-files)

## Botan interoperability trial

The optional TEST backend uses Botan 3.14.1 public key-generation and export interfaces for both native signature families. It passes the existing chain-bound derivation inputs through a bounded in-memory callback, requires every byte to be consumed and checks the resulting PKCS#8 key using the wallet's OpenSSL provider. The Botan library must be locally available at an operator-controlled absolute path and match an independently retained SHA-256. This trial does not enroll the library for financial custody. [Pinned Botan source](https://github.com/randombit/botan/tree/01af88c039fcfaedc418b1af4d6d3a139674e591) · [Botan C interfaces](https://botan.randombit.net/handbook/api_ref/ffi.html)

Build the pinned Botan checkout with `python configure.py --minimized-build --enable-modules=ffi,slh_dsa_sha2,ml_dsa --build-targets=shared` and `make libs`. For the ACVP check, set `SOV_KEY_TEST_LIBCRYPTO`, `SOV_KEY_TEST_BOTAN_LIBRARY` and `SOV_KEY_TEST_BOTAN_SHA256` to the authenticated test inputs, then run `python -m unittest tests.test_sovereign_key_recovery.NativeRecoveryQualification.test_public_keys_match_independent_nist_acvp_cases`. The installed-wallet journey accepts `--botan-library` and `--botan-sha256` together. It restores spending and recovery policies created with the existing OpenSSL test provider, rotates to keys generated by Botan and restores those rotated keys with the original test provider on a fresh installation.

**FR.** L’essai utilise Botan 3.14.1 pour les deux familles de signatures et vérifie les clés obtenues avec OpenSSL. Utilisez les mots jetables du réseau TEST et une bibliothèque locale authentifiée par son empreinte SHA-256. Le parcours vérifie la restauration dans les deux sens après le renouvellement des clés. L’examen indépendant demeure requis avant tout usage financier.

## Evidence boundary

The Linux and macOS workflows run a native TEST journey with two separate wheel installations. It creates and funds a new account, migrates a legacy account, and restores and spends after removing the original local wallet data. It also enrolls an independent recovery policy, verifies that its keys cannot spend directly, replaces the spending credentials through the native recovery operation and checks that the consumed recovery words fail. A fresh reader replays the public certificates. The receipt records policy versions, balances and the terminal tip. The same journey can exercise the final spend through the installed French browser interface with the `--chromium` option. The Windows workflow checks the derivation vectors and encrypted vault with the installed Windows crypto runtime.

## Next promotion requirements

An independent cryptographic implementation and security review remain required before real-value custody. Qualify recovery on each delivery platform, including device-side entropy, memory protection, on-device confirmation, approved firmware updates and secure signing. The Ledger HID host route hands an enrolled application only the reviewed transcript. Any device app deriving the keys must take the recovery words through the device's protected recovery interface and keep the seed off the host. [Ledger host interface](../../wallet-adapters/ledger/) · [Ledger cryptography requirements](https://developers.ledger.com/docs/device-app/integration/requirements/cryptography)

## Français

Utilisez seulement des mots générés pour l’essai. Pour ouvrir un compte, connectez le portefeuille à un profil TEST local épinglé et synchronisez. Fermez le portefeuille, puis lancez la commande `create` ci-dessus avec `--lang fr`. Notez les 24 mots anglais et confirmez-les. Le secret est facultatif. Choisissez ensuite une phrase secrète pour déverrouiller ce coffre local.

Sur une autre installation, vérifiez le profil public et synchronisez. Fermez le portefeuille, puis lancez `restore` avec `--lang fr`. Entrez les 24 mots et le même secret facultatif. Vérifiez le compte, le rôle et le bloc certifié affichés. Confirmez et choisissez une nouvelle phrase secrète pour le coffre local.

Pour migrer un compte existant, générez un coffre de remplacement avec `prepare-rotation`. Dans le portefeuille, autorisez le renouvellement avec les deux coffres. L’identité du compte et son solde sont préservés. Le portefeuille retrouvé s’appuie sur la politique certifiée en vigueur.

L’examen cryptographique indépendant et la qualification sur appareil physique restent ouverts. Toute utilisation financière exige leur clôture et l’autorisation du propriétaire.
