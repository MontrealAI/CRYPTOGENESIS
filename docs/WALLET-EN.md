# SOVEREIGN Ω Wallet

The wallet runs on your own Linux desktop and opens in your local browser. The app keeps your private keys in an encrypted vault on your device. It uses independently pinned witnesses and native consensus proofs to verify the network.

## Install and connect

1. Obtain the exact wallet package and its signed release information from your trusted distributor. Compare the package digest from a separate trusted source. If you already have the wallet's release authority, verify the update as described below.
2. Install Python 3.12 or later with pip, OpenSSL 3.5 or later, and libsodium through your operating system. Extract the verified package. Run `./install-wallet` from the extracted folder. It installs for your user and uses its bundled wheel without downloading dependencies.
3. Open **SOVEREIGN Ω Wallet** from your applications menu. Allow the desktop launcher to open a local session in your browser. Keep that session link private.
4. Choose **Network**. Select the network profile file, enter the fingerprint you obtained separately, and enter the HTTPS gateway address. Save and sync. The status shows the last verified height and whether the profile is for valueless research or a financial network.

Your distributor or operator provides the public network profile. Changing the gateway leaves the independent trust fingerprint in place. Sync checks each checkpoint and block before updating the verified height. A gateway's claim of inclusion has no effect on finality.

## Open an account or watch one

- To open a new account, choose **Vault → Open a new account**. Pick an account ID and a passphrase of at least 16 characters. Download the receive card and give it to an existing account holder who will sponsor your registration. Use the shared transaction review to authorize the sponsorship and prove the new vault's keys. The account becomes active when the wallet verifies inclusion.
- To follow an existing account without its keys, enter its ID in **Overview** and choose **Save watch-only**. Verification uses public history. A saved view grants no rights to spend.
- You can create an encrypted vault or restore a backup while offline. Store your passphrases separately from the encrypted backups.

## Send, receive and verify

1. In **Receive**, display the registered account's QR and chain-bound address. Share the address or image. For a new account awaiting sponsorship, use the separate receive card.
2. In **Send**, paste an address or account ID, or import a QR image. Confirm the network and the recipient before entering the amount in native units. The wallet applies the network's verified decimal precision.
3. Review the amount, fee, total debit, expiry and signed network. Select your vault, enter its passphrase, and choose **Approve and sign**. For sponsorship, recovery and rotation, gather the requested ownership and possession fragments. The recipient or replacement-key holder can sign its own fragment on a separate wallet.
4. Assemble and submit. If the connection drops, **Activity → Signed outbox** retains the exact signed transaction for an explicit retry. Removing a local copy leaves any gateway or on-chain submission in place.
5. Sync and verify by transaction ID or from **Activity**. Only a **Certified inclusion verified** result confirms settlement. A checkpoint-backed wallet shows the verified suffix after its starting checkpoint. Earlier transactions can be checked against a separately verified full archive using operator mode.

## Back up, rotate and recover

1. Under **Vault**, download the encrypted backup for each wallet you want to retain. Copy it to your recovery media. Keep a second copy and test restoration before removing any original.
2. To restore, select the backup, choose a local vault name, and enter its passphrase. A successful restore recreates the enrolled keys. Verify that they work by reviewing and authorizing an operation with the restored vault.
3. To rotate spending keys, first create a separate new vault. Choose **Rotate spending keys**, review the new key fingerprint, and use the current vault and the new vault to authorize the change. After certification only the new spending policy applies.
4. To prepare for lost credentials, create an independent recovery vault and choose **Prepare a recovery policy**. Back it up separately. Rotation and recovery consume the previous recovery arrangement. Set a fresh one after either succeeds.
5. If the spending key is gone, choose **Recover spending access**, authorize using the prepared recovery vault, and prove control of fresh replacement keys. Keep the vault ciphertext and the recovery policy available until the new certified account state is verified.

## Updates and supported environments

Use a separately authenticated package on initial installation. For an update, keep your release policy pin and rollback file in a private directory. The verifier authenticates the release quorum, expiry, exact package bytes and monotonic sequence before you extract or execute the update.

```sh
sovereign-wallet-update --policy release-policy.json --policy-pin "$TRUSTED_PIN" \
  --approval signed-update.json --package SOVEREIGN-WALLET-EXACT-REVISION.tar.gz \
  --floor "$HOME/.local/share/sovereign-wallet/update/floor.json"
```

Install the verified package using the same installer. Vaults and network selections remain in your user data directory. Release signing authorities must be enrolled before production update distribution. The wallet only verifies the downloaded update and the user starts installation explicitly.

The supported desktop build is Linux with the listed runtime dependencies. The responsive English and French screens also work in the tested mobile-size Chromium browser. Native mobile packaging, mobile operating-system custody and device testing have their own qualification work. [SDK and devices](SOVEREIGN-WALLET-SDK.md) · [French guide](WALLET-FR.md)
