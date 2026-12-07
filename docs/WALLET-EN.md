# SOVEREIGN Ω Wallet

The desktop wallet opens a local browser session. It keeps your private keys in an encrypted vault on your device and uses independently pinned witnesses and native consensus proofs to verify the network.

[Public testnet downloads](https://github.com/MontrealAI/CRYPTOGENESIS/releases) · [Release scope and source verification](../CHANGELOG.md#english) · [Read-only explorer](https://montrealai.github.io/CRYPTOGENESIS/)

For this testnet candidate, start with the release’s source and listed evaluation packages. It uses valueless units. Follow your platform instructions below after authenticating the download.

## Install and connect

1. Obtain the exact wallet package and its signed release information from your trusted distributor. Compare the package digest from a separate trusted source. If you already have the wallet's release authority, verify the update as described below.
2. On Linux, install Python 3.12 or later with pip, OpenSSL 3.5 or later, and libsodium through your operating system. Extract the verified package. Run `./install-wallet` from the extracted folder. It installs for your user and uses its bundled wheel without downloading dependencies.
3. Open **SOVEREIGN Ω Wallet** from your applications menu. Allow the desktop launcher to open a local session in your browser. Keep that session link private.
4. Choose **Network**. Select the network profile file, enter the fingerprint you obtained separately, and enter the HTTPS gateway address. Save and sync. The status shows the last verified height and whether the profile is for valueless research or a financial network.

Your distributor or operator provides the public network profile. Changing the gateway leaves the independent trust fingerprint in place. Sync checks each checkpoint and block before updating the verified height. A gateway's claim of inclusion has no effect on finality.

On networks with transfer sponsorship enabled, enter an optional fee sponsor in **Send**. The review identifies the sponsor, the exact native fee and the sender’s debit. Export the unsigned request so the sponsor can inspect it in their own wallet, choose **Authorize network fee** and return their signed fragments. The sender authorizes the transfer separately. Both approvals expire at the displayed height. A change to either signer’s nonce or keys requires a new review.

## Open an account or watch one

- To open a new account, choose **Vault → Open a new account**. Pick an account ID and a passphrase of at least 16 characters. Download the receive card and give it to an existing account holder who will sponsor your registration. Use the shared transaction review to authorize the sponsorship and prove the new vault's keys. The account becomes active when the wallet verifies inclusion.
- To follow an existing account without its keys, enter its ID in **Overview** and choose **Save watch-only**. Verification uses public history. A saved view grants no rights to spend.
- You can create an encrypted vault or restore a backup while offline. Store your passphrases separately from the encrypted backups.

## Send, receive and verify

1. In **Receive**, display the registered account's QR and chain-bound address. Share the address or image. For a new account awaiting sponsorship, use the separate receive card.
2. In **Send**, paste an address or account ID, or import a QR image. Confirm the network and the recipient before entering the amount in native units. The wallet applies the network's verified decimal precision.
3. Review the amount, fee, total debit, expiry and signed network. Select your vault, enter its passphrase, and choose **Approve and sign**. For sponsorship, recovery and rotation, gather the requested ownership and possession fragments. The recipient or replacement-key holder can sign its own fragment on a separate wallet.
4. Assemble and submit. If the connection drops, **Activity → Signed outbox** retains the exact signed transaction for an explicit retry. Removing a local copy leaves any gateway or on-chain submission in place.
5. Sync and verify by transaction ID or from **Activity**. Only a **Certified inclusion verified** result confirms settlement. Choose **Verify earlier blocks** to work back from the witness checkpoint. The wallet shows the earliest verified block. If the gateway has pruned older records, choose a trusted archival gateway for the same network in **Network**.

Use **Send → Import a transfer proposal** to open a proposal file from an application such as the MetaMask Snap. The wallet prepares the transaction from verified network data. Compare the recipient and amount with a separate trusted source before signing.

The source build also accepts a transfer proposal QR image in that panel. A compatible application encodes the same unsigned JSON as a proposal file. The review shows the account, destination, amount and fee. You choose whether to sign.

## Back up, rotate and recover

1. Under **Vault**, download an encrypted backup of each vault you need. Keep two copies on separate media and store the passphrase separately. Use only your local wallet to open the backup.
2. In the source build, choose **Check backup** before replacing a device. Select your account in **Overview** and sync first if you want to compare the keys with the account’s certified spending and recovery policies. The result identifies the account and block used for the comparison. You can also check the file and passphrase offline.
3. To restore, choose the backup file, enter its passphrase and choose a new local vault name. Keep the original until you have verified the restored vault. After a rotation or recovery, check a fresh backup against the new certified policy.
4. To rotate spending keys, first create a separate new vault. Choose **Rotate spending keys**, review the new key fingerprint, and use the current vault and the new vault to authorize the change. After certification only the new spending policy applies.
5. To prepare for lost credentials, create an independent recovery vault and choose **Prepare a recovery policy**. Back it up separately. Rotation and recovery consume the previous recovery arrangement. Set a fresh one after either succeeds.
6. If the spending key is gone, choose **Recover spending access**, authorize using the prepared recovery vault, and prove control of fresh replacement keys. Keep the vault ciphertext and the recovery policy available until the new certified account state is verified.

## Updates and supported environments

Use a separately authenticated package on initial installation. For an update, keep your release policy pin and rollback file in a private directory. The verifier authenticates the release quorum, expiry, exact package bytes and monotonic sequence before you extract or execute the update.

```sh
sovereign-wallet-update --policy release-policy.json --policy-pin "$TRUSTED_PIN" \
  --approval signed-update.json --package SOVEREIGN-WALLET-EXACT-REVISION.tar.gz \
  --floor "$HOME/.local/share/sovereign-wallet/update/floor.json"
```

Install the verified package using the same installer. Vaults and network selections remain in your user data directory. Release signing authorities must be enrolled before production update distribution. The wallet only verifies the downloaded update and the user starts installation explicitly.

Linux is the supported desktop release. The macOS evaluation bundle targets macOS 14 or later. On a research machine with Homebrew, install `python@3.13`, `openssl@3` and `libsodium`. Extract the verified ZIP and place `SOVEREIGN Wallet.app` in your Applications folder. Use the exact hosted qualification evidence to check platform coverage. The unsigned build is for controlled evaluation. Public distribution needs a signed and notarized bundle and a separately pinned release policy.

For a macOS ZIP, run `'<path-to-app>/Contents/MacOS/sovereign-wallet' --verify-update` with the same verifier arguments and a private, macOS-specific rollback floor. Replace the app after verification and close the old instance before opening the replacement. Your vault and profile remain under `~/Library/Application Support/SovereignWallet`.

For Windows x64, verify the exact ZIP, extract it and run **Install-Wallet.cmd**. Open **SOVEREIGN Wallet** from the Start menu. The installation is per user and bundles its runtime. Use the exact-source workflow evidence to check the scope of Windows testing. Close the wallet before installing an update. You can run the installed `python/python.exe -IB launch.py --verify-update` with the same verifier arguments and a Windows-specific rollback file. Install the verified update with **Install-Wallet.cmd**. Vaults and network profiles stay in `%LOCALAPPDATA%\SovereignWallet`, separate from the installed software. Public Windows release signing has a separate approval process.

The mobile-size Chromium tests cover the English and French browser layout. iOS and Android have separate installer, on-device testing and platform custody work. [SDK and devices](SOVEREIGN-WALLET-SDK.md) · [French guide](WALLET-FR.md)

On Linux, set `SOVEREIGN_PYTHON` to the absolute interpreter path to keep the wallet in an operator-managed Python environment. Keep that environment installed for the lifetime of its launcher.

For strict Compute, provision the pinned Wasmtime version from `sovereign_compute/requirements.txt` in that environment and install the OS isolation dependencies. From the verified installer directory, run `SOVEREIGN_REQUIRE_COMPUTE=1 SOVEREIGN_PYTHON=/absolute/venv/bin/python ./install-wallet`. The installer runs the isolated worker with the selected runtime before publishing the launcher. A failed check leaves the previous launcher available.

## Historical supply and balance proofs

Under **Overview**, select a registered account and choose **Export balance proof** on a verified sustained-round network. The exported page contains the public records of neighboring accounts. A verifier can reconstruct the exact account balance in base units with the SDK and a separately verified chain ID, block height, block ID and state root.

An operator can generate the historical explorer with the command below. The operator must already have a locally enrolled and current witness policy. The export checks the native round seals from genesis through the protected witness checkpoint. Its supply breakdown includes account balances, contract-held units and funded Job escrow. Token supplies have separate entries in the application inventory.

```sh
python -m cryptogenesis.public_explorer genesis.json --seals seals --trust-state witness-state --output explorer
```
