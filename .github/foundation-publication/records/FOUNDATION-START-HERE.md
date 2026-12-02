# SOVEREIGN Ω Foundation — valueless alpha 1

English · [Français](#français)

Public source commit `08562f88484bd1a6dac7dba82e137e10ca53f17b`. Tag `sovereign-foundation-v0.1.0-alpha.1`. This release lets you install the local wallet, verify a signed historical ledger and evaluate the Linux validator in an isolated test environment. Every example uses valueless units. The archive records four validators and a three-signature quorum. Its certified height is 2.

## Verify the download and replay

Download the assets into an empty directory. Compare the source commit and SHA-256 of the release files with the repository’s published GitHub asset digests. A separate copy of the expected source and Network 001 pins provides an independent point of trust. The checksum file and local provenance document have no separate owner signature. [Canonical qualification](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46929544353)

From a Linux shell with CPython 3.12+, OpenSSL with the required signature providers and libsodium available, run the following commands. `doctor` tests the actual algorithms on your host. The wheel installation works offline.

```sh
sha256sum -c SHA256SUMS
unzip -q foundation-operator-and-network-001.zip
python3 -m venv foundation-env
foundation-env/bin/python -m pip install --no-index --no-deps ./cryptogenesis_omega-0.1.0-py3-none-any.whl
foundation-env/bin/cryptogenesis doctor
python3 SOVEREIGN/scripts/verify_explorer_snapshot.py SOVEREIGN/explorer
chain_id="$(python3 -c 'import json; print(json.load(open("SOVEREIGN/explorer/snapshot.json"))["chain_id"])')"
tip="$(python3 -c 'import json; print(json.load(open("SOVEREIGN/explorer/snapshot.json"))["tip"])')"
foundation-env/bin/cryptogenesis verify SOVEREIGN/explorer/ledger.jsonl --expected-chain-id "$chain_id" --expected-tip "$tip"
foundation-env/bin/sovereign-wallet --help
```

Open `SOVEREIGN/explorer/index.html` locally to inspect the recorded network. The SHA-256 of its ledger is `ee6f1a642f2c4f03e240f94b76dfcee3ce5fb0880efaad331080c56bf112a44d`. For the Linux wallet installer, extract the `SOVEREIGN-WALLET-08562f88484b.tar.gz` archive and read `WALLET-EN.md`. The separate source archive includes the complete public checkout and build tools.

The published Linux amd64 ELF requires a compatible host with the CPython 3.14 shared library, matching standard library, OpenSSL and libsodium. Use `chmod +x sovereign-validator-linux-amd64` before running its `doctor` or `verify` subcommands. The Linux amd64 OCI image contains the qualified CPython runtime. To inspect that image with Skopeo and a local Docker engine, decompress `validator-linux-amd64.oci.tar.gz` to an OCI tar and follow `SOVEREIGN/docs/VALIDATOR-IMAGE-SBOM.md` using that local filename. The distribution includes the source-build and installed-image CycloneDX inventories. The 4- and 7-validator public archives contain signed native qualification records. Their genesis and head pins belong to their respective test runs.

**Security scope.** The hosted runtime and OCI image use OpenSSL 3.5.9. On December 1, 2026, upstream issued security patch 3.5.10 and rated the most severe fix Low. Validation of the updated runtime is pending. Use this snapshot for isolated, valueless evaluation. The release grants no authority to use financial value or commission infrastructure. [OpenSSL release notes](https://openssl-library.org/news/openssl-3.5-notes/)

## Français

Cette version alpha permet d’évaluer le portefeuille local, de vérifier un registre historique signé et d’examiner le validateur Linux avec des unités sans valeur financière. Le commit et l’étiquette figurent en tête du document. Le réseau 001 archivé compte quatre validateurs et un quorum de trois signatures. La hauteur certifiée est 2.

Téléchargez les fichiers dans un dossier vide. Comparez les empreintes avec celles que GitHub publie pour cette version. Exécutez ensuite les commandes ci-dessus pour vérifier `SHA256SUMS`, installer le paquet hors ligne et rejouer le registre signé. Une source indépendante pour l’identifiant de chaîne et l’empreinte terminale permet de vérifier la confiance accordée à l’archive. Le manifeste local ne porte aucune signature distincte du propriétaire.

Ouvrez `SOVEREIGN/explorer/fr.html` pour consulter l’explorateur enregistré. Le guide du portefeuille se trouve dans `WALLET-FR.md` dans l’archive d’installation. L’exécutable Linux amd64 utilise CPython 3.14, sa bibliothèque dynamique et sa bibliothèque standard. L’image OCI inclut l’environnement qualifié. Les inventaires CycloneDX décrivent l’assemblage et l’image installée. Les archives des cérémonies à quatre et à sept validateurs conservent leurs justificatifs publics signés.

**Portée de sécurité.** La version qualifiée utilise OpenSSL 3.5.9. Le correctif amont 3.5.10 du 1er décembre 2026 traite des vulnérabilités dont la gravité maximale annoncée est faible. La qualification de ce correctif reste à réaliser. Cette version sert aux essais isolés avec des unités sans valeur. Toute activation financière ou mise en service d’une infrastructure exige une autorisation distincte. [Notes de version OpenSSL](https://openssl-library.org/news/openssl-3.5-notes/)
