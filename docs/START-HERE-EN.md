# SOVEREIGN Ω · Start here

[Français](START-HERE-FR.md) · [Downloads](https://github.com/MontrealAI/CRYPTOGENESIS/releases) · [Archived explorer](https://montrealai.github.io/CRYPTOGENESIS/) · [Developers and AI agents](BUILD-AND-AGENTS-EN.md)

<a id="start"></a>

## Choose a path

For native SOV, follow the [GENESIS ∞ v1.0.0 guide](GENESIS-PARTICIPATION-EN.md#sov) and check the [public network status](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis).

**Historical TEST guide.** The examples below use a separate ledger with valueless units. A wallet owner authorizes an operation, validators check it and issue a certificate, and a reader can replay the resulting history. CRYPTOGENESIS Ω provides the cryptographic transition and historical verification mechanisms. Optional SOVEREIGN COMPUTE Ω profiles execute applications and funded Jobs. Ω Assets describe who may use a digital capability. FRONTIER Ω supplies research evidence that a reviewer can check before a contribution is accepted.

| I want to… | Start here |
|---|---|
| Try the software, make a payment or open a wallet | [First local transaction](#quick-start) · [Wallet](#wallet) |
| Run, monitor or recover a node | [Operations](#operate) · [Deployment profiles](#deploy) |
| Build an app or give an agent a limited task | [Developer guide](BUILD-AND-AGENTS-EN.md#developers) · [Agent guide](BUILD-AND-AGENTS-EN.md#agents) |
| Evaluate a research claim, asset or payment | [Worked asset](#assets) · [Economic accounting](#money) · [Independent verification](#verify) |
| Understand a change, threat or failure | [Evolution](#evolution) · [Architecture](#security) · [Troubleshooting](#troubleshooting) |

The explorer displays recorded Network 001. Its height is historical. No public faucet, purchase or deposit is needed for the local exercise. These exercises do not transfer SOV.

<a id="install"></a>

## Download, authenticate and install

**[Download GENESIS ∞ v1.0.0](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0)** · [Verify the exact founding distribution](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ace5995a423c160bb2f865d4da60416dd1628dc/docs/SOVEREIGN-PRODUCTION-PUBLICATION.md) · [Wallet test results](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#platform-results) · [Network status](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/status.html#genesis).

The RC.4 commands below are a preserved valueless TEST reproduction, not the stable GENESIS ∞ verification procedure. Use the matched stable verifier above for v1.0.0. Never mix release manifests, network profiles or historical archives.

The reproducible example below uses [RC.4](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.4) and its [source revision](https://github.com/MontrealAI/CRYPTOGENESIS/commit/fc7292966425201d95f7b928647f9ef3612d764f). To verify a different release, select that edition’s tag, reviewed source and installation instructions. See the [capacity and commissioning matrix](CIVILIZATION-READINESS.md) for the measured operating envelope.

Confirm the reviewed **40-character commit** through an independently trusted channel and set it with `export REVIEWED_SHA=...`. Use GitHub CLI with attestation support, Python 3.12+ and a SHA-256 checker. Stop on a failed identity, signature or checksum check. [Publisher and verifier](TESTNET-PRERELEASE.md)

```sh
TAG=sovereign-testnet-v0.1.0-rc.4
mkdir release-download
cd release-download
gh release download "$TAG" --repo MontrealAI/CRYPTOGENESIS
gh attestation verify SHA256SUMS --bundle SHA256SUMS.sigstore.json \
  --repo MontrealAI/CRYPTOGENESIS \
  --signer-workflow MontrealAI/CRYPTOGENESIS/.github/workflows/testnet-prerelease.yml \
  --source-ref "refs/heads/release/$TAG" --source-digest "${REVIEWED_SHA:?}"
python -c 'import json,os; assert json.load(open("provenance.json"))["source"] == os.environ["REVIEWED_SHA"]'
sha256sum --check SHA256SUMS
```

On macOS replace the final checksum command with `shasum -a 256 -c SHA256SUMS`. On Linux, the following installs just the verified wheel into a new environment. Keep both terminals in this directory. `doctor` should report `"ok": true` for the exercised cryptographic providers.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --no-deps ./cryptogenesis_omega-0.1.0-py3-none-any.whl
python -m cryptogenesis doctor
```

| Platform | What to install and how to check it |
|---|---|
| Debian/Linux or Ubuntu workstation | Python 3.12+, venv, pip, libsodium and OpenSSL 3.5+ with Ed25519, ML-DSA-65 and SLH-DSA-SHA2-128f. On Debian trixie the system packages are `openssl` and `libsodium23`. Check `openssl version -a` and run `doctor`. Older Ubuntu system OpenSSL can lack the providers. Use the matched container or a reviewed separate toolchain. Keep OS libraries intact. |
| Linux desktop wallet | Unpack the verified `SOVEREIGN-WALLET-<source>.tar.gz`, change to the extracted directory and run `./install-wallet`, then launch **SOVEREIGN Ω Wallet** from Applications. |
| macOS 14+ evaluation | The RC ships a wallet ZIP. Install the prerequisites with `brew install python@3.13 openssl@3 libsodium`, unpack the ZIP and open the app on the approved evaluation host. The build is unsigned. Check the exact hosted macOS result for your CPU. |
| Windows x64 evaluation | Extract the verified Windows x64 ZIP, run `Install-Wallet.cmd` and open **SOVEREIGN Wallet** in Start. Its runtime is bundled. Retain normal host policies for unsigned packages. |
| Linux amd64 validator/container | Use the published OCI archive with its matching SBOM. The separately packaged ELF needs the matching CPython shared library, standard library and OS dependencies. A successful wheel install alone does not supply that ABI. [Container and inspection commands](VALIDATOR-IMAGE-SBOM.md) |
| Source and reproducible builds | Unpack the authenticated `CRYPTOGENESIS-SOVEREIGN-<source>.tar.gz` for tests, development, example programs and source SBOM. A Git checkout is required only for tools checking Git lineage. Check out the exact reviewed tag. [Build and test](BUILD-AND-AGENTS-EN.md#developers) |

For the authenticated OCI download on Linux amd64, use Skopeo and a local Docker daemon. The isolated diagnostic needs no published port.

```sh
gzip -dc validator-linux-amd64.oci.tar.gz > validator.oci.tar
skopeo copy "oci-archive:$PWD/validator.oci.tar" docker-daemon:sovereign-validator:verified
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges sovereign-validator:verified doctor
```

<a id="quick-start"></a>

## Make your first local transaction

Use Linux or macOS with the installed wheel. This exercise starts the **reference** network with four local processes. Its genesis creates disposable funded accounts `alice` and `bob` with freshly generated keys. The desktop wallet uses a separate native network profile. Start in a new private directory. Terminal A creates the network exactly once and keeps it running.

```sh
umask 077
python -m cryptogenesis init --pq-only --directory localnet
python -m cryptogenesis network --directory localnet --base-port 8761
```

In terminal B, go to the same directory and activate the same environment with `. .venv/bin/activate`. The command-line operator interface shows the balances. Record genesis before paying, send one test unit, then replay the certified history. Keep the transfer receipt.

```sh
python -m cryptogenesis status --directory localnet > before.json
python -m cryptogenesis transfer --directory localnet --sender alice --recipient bob --amount 1 > transfer.json
python -m cryptogenesis status --directory localnet > after.json
python - <<'PYCODE'
import json
from pathlib import Path
from cryptogenesis.archive import write_archive
from cryptogenesis.network import Coordinator
head, blocks = Coordinator(Path("localnet")).snapshot()
before, receipt, after = (json.load(open(name)) for name in ("before.json", "transfer.json", "after.json"))
assert before["chain_id"] == head.chain_id and after["tip"] == receipt["block_id"]
assert after["accounts"]["bob"]["balance"] == before["accounts"]["bob"]["balance"] + 1
write_archive(Path("certified.jsonl"), head.genesis, blocks)
PYCODE
CHAIN=$(python -c 'import json; print(json.load(open("before.json"))["chain_id"])')
TIP=$(python -c 'import json; print(json.load(open("transfer.json"))["block_id"])')
python -m cryptogenesis verify certified.jsonl --expected-chain-id "$CHAIN" --expected-tip "$TIP"
```

Expect height 1, `verified: true` and `terminal_tip_checked: true` in the JSON. These pins come from your own local ceremony and receipt. For another operator’s archive, obtain the chain and tip separately. In terminal A press **Ctrl+C**, then run only the same `network` command again with the same directory and ports. In terminal B compare the entire recovered state.

```sh
python -m cryptogenesis status --directory localnet > restarted.json
python -c 'import json; assert json.load(open("after.json")) == json.load(open("restarted.json")); print("OK")'
```

A final `OK` confirms the same accounts, balances, nonces, policies, chain and tip. Stop the foreground service with Ctrl+C. In one automated Debian 13 amd64 rehearsal from a local candidate wheel, creating the virtual environment through replay and restart took 8.44 seconds (Python 3.12.16, OpenSSL 3.5.9, dependencies preinstalled). Download, verification of remote assets, reading time and interactive input were outside this measurement.

<a id="wallet"></a>

## Use the desktop wallet

From an installed wheel, `sovereign-wallet --launch` opens a private loopback session. On the **Network** tab, import the operator’s public native profile and enter its independently obtained fingerprint and HTTPS gateway. Select **Vault → Open a new account**. Back up the encrypted vault and keep its passphrase separately. Give only the new account’s receive card to an enrolled sponsor. Once registered, an existing account can send valueless units to your chain-bound address. There is no automatic public disbursement.

Use **Send** to review the recipient, exact amount, fee, nonce and expiry. Someone else paying the fee signs their own role. Sync after submission. **Certified inclusion verified** is the settlement signal. The signed outbox can retry the exact envelope after an interrupted connection. The wallet guide also covers encrypted restore, policy renewal, recovery and spending-key rotation. [Wallet guide](WALLET-EN.md)

![English desktop wallet showing a verified disposable balance, account and block height](screenshots/wallet-desktop.png)

This view was captured from the installed candidate wallet on a disposable network. The displayed balance is a precision test. In the same browser exercise the recipient verified a fee-sponsored transfer and the holder rotated and recovered spending keys.

<a id="operate"></a>

## Monitor, stop and recover

For the reference exercise, run `python -m cryptogenesis status --directory localnet` in terminal B. Compare chain ID, height and tip to your retained receipt. An idle network can stay at the same height until a transaction arrives. Inspect the terminal running the network for child exits. A certificate can exist before every peer acknowledges delivery. Use `certificate_validators` and `committed_nodes` in the receipt to distinguish the two conditions.

For a stopped local network, back up the **whole private directory**, including vote locks, policies and control data, to access-controlled storage. Retain public history, recent authenticated pins and private backups separately. Keep one active signer per role. Restore on an isolated host with the old signer stopped, start against the same genesis, compare the recovered head, and only then resume admission. If delivered status is uncertain, use `python -m cryptogenesis resume --directory localnet --pending PATH_FROM_ORIGINAL_RECEIPT`. Never clear a lock to resolve conflicting votes. [Reference recovery](OPERATIONS.md) · [Authenticated native history](HISTORY.md) · [Ubuntu service operations](UBUNTU-TESTNET-SERVICES.md)

<a id="deploy"></a>

## Choose an operating profile

| Profile | Qualification and staging |
|---|---|
| Local workstation / four processes | The quick start exercises one administrator, one machine and four isolated validator processes. The reference listener stays on loopback. |
| Persistent single organization | Install the exact release with separate role accounts and protected signer stores. Check service identity, enrolled genesis, peer certificates, restricted ports, retention limits, monitored disk space, offline pins and a witnessed restore before admitting clients. Keep GPU research off consensus resources. [Ubuntu deployment and rollback](UBUNTU-TESTNET-SERVICES.md) |
| Distributed multi-host | Enroll each host and pinned peer identity. Validate four- or seven-validator registration, mTLS and independent checkpoint distribution. A hosted qualification run describes only the observed topology and period. [Deployment ceremony](REGENESIS-DEPLOYMENT.md) · [Preflight](SOVEREIGN-DEPLOYMENT-PREFLIGHT.md) |
| Independently administered / future production | Require independent custody, fault domains, witnesses, operating budgets and successful drills on the target infrastructure. Production and financially valuable service require separate approvals. [Commissioning decisions](PUBLIC-TESTNET-MATRIX.md#english) |

<a id="assets"></a>

## License and operate a productive asset

An Ω Asset binds a persistent identity to its owner’s sealed capability description. A licence grants specific operating rights. In the meter example, the original owner registers the instrument, a buyer pays for a licence and exercises it, and part of that receipt funds a second instrument. The native history checks both signed awards and linked rights. SQLite independently recomputes the measurements from public minute observations. A technical right on this chain conveys only the enrolled permissions. Physical delivery, legal title and third-party sales require external evidence. [Reproduce the 11-block meter lifecycle and conventional comparison](PRODUCTIVE-FRONTIER.md) · [Registration, licensing and settlement](OMEGA-ASSETS.md)

<a id="money"></a>

## Read balances, fees and funding

The certified genesis fixes the ceiling and denomination for each test network. Work in integer base units or exact decimal strings. Replay accounts for balances, custody held by contracts and Jobs escrow before comparing with the ceiling. A fee moves existing units. The finite contribution reserve and renewable funding sources have distinct accounting. External receipts, self-transfers, grants and synthetic commerce answer different economic questions. [Supply audit and evidence table](MONETARY-RESEARCH-EN.md) · [Arithmetic proof controls](MONETARY-ARITHMETIC.md)

<a id="evolution"></a>

## Replay a technological transition

The nine-block certificate archive retains the same funded Job through changes to cryptography, consensus, storage and transport. Owners keep their balance and authority; activation follows the authorized height and descriptors. Verify the archive against pins you trust and the reviewed source using `python -m qualification.evolution_receipt verify ARCHIVE_DIRECTORY --pins TRUSTED_PINS.json --source EXACT_GIT_COMMIT` from the exact Git checkout. Stop on disagreement about the authorized descriptor, state root or successor tip. The research observer can propose candidates; it has no activation authority. [Generation, offline replay and evidence renewal](UNIVERSAL-EVOLUTION.md)

<a id="security"></a>

## Follow the trust chain

```mermaid
flowchart TD
  A["Owner reviews and signs"] --> B["Validators re-execute and certify"]
  B --> C["Public archive or gateway"]
  C --> D["Verifier checks history and ownership"]
  E["Independently retained checkpoint"] --> D
```

The gateway transports data. Validators enforce signatures, nonces, deadlines, quorum, state transitions and monetary conservation. The verifier checks the chain of signed evidence against an independently retained commitment. Sandboxed execution has its own resource and dependency requirements. Missing history or quorum can halt service. Signing keys, control sockets and trusted checkpoints need separate protection. [Threat model](../SECURITY.md) · [Protocol](PROTOCOL.md) · [Custody](SOVEREIGN-CUSTODY.md) · [Execution](https://github.com/MontrealAI/CRYPTOGENESIS/blob/sovereign-testnet-v0.1.0-rc.4/sovereign_compute/README.md)

<a id="verify"></a>

## Verify a release and its claims

For a first check, authenticate the release and run `python -m cryptogenesis verify explorer/ledger.jsonl` from its extracted source. This checks archive structure and signatures. For a network decision, add `--expected-chain-id` and `--expected-tip` obtained from a separate trusted channel; when checking a prefix, supply `--checkpoint`. An archive producer can replace a checkpoint delivered beside its archive. Freshness and independent provenance remain reviewer responsibilities.

For a full review, match tag and source, attested manifest, downloaded assets, source SBOM and OCI inventory. Rerun the source suite on the stated providers. Reproduce monetary conservation, asset operation, transitions and adverse cases. Retain the resulting JSON, exact environment and independently observed pins. [Required workflows and evidence inventory](TESTNET-PRERELEASE.md) · [Reproduction matrix](PUBLIC-TESTNET-MATRIX.md#english) · [Independent review packet](SOVEREIGN-EXTERNAL-REVIEW.md)

<a id="troubleshooting"></a>

## When something fails

| Symptom | Next action |
|---|---|
| `doctor` reports a missing primitive, libsodium or an incompatible runtime | Check `python --version`, `openssl version -a`, library search paths and loaded providers. Run the same release inside its matched OCI image where necessary. |
| Download hash, signature, TLS peer or chain pin differs | Stop before signing or extracting. Reacquire bytes, trusted pins and certificates independently. Check time, expiry, network and exact release. |
| Port in use, a peer missing, or an idle explorer | Check the four consecutive loopback ports and foreground log. Choose another free range before launch. Check the live CLI for height. Pages displays archived history. |
| Wallet cannot sync or reports an unknown account | Verify the profile fingerprint, witness freshness, gateway reachability and account registration. Use an archival gateway when older bodies are unavailable. |
| Timeout, expired request, stale nonce or uncertain payment | Check the verified outbox and certified receipt first. Resume the same pending proposal or certificate where applicable. A new authorization is needed after an expiry or policy change. |
| Low disk, damaged archive, conflicting votes or failed restore | Suspend new admission. Keep the last verified store and protected locks. Restore a separate copy and replay against a trusted head. Preserve the failed material for diagnosis. |

<a id="release"></a>

## Release notes and known limits

Use the tested release tag, version-specific changelog, workflow evidence and capability matrix together. The Linux validator targets amd64. MacOS and Windows wallet packages are controlled evaluation builds. New native economic and runtime features require explicit genesis enrollment. Existing histories keep their own rules. Preserve backups and pins and rehearse migration on a copy before upgrading. [Version changes and gates](../CHANGELOG.md#english) · [Capability matrix](PUBLIC-TESTNET-MATRIX.md#english) · [FRONTIER Ω](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab)
