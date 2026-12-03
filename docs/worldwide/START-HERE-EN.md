# Worldwide deployment center

**Choose an immutable valueless release.** Start with the [recorded operator installations](RELEASE-AND-SUPPORT-MATRIX-EN.md#published-releases) and [authenticate the exact tag your authority selected](VALIDATOR-OPERATOR-GUIDE-EN.md#select-release). The dated RC.5 example remains available for historical comparison.

**Stock RC.6 scheduled backup failed on the tested Ubuntu 24.04.5 systemd profile.** Its hourly timer launched the service, which exited 1 before creating a snapshot. Use the release-specific procedure for manual keyless recovery or the verified local RC.6 correction. Physical commissioning and unattended operation at a site still require a successful scheduled backup and an independent restore there. [Release-specific backup procedure and evidence](DISASTER-RECOVERY-EN.md#scheduled-backups)

<a id="objectives"></a>

## What do you want to do?

<!-- routes -->
- [Explore the ledger without funds](START-HERE-EN.md#explore)
- [Install and use a wallet](START-HERE-EN.md#wallet)
- [Authenticate a published release](VALIDATOR-OPERATOR-GUIDE-EN.md#select-release)
- [Run a keyless observer](WITNESS-AND-ARCHIVE-GUIDE-EN.md#observer)
- [Operate an enrolled validator](VALIDATOR-OPERATOR-GUIDE-EN.md#validator)
- [Commission an international validator group](WORLDWIDE-DEPLOYMENT-EN.md#international)
- [Verify historical ownership and settlement](WITNESS-AND-ARCHIVE-GUIDE-EN.md#history)
- [Deploy a programmable application](START-HERE-EN.md#application)
- [Integrate an existing blockchain](START-HERE-EN.md#blockchain)
- [Qualify a financial institution’s cryptographic migration](START-HERE-EN.md#institution)
- [Operate a defensive research node](WORLDWIDE-DEPLOYMENT-EN.md#research)
- [Recover from a failure](DISASTER-RECOVERY-EN.md#recovery)
- [Commission a financial profile](PRODUCTION-COMMISSIONING-EN.md#financial)
<!-- /routes -->

**Understand.** A wallet signs an instruction. Validators check it and certify its position in history. Witnesses sign a checkpoint tying a particular history to a state. A reader obtains a trusted commitment (a *pin*) separately and checks the evidence. The archive operator retains the public records needed for replay.

**Install and verify.** Use your authorized tag and separately retained release pins. The [worked RC.5 installation](VALIDATOR-OPERATOR-GUIDE-EN.md#release) gives a reproducible example from 3 December 2026. **Operate and recover.** Choose an [authorized operating profile](RELEASE-AND-SUPPORT-MATRIX-EN.md#profiles), agree the [trust boundaries](PRODUCTION-COMMISSIONING-EN.md#security) and rehearse [restoration](DISASTER-RECOVERY-EN.md#recovery).

For key changes, use the [cryptographic evolution procedure](CRYPTOGRAPHIC-EVOLUTION-EN.md#crypto-evolution). For shared custody, conflicting heads or interrupted operation, use the [security and incident guide](SECURITY-AND-THREAT-MODEL-EN.md#threat-model).

<a id="explore"></a>

## Explore and understand the incentives

The [public explorer](https://montrealai.github.io/CRYPTOGENESIS/) displays an archived snapshot. For a local first transaction, use a new private directory and two terminals. The guide walks through creating the test accounts, submitting a transfer and verifying its certified receipt. [First local transaction](../START-HERE-EN.md#quick-start)

Bitcoin compensates miners who contribute proof of work to block production. Proof of Frontier Capture uses a separate procurement process. A sponsor funds a defined entitlement, a reviewer checks the submitted evidence, and the ledger can certify a payment or refund. For example, an unsuccessful successor trial returned its valueless award. A contribution earns no consensus vote. [Evidence and reward classes](../PROOF-OF-FRONTIER-CAPTURE.md)

<a id="wallet"></a>

## Use a wallet

Authenticate the platform package against the signed manifest of the exact tag you selected. Confirm that release’s operating-system package, architecture and runtime prerequisites. Install using the matching platform guide. From the installed wheel, `sovereign-wallet --launch` opens a local wallet session. Import the enrolled network profile, check its fingerprint through another channel, create an encrypted vault and retain its backup and passphrase separately. Confirm recipient, amount, fee, expiry and chain before signing. Require certified inclusion after submission. [Installation and recovery](../WALLET-EN.md) · [Platform limits](RELEASE-AND-SUPPORT-MATRIX-EN.md#platforms)

<a id="application"></a>

## Deploy a metered application

Use a disposable valueless chain, a separately authorized deployer and the runtime versions named in the release. Select the native, EVM or WebAssembly route that admits the required operations. Compile the example, inspect its resource limits and code identity, deploy, invoke, then replay the receipt and check the resulting state and fees. [Worked developer procedure](../BUILD-AND-AGENTS-EN.md#developers) · [Runtime and tooling profiles](../UNIVERSAL-PROGRAMMABILITY.md)

<a id="blockchain"></a>

## Integrate an existing chain

Begin with an authorized public or synthetic inventory and a read-only reconstruction against independently retained commitments. The chain owner chooses the integration point, change authority, rollback conditions and reviewer. Preserving historical authorization precedes any test migration. [Blockchain integration procedure](../BLOCKCHAIN-INTEGRATION.md)

The extracted offline kit includes the public samples and minimal Python package under `sources/`. From that directory run the following read-only check. It returns `matched_exports: 1` for the published example. Use the linked procedure for a separately obtained restoration export.

```bash
python3 -m cryptogenesis.blockchain_integration bitcoin-mainnet examples/blockchain-integration/bitcoin-mainnet.json
```

<a id="institution"></a>

## Qualify an institutional migration

Work in the institution’s own environment. Define the system owner, evidence owner and approval authority. Evaluate signature and certificate dependencies, archival obligations, supplier exposure, migration order, cutover tests and recovery. Retain sensitive inputs locally and share only a reviewed public receipt. [Institutional procedure](../FINANCIAL-INSTITUTION-INTEGRATION.md) · [Portable assessment](../CRYPTOGENESIS-GLOBAL.md)

From `sources/portable/cryptogenesis_assess/` in the offline kit, exercise the public specimen below. The report records declared migration priorities and missing evidence. Institutional sign-off and operational performance require the institution’s own evidence.

```bash
python3 cryptogenesis_assess.py assess examples/inventory.json --policy examples/policy.json --evidence-dir examples/evidence --as-of 2026-12-03
```
