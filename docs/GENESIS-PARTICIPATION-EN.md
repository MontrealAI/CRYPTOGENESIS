# SOVEREIGN Ω v1.0.0 — GENESIS ∞

[Français](GENESIS-PARTICIPATION-FR.md) · [Official release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0) · [Downloads, inventory and platform receipts](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#stable-release)

Start with the [browser wallet](#browser) or choose a [desktop app](#native). [Verify each file](#verify) before you open it. To practise with two disposable accounts on Linux, follow the [local TEST exercise](#first-test).

<a id="sov"></a>

## How SOV works

**SOV is the native cryptocurrency designed for transfers, network fees and settlement on SOVEREIGN Ω.** The [monetary rules in v1.0.0](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ace5995a423c160bb2f865d4da60416dd1628dc/cryptogenesis/sov_constitution.py#L9-L37) specify a proposed fixed opening supply of 1,000,000,000 SOV, nine decimal places and [no issuance after Genesis](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ace5995a423c160bb2f865d4da60416dd1628dc/cryptogenesis/ledger.py#L1537-L1544). These rules do not establish circulating balances or market value.

Holding SOV, by itself, is not designed to confer equity, debt claims, dividends, profit participation, or rights to an organization's assets or reserves. No value, liquidity, financial return or redemption is promised. Legal treatment depends on the activity and applicable law. See the [launch scope and review record](SOVEREIGN-LAUNCH-SCOPE-REVIEW.md#english).

**Can I send SOV today?** The [public network record](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis) still lists constitutional adoption, production commissioning and financial Genesis as pending. Wait for the authorized public opening before sending or accepting SOV.

Once the network opens, verify the [authorized network profile](WALLET-BROWSER.md#sov-profile) against the fingerprint you obtain independently. Sign on your own device. After the validators certify the payment, the recipient can verify settlement in their wallet.

You can [practice locally](#first-test) now. TEST units have no financial value. These exercises do not credit your SOV balance.

<a id="verify"></a>

## Authenticate your download

Use the official release and keep the original filenames. The [release registry](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/public-state.json) lists the files, sizes and SHA-256 fingerprints. Choose the browser check for a single file or use GitHub CLI to verify the immutable release. **If any check fails, stop before opening, extracting or installing the file.**

### Check a file in your browser

1. Download [`SHA256SUMS`](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#verification) and [your wallet files](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#wallets) from the official release. For the browser wallet, get both the wallet and the relay.
2. Independently confirm the SHA-256 fingerprint of `SHA256SUMS` through a trusted channel. The published value is `a851a67ab510f706c60d6feaecedd69a5238169cebe4c0aaa1c8392a833f94ab`.
3. Open the [file verifier](https://montrealai.github.io/CRYPTOGENESIS/verify-release.html). Paste the confirmed fingerprint, select `SHA256SUMS`, then select one unopened download. Check each file separately, including the relay. Stop if any check fails.

This compares the file on your device with the checksum list. It cannot authenticate the publisher by itself. Never enter recovery words in the verifier or relay.

### Verify the immutable release with GitHub CLI

Open a terminal in the folder containing the downloads. Check that your trusted GitHub CLI supports `gh release verify --help` and `gh release verify-asset --help`. If either command is unavailable, update GitHub CLI first. This example checks the release and both browser files. For a desktop app, use its exact filename with `gh release verify-asset`.

```sh
gh release verify sovereign-v1.0.0 --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./SOVEREIGN-WALLET-9ace5995a423-browser.html --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./SOVEREIGN-WALLET-9ace5995a423-browser-relay.html --repo MontrealAI/CRYPTOGENESIS
```

<a id="inventory"></a>

### Verify all 16 assets

This optional check downloads the entire release. If you only want to try a payment, [start the local exercise](#first-test). For the full check, independently confirm the following release details.

- Tag `sovereign-v1.0.0`, release ID `476059085`.
- Source `9ace5995a423c160bb2f865d4da60416dd1628dc`.
- Git tree `547200bd59a9a94bc8dc9c20e7cccfc497dce5ce`.
- `repository-software-manifest.json` (`--manifest-sha256`) · `86bfe76d71b0ac5cbede1b738de5f16015a8ab2d8e35203192923ef41fba1e51`.

Download the [verifier ZIP](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-v1.0.0/SOVEREIGN-GENESIS-VERIFIER-9ace5995a423.zip) and the [Python wheel](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-v1.0.0/cryptogenesis_omega-0.1.0-py3-none-any.whl) into the same folder. Open a terminal there. You need an internet connection and GitHub CLI with release and attestation verification. Check that `gh attestation verify --help` lists `--deny-self-hosted-runners`. Run all three checks before continuing.

```sh
gh release verify sovereign-v1.0.0 --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./SOVEREIGN-GENESIS-VERIFIER-9ace5995a423.zip --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./cryptogenesis_omega-0.1.0-py3-none-any.whl --repo MontrealAI/CRYPTOGENESIS
```

Read `README.en.txt` inside the authenticated ZIP. This example uses the separately verified wheel. In the same folder, use a Linux shell with Python 3.12 or later, `venv` and pip. The block stops on error and creates a new `genesis-audit` folder. If that name is already in use, choose a new working directory and start again.

```sh
(
set -eu
umask 077
wheel="$PWD/cryptogenesis_omega-0.1.0-py3-none-any.whl"
mkdir ./genesis-audit
cd ./genesis-audit
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --no-deps "$wheel"
python -m qualification.repository_distribution fetch ./verified-software \
  --source 9ace5995a423c160bb2f865d4da60416dd1628dc \
  --tree 547200bd59a9a94bc8dc9c20e7cccfc497dce5ce \
  --manifest-sha256 86bfe76d71b0ac5cbede1b738de5f16015a8ab2d8e35203192923ef41fba1e51 \
  --release-id 476059085
)
```

The verifier checks the publisher’s signature on `SHA256SUMS` using `SHA256SUMS.sigstore.json`. Look for `"asset_count": 16`, `"attestation_verified": true` and `"immutable_release_verified": true`. The expected `"financial_activation": false` confirms the scope of this software check. The verified files are in `genesis-audit/verified-software`.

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
| macOS wallet, `-macos.zip` | The same ZIP includes the launcher for Apple Silicon and Intel and declares macOS 14 as its minimum. Provide Homebrew OpenSSL 3 and libsodium and Python 3.12 or later. `brew install python@3.13 openssl@3 libsodium` prepares a typical Homebrew host. Open the extracted app from Applications if permitted by your device policy. This archive does not carry an Apple Developer ID signature or notarization. |
| Windows x64 wallet, `-windows-x64.zip` | Extract the ZIP, then run `Install-Wallet.cmd` from the extracted folder and open **SOVEREIGN Wallet** from Start. The installer is per-user and includes its Python, OpenSSL and libsodium runtime. |
| Python wheel, `.whl` | Install the authenticated wheel in a fresh virtual environment using `python -m pip install --no-index --no-deps ./cryptogenesis_omega-0.1.0-py3-none-any.whl`. Run `python -m cryptogenesis doctor` before starting a native exercise. |
| Linux x86-64 validator | The ELF binary needs the matching CPython 3.14 shared library and standard library, compatible host libraries, OpenSSL 3.5+ and libsodium. Use the release runtime lock. Run `./sovereign-validator-linux-amd64 doctor` after authenticating the executable and providing the runtime. Persistent network operation requires authorized enrollment. |
| Source archive and supporting files | The authenticated source `.tar.gz`, runtime lock and software bill of materials support exact-source review and development. Use the [developer and agent guide](BUILD-AND-AGENTS-EN.md#developers) for interface and example prerequisites. |

Keep platform security settings in place. If Gatekeeper, SmartScreen or an administrator policy blocks a first launch, follow the device operator’s policy or choose the verified portable browser wallet. A hosted runner’s launch does not establish interactive first-open approval for a particular machine. The published [installation and valueless TEST receipts](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#platform-results) cover Linux x86-64, macOS Apple Silicon, macOS Intel and Windows x64. The hosted Linux job also exercised the published validator and portable browser pair.

<a id="first-test"></a>

## Make and verify a local TEST payment

On Linux, this exercise starts four validators on your computer. You send 1 TEST from Alice to Bob, then verify the result locally. Both accounts are temporary. No public gateway, deposit or sponsor is needed. Keep this exercise separate from your personal wallet.

**Before you start** · You need Python 3.12 or later with `venv` and pip, OpenSSL 3.5 or later with the required providers, libsodium and four available local ports, 8761 through 8764. Use two terminals on the same computer. Run each block once and stop if any step fails.

<a id="first-test-commands"></a>

### 1. Terminal A · Prepare the exercise

Download the [Python wheel](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-v1.0.0/cryptogenesis_omega-0.1.0-py3-none-any.whl) and open terminal A in its folder. Verify the release and wheel with these two commands or use the [browser check](#verify) on the wheel. Continue only after verification succeeds.

```sh
gh release verify sovereign-v1.0.0 --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./cryptogenesis_omega-0.1.0-py3-none-any.whl --repo MontrealAI/CRYPTOGENESIS
```

In the same terminal, create a private workspace and install the verified wheel offline. If `~/sovereign-test-v1` already exists, leave it intact and choose a fresh folder name in all three blocks below.

```sh
(
set -eu
umask 077
wheel="$PWD/cryptogenesis_omega-0.1.0-py3-none-any.whl"
mkdir "$HOME/sovereign-test-v1"
cd "$HOME/sovereign-test-v1"
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --no-deps "$wheel"
python -m cryptogenesis doctor
)
```

### 2. Terminal A · Start the validators

Check that the overall result of `python -m cryptogenesis doctor` is `"ok": true`. If it fails, check your Python and OpenSSL versions and the installed libraries before proceeding.

```sh
(
set -eu
umask 077
cd "$HOME/sovereign-test-v1"
. .venv/bin/activate
python -m cryptogenesis init --pq-only --directory localnet
python -m cryptogenesis network --directory localnet --base-port 8761
)
```

Wait for `"status": "running"` and leave terminal A open. If a port is busy, choose another group of four consecutive ports. Restart only the `network` command from the exercise folder with the same virtual environment active.

### 3. Terminal B · Pay Bob and replay the certificate

This block opens the same environment, checks for an unused ledger, sends 1 TEST and verifies the recorded balances, chain and final block.

```sh
(
set -eu
umask 077
cd "$HOME/sovereign-test-v1"
. .venv/bin/activate
python -m cryptogenesis status --directory localnet > before.json
python - <<'PY'
import json
from pathlib import Path
before = json.loads(Path("before.json").read_text())
if before["height"] != 0:
    raise SystemExit("Expected height 0 / Hauteur 0 attendue")
PY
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
if not (before["chain_id"] == head.chain_id == after["chain_id"]
        and head.height == after["height"] == 1
        and head.tip == after["tip"] == receipt["block_id"]
        and after["accounts"]["alice"]["balance"] == before["accounts"]["alice"]["balance"] - 1
        and after["accounts"]["bob"]["balance"] == before["accounts"]["bob"]["balance"] + 1):
    raise SystemExit("Unexpected result / Résultat inattendu")
write_archive(Path("certified.jsonl"), head.genesis, blocks)
print("Alice", after["accounts"]["alice"]["balance"], "Bob", after["accounts"]["bob"]["balance"])
PY
chain=$(python -c 'import json; print(json.load(open("before.json"))["chain_id"])')
tip=$(python -c 'import json; print(json.load(open("transfer.json"))["block_id"])')
python -m cryptogenesis verify certified.jsonl --expected-chain-id "$chain" --expected-tip "$tip"
)
```

**Expected result** · Alice has 999 TEST and Bob has 1 TEST. Look for `"verified": true`, `"terminal_tip_checked": true` and `"height": 1`. This replay uses your local chain ID and final block. The field `"anchor_freshness_verified": false` is expected because the exercise supplies no independent recent checkpoint.

Stop the service with **Ctrl+C** in terminal A. A validator may display `KeyboardInterrupt` during shutdown. Wait for `Stopped.` and the return of the shell prompt. Keep the generated local wallets private. For a received archive, obtain its chain and tip from an independently authenticated source. The [historical operator guide](START-HERE-EN.md#quick-start) retains the earlier RC.4 reproduction and its restart procedure.
