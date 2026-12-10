# SOVEREIGN Ω v1.0.0 — GENESIS ∞

[Français](GENESIS-PARTICIPATION-FR.md) · [Official release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0) · [Downloads, inventory and platform receipts](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#stable-release)

Start with the portable browser wallet or choose a desktop app. [Verify your download](#verify) before opening it.

<a id="sov"></a>

## How SOV works

**SOV is the native currency of SOVEREIGN Ω.** The blockchain records balances and settles payments directly in SOV. The [monetary rules in v1.0.0](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ace5995a423c160bb2f865d4da60416dd1628dc/cryptogenesis/sov_constitution.py#L9-L37) specify a proposed opening supply of 1,000,000,000 SOV with nine decimal places. The amount in circulation depends on the actual network records.

**Can I send SOV today?** The [public network record](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis) still lists constitutional adoption, production commissioning and financial Genesis as pending. Wait for the authorized public opening before sending or accepting SOV.

Once the network opens, verify the [authorized network profile](WALLET-BROWSER.md#sov-profile) against the fingerprint you obtain independently. Sign on your own device. After the validators certify the payment, the recipient can verify settlement in their wallet.

You can [practice locally](#first-test) now. TEST units have no financial value. These exercises do not credit your SOV balance.

<a id="verify"></a>

## Authenticate your download

Download from the official release and authenticate each selected file before opening, extracting or installing it. Independently confirm the source and manifest digest. The public [release registry](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/public-state.json) records the exact inventory, byte sizes, digests and evidence.

### Check a file in your browser

1. Download [`SHA256SUMS`](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#verification) and [your wallet files](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#wallets) from the official release. For the browser wallet, get both the wallet and the relay.
2. Independently confirm the SHA-256 fingerprint of `SHA256SUMS` through a trusted channel. The published value is `a851a67ab510f706c60d6feaecedd69a5238169cebe4c0aaa1c8392a833f94ab`.
3. Open the [file verifier](https://montrealai.github.io/CRYPTOGENESIS/verify-release.html). Paste the confirmed fingerprint, select `SHA256SUMS`, then select one unopened download. Check each file separately, including the relay. Stop if any check fails.

This compares the file on your device with the checksum list. It cannot authenticate the publisher by itself. Never enter recovery words in the verifier or relay.

### Verify the immutable release with GitHub CLI

In the download folder, run the following with a trusted GitHub CLI that supports release verification. The example checks both browser files. For a desktop package, use its exact filename with `gh release verify-asset`.

```sh
gh release verify sovereign-v1.0.0 --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./SOVEREIGN-WALLET-9ace5995a423-browser.html --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./SOVEREIGN-WALLET-9ace5995a423-browser-relay.html --repo MontrealAI/CRYPTOGENESIS
```

### Verify all 16 assets

- Tag `sovereign-v1.0.0`, release ID `476059085`.
- Source `9ace5995a423c160bb2f865d4da60416dd1628dc`.
- Git tree `547200bd59a9a94bc8dc9c20e7cccfc497dce5ce`.
- `repository-software-manifest.json` (`--manifest-sha256`) · `86bfe76d71b0ac5cbede1b738de5f16015a8ab2d8e35203192923ef41fba1e51`.

The release also supplies the publisher-signed `SHA256SUMS` with `SHA256SUMS.sigstore.json` and the `repository-software-manifest.json`. For exact full-inventory readback, authenticate the verifier ZIP with the command above. Read its bundled instructions, install the authenticated wheel into a fresh Python 3.12+ environment, and run this command. The destination must be new.

```sh
python -m qualification.repository_distribution fetch ./verified-software \
  --source 9ace5995a423c160bb2f865d4da60416dd1628dc \
  --tree 547200bd59a9a94bc8dc9c20e7cccfc497dce5ce \
  --manifest-sha256 86bfe76d71b0ac5cbede1b738de5f16015a8ab2d8e35203192923ef41fba1e51 \
  --release-id 476059085
```

If authentication fails, stop before opening the package. Keep the verifier, checksum manifest, publisher attestation and independent commitments with an offline copy. The [release operator record](SOVEREIGN-PRODUCTION-PUBLICATION.md#repository-attested-software-distribution) documents the separate publication and native admission procedures.

<a id="browser"></a>

## Open the browser wallet

Choose the `-browser.html` file for local signing and the `-browser-relay.html` file for public network requests. Authenticate both. Open the signer from its downloaded local file. For practice, create disposable words and keep them only on your device. Use a separately authenticated TEST profile and commitment before enrolling or trying a payment. The portable files ship without an embedded network profile. The public website and relay handle public information only. Keep recovery words, optional secrets and private keys inside your local verified signer.

Use the [browser wallet guide](WALLET-BROWSER.md#english) for enrollment, signing and settlement proof. An authorized TEST operator can supply a TEST profile and enrollment details. The [local TEST walkthrough](#first-test) below runs without a public gateway or sponsor.

<a id="native"></a>

## Choose a native package

| Package | Installation and operation |
| --- | --- |
| Linux x86-64 wallet, `.tar.gz` | Provide Python 3.12+ with pip, OpenSSL 3.5+ with the required providers, and libsodium. Extract the archive, run `./install-wallet` from its `SOVEREIGN-WALLET` directory, and open the wallet from your Applications menu. The installer uses its bundled wheel and installs for the current user. |
| macOS wallet, `-macos.zip` | The same ZIP includes the launcher for Apple Silicon and Intel and declares macOS 14 as its minimum. Provide Homebrew OpenSSL 3 and libsodium and the supported Python runtime. `brew install python@3.13 openssl@3 libsodium` prepares a typical Homebrew host. Open the extracted app from Applications if permitted by your device policy. This archive does not carry an Apple Developer ID signature or notarization. |
| Windows x64 wallet, `-windows-x64.zip` | Extract the ZIP, then run `Install-Wallet.cmd` from the extracted folder and open **SOVEREIGN Wallet** from Start. The installer is per-user and includes its Python, OpenSSL and libsodium runtime. |
| Python wheel, `.whl` | Install the authenticated wheel in a fresh virtual environment using `python -m pip install --no-index --no-deps ./cryptogenesis_omega-0.1.0-py3-none-any.whl`. The wheel is named `cryptogenesis_omega-0.1.0-py3-none-any.whl` in this release. Run `python -m cryptogenesis doctor` before starting a native exercise. |
| Linux x86-64 validator | The ELF binary needs the matching CPython 3.14 shared library and standard library, compatible host libraries, OpenSSL 3.5+ and libsodium. Use the release runtime lock; run `./sovereign-validator-linux-amd64 doctor` after authenticating the executable and providing the runtime. Persistent network operation requires authorized enrollment. |
| Source archive and supporting files | The authenticated source `.tar.gz`, runtime lock and software bill of materials support exact-source review and development. Use the [developer and agent guide](BUILD-AND-AGENTS-EN.md#developers) for interface and example prerequisites. |

Keep platform security settings in place. If Gatekeeper, SmartScreen or an administrator policy blocks a first launch, follow the device operator’s policy or choose the verified portable browser wallet. A hosted runner’s launch does not establish interactive first-open approval for a particular machine. The published [installation and valueless TEST receipts](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#platform-results) cover Linux x86-64, macOS Apple Silicon, macOS Intel and Windows x64. The hosted Linux job also exercised the published validator and portable browser pair.

<a id="first-test"></a>

## Make and verify a local TEST payment

Use a Linux workstation with the authenticated v1.0.0 wheel in a fresh virtual environment. Your desktop and browser wallets use their own authenticated network profiles. This reference CLI example creates Alice and Bob with disposable keys and balances for a local four-process ledger. Use a new private directory with two terminals. No external gateway, faucet, purchase or deposit is needed.

<a id="first-test-commands"></a>

In terminal A, activate the environment and confirm `python -m cryptogenesis doctor` reports `"ok": true`. Run these commands from the private exercise directory, then keep the service running.

```sh
umask 077
python -m cryptogenesis init --pq-only --directory localnet
python -m cryptogenesis network --directory localnet --base-port 8761
```

In terminal B, activate the same environment and use the same directory. Record the starting state, pay Bob one local test unit, and independently replay the resulting certificate using the chain and tip from your own exercise.

```sh
umask 077
python -m cryptogenesis status --directory localnet > before.json
python -m cryptogenesis transfer --directory localnet --sender alice --recipient bob --amount 1 > transfer.json
python -m cryptogenesis status --directory localnet > after.json
python - <<'PY'
import json
from pathlib import Path
from cryptogenesis.archive import write_archive
from cryptogenesis.network import Coordinator

head, blocks = Coordinator(Path("localnet")).snapshot()
before, receipt, after = (json.loads(Path(name).read_text())
                          for name in ("before.json", "transfer.json", "after.json"))
assert before["chain_id"] == head.chain_id
assert after["tip"] == receipt["block_id"]
assert after["accounts"]["bob"]["balance"] == before["accounts"]["bob"]["balance"] + 1
write_archive(Path("certified.jsonl"), head.genesis, blocks)
PY
chain=$(python -c 'import json; print(json.load(open("before.json"))["chain_id"])')
tip=$(python -c 'import json; print(json.load(open("transfer.json"))["block_id"])')
python -m cryptogenesis verify certified.jsonl --expected-chain-id "$chain" --expected-tip "$tip"
```

Expect `"verified": true`, `"terminal_tip_checked": true` and height 1. Stop the service in terminal A with **Ctrl+C**. Keep the generated local wallets private. For a received archive, obtain its chain and tip from an independently authenticated source. The [historical operator guide](START-HERE-EN.md#quick-start) retains the earlier RC.4 reproduction and its restart procedure.
