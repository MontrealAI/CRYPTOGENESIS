# Public dependency review

On December 2, 2026, the implementation team checked the dependencies used by the valueless software release. The base Python package declares no third-party Python runtime dependencies. Its three optional profiles share 21 pinned package versions. PyPI and OSV reported zero direct advisory matches for those 21 versions on that date. Native libraries, operating systems and optional research tools have separate findings below. [Package definition](../pyproject.toml) · [OSV](https://osv.dev/)

## Changes verified

| Component | Change and evidence |
| --- | --- |
| Historical witnesses | Seven distinct advisories affected the former Python cryptography 45.0.7 pin. The dedicated witness profile now requires 51.0.0. Its tested Linux x86-64 wheel embeds OpenSSL 4.1.1. Ed25519 and Ed448 witnesses each verified the same certified ledger history. A mismatched provider was rejected. [Witness requirements](../cryptogenesis/witness-requirements.txt) · [Former release advisories](https://pypi.org/pypi/cryptography/45.0.7/json) |
| Prague execution | Ethereum Execution Specs 2.20.0 requires cryptography below 46. The adapter now uses the official Prague implementation in 1.17.0, which runs without Python cryptography. Six official full-state fixture roots matched, and 17 cases agreed with a separate Ethereum implementation. [Execution requirements](../sovereign_compute/prague-requirements.txt) · [2.20.0 metadata](https://pypi.org/pypi/ethereum-execution/2.20.0/json) · [1.17.0 metadata](https://pypi.org/pypi/ethereum-execution/1.17.0/json) |
| Native crypto and builds | New post-quantum research images select the digest-checked OpenSSL 3.5.10 source. On Linux, that build passed signing and verification with Ed25519, ML-DSA-65 and SLH-DSA-SHA2-128f. Source builds now pin setuptools 84.2.1, matching the release builder. Two Python wheels reproduced byte for byte. [Toolchain definition](../qualification/pq-toolchain.Dockerfile) · [OpenSSL release notes](https://mirror.openssl-library.org/news/openssl-3.5-notes/) |

Clean offline installations of the Prague and witness profiles passed `pip check`. The qualification runs passed 25 monetary, witness and execution tests and 29 native crypto, mutual TLS and wallet portability tests.

## Remaining exposure

- **Wallet platforms.** Linux and macOS depend on operator-supplied native libraries. Debian still listed OpenSSL 3.5.9 for trixie at review time. The Windows x64 bundle now uses the signature-verified CPython 3.14.10 security release, which fixes CVE-2026-114583. Its embedded OpenSSL DLL still identifies itself as 3.5.9. Two Windows package builds reproduced on Linux. Controlled Windows evaluation requires results from the exact-source Windows workflow. [Debian tracker](https://security-tracker.debian.org/tracker/source-package/openssl) · [Python release](https://www.python.org/downloads/release/python-31410/) · [Windows workflow](../.github/workflows/wallet-windows.yml)
- **Wasmtime.** The 51.0.0 Linux x86-64 binary contains evidence of rustix 1.1.5 and url 2.5.7, both covered by advisories. Source inspection found no guest import exposing the affected filesystem extended-attribute or URL-origin operations. This conclusion covers the bounded native contract interface on the inspected platform. [RustSec filesystem advisory](https://rustsec.org/advisories/RUSTSEC-2026-0486.html) · [RustSec URL advisory](https://rustsec.org/advisories/RUSTSEC-2026-0592.html)
- **Optional CometBFT qualification.** The loopback comparator uses Go 1.26.5. OSV flagged the standard library and several transitive modules. The upstream affected ranges for the reported CometBFT block-sync issue exclude the pinned 0.40.0 release. Other matches still require investigation before network deployment. [Comparator build](../qualification/build_comet_orderer.sh) · [CometBFT advisory](https://github.com/cometbft/cometbft/security/advisories/GHSA-22qq-3xwm-r5x4)

Platform execution evidence and independent security review remain separate release requirements. This review grants no authority to activate financially valuable units.
