# Runtime inventory

| Component | Requirement | Verified locally | Role |
|---|---|---|---|
| CPython | 3.11 or later | 3.12.14 | Nodes, wallet, dashboard, SDK and tooling |
| OpenSSL | 3.5 or later with the selected default-provider signatures | 3.5.9 | Ed25519, ML-DSA-44 and SLH-DSA-SHA2-128s |
| libsodium | Native shared library | System package | Ed25519 prime-order public key validation |
| SQLite | CPython standard-library binding | 3.53.1 | Signed history, validator vote lock and state |
| GNU Make and Git | Runtime tools for the documented commands | Host versions supplied by operator | Qualification, Git approval sample and archive |
| Browser | Modern JavaScript, HTML and CSS | See release qualification | Local console |

There are no third-party Python or browser packages. OpenSSL and CPython are independently distributed dependencies. The Debian container follows the package versions in its base image and apt repositories at build time. The source archive is reproducible for the same commit. An image digest, OS transitive SBOM, and reproducible binary image require separate release qualification.
